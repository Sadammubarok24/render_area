import fs from 'fs';
import http from 'http';
import path from 'path';
import { spawn, execFileSync } from 'child_process';
import { fileURLToPath } from 'url';
import { chromium } from 'playwright';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const W = 720;
const H = 1280;
const FPS = 24;
const WORKERS = 4;
const OUT_MP4 = path.join(__dirname, 'markas_jerami_stickman_3d.mp4');
const AUDIO_PATH = path.join(__dirname, 'voiceover.mp3');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.mp3': 'audio/mpeg',
  '.jpg': 'image/jpeg',
  '.png': 'image/png',
};

function startServer(rootDir) {
  return new Promise((resolve) => {
    const srv = http.createServer((req, res) => {
      const urlPath = (req.url || '/').split('?')[0];
      const filePath = path.join(rootDir, urlPath === '/' ? 'index.html' : urlPath);
      if (!filePath.startsWith(rootDir) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(filePath);
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(filePath).pipe(res);
    });
    srv.listen(0, '127.0.0.1', () => {
      resolve({ server: srv, port: srv.address().port });
    });
  });
}

async function launchBrowser() {
  return chromium.launch({
    headless: true,
    args: [
      '--use-gl=angle',
      '--use-angle=swiftshader',
      '--enable-unsafe-swiftshader',
      '--ignore-gpu-blocklist',
      '--no-sandbox',
      '--disable-dev-shm-usage',
      '--font-render-hinting=none',
    ],
  });
}

async function main() {
  const { server, port } = await startServer(__dirname);
  const url = `http://127.0.0.1:${port}/index.html`;
  const segDir = fs.mkdtempSync(path.join(__dirname, '.segs-'));
  const t0 = Date.now();

  try {
    // Probe duration from page
    const probeBrowser = await launchBrowser();
    const probePage = await probeBrowser.newPage({ viewport: { width: W, height: H } });
    probePage.on('pageerror', (e) => { throw e; });
    await probePage.goto(url, { waitUntil: 'load' });
    await probePage.waitForFunction(() => window.READY === true, { timeout: 30000 });
    const DUR = await probePage.evaluate(() => window.DUR);
    await probeBrowser.close();

    const TOTAL = Math.round(DUR * FPS);
    const per = Math.ceil(TOTAL / WORKERS);
    console.log(`Cloud 3D Render: ${W}x${H} @ ${FPS}fps, DUR=${DUR}s (${TOTAL} frames), ${WORKERS} workers`);

    await Promise.all([...Array(WORKERS)].map(async (_, w) => {
      const a = w * per;
      const b = Math.min(TOTAL, a + per);
      if (a >= b) return;

      const browser = await launchBrowser();
      const page = await browser.newPage({ viewport: { width: W, height: H } });
      page.on('pageerror', (e) => console.error(`[w${w} pageerror]`, e));
      await page.goto(url, { waitUntil: 'load' });
      await page.waitForFunction(() => window.READY === true, { timeout: 30000 });

      const segPath = path.join(segDir, `seg_${w}.mp4`);
      const ff = spawn('ffmpeg', [
        '-y', '-loglevel', 'error',
        '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
        '-vf', 'scale=1080:1920:flags=lanczos',
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
        segPath,
      ], { stdio: ['pipe', 'inherit', 'inherit'] });

      const ffClosed = new Promise((resolve, reject) => {
        ff.on('error', reject);
        ff.on('close', (code) => code === 0 ? resolve() : reject(new Error(`ffmpeg w${w} exited ${code}`)));
      });

      for (let f = a; f < b; f++) {
        await page.evaluate((t) => window.render(t), f / FPS);
        const buf = await page.screenshot({ type: 'jpeg', quality: 92 });
        if (!ff.stdin.write(buf)) {
          await new Promise((r) => ff.stdin.once('drain', r));
        }
        if ((f - a) % 60 === 0 || f === b - 1) {
          console.log(`w${w}: ${f - a + 1}/${b - a} frames (${((Date.now() - t0) / 1000).toFixed(1)}s)`);
        }
      }

      ff.stdin.end();
      await ffClosed;
      await browser.close();
    }));

    // Concat segments + mux voiceover MP3
    const listFile = path.join(segDir, 'list.txt');
    const lines = [];
    for (let w = 0; w < WORKERS; w++) {
      const p = path.join(segDir, `seg_${w}.mp4`);
      if (fs.existsSync(p)) lines.push(`file '${p}'`);
    }
    fs.writeFileSync(listFile, lines.join('\n') + '\n');

    const videoOnly = path.join(segDir, 'video_only.mp4');
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', listFile, '-c', 'copy', videoOnly], { stdio: 'inherit' });

    execFileSync('ffmpeg', [
      '-y', '-loglevel', 'error',
      '-i', videoOnly,
      '-i', AUDIO_PATH,
      '-c:v', 'copy',
      '-c:a', 'aac', '-b:a', '192k',
      '-shortest',
      '-movflags', '+faststart',
      OUT_MP4,
    ], { stdio: 'inherit' });

    const sizeMB = (fs.statSync(OUT_MP4).size / (1024 * 1024)).toFixed(2);
    console.log(`DONE: ${OUT_MP4} (${sizeMB} MB) in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  } finally {
    server.close();
    fs.rmSync(segDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
