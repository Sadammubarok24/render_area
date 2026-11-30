#!/usr/bin/env node
/**
 * Deterministic 1080x1920 @ 30fps Three.js 3D CGI renderer using Playwright + FFmpeg.
 * Serves scene.html locally, steps window.setTime(t) frame-by-frame, and pipes JPEG frames
 * straight into FFmpeg muxed with the synced voiceover + BGM + SFX audio track.
 */

import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const W = 1080;
const H = 1920;
const FPS = 30;
const TOTAL_DURATION = 55.15;
const TOTAL_FRAMES = Math.round(TOTAL_DURATION * FPS);

const MIXED_AUDIO = path.join(__dirname, "mixed_audio.m4a");
const FALLBACK_AUDIO = path.join(__dirname, "voiceover.mp3");
const OUTPUT_PATH = path.join(__dirname, "pajak_jendela_1696_shorts.mp4");

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".mjs": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
};

function startStaticServer(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const reqPath = (req.url || "/").split("?")[0];
      const safePath = path.normalize(reqPath).replace(/^(\.\.[/\\])+/, "");
      const filePath = path.join(rootDir, safePath === "/" ? "scene.html" : safePath);
      if (!filePath.startsWith(rootDir) || !fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
        res.writeHead(404);
        res.end("Not found");
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}/scene.html` });
    });
  });
}

async function main() {
  const isCheck = process.argv.includes("--check");
  const audioPath = fs.existsSync(MIXED_AUDIO) ? MIXED_AUDIO : FALLBACK_AUDIO;
  if (!fs.existsSync(audioPath)) {
    throw new Error(`Audio file not found: ${audioPath}`);
  }

  const { server, url } = await startStaticServer(__dirname);
  const browser = await chromium.launch({
    headless: true,
    args: [
      "--use-gl=angle",
      "--use-angle=swiftshader",
      "--enable-webgl",
      "--ignore-gpu-blocklist",
      "--no-sandbox",
      "--disable-dev-shm-usage",
    ],
  });

  try {
    const page = await browser.newPage({
      viewport: { width: W, height: H },
      deviceScaleFactor: 1,
    });

    page.on("pageerror", (err) => {
      console.error("[PAGE ERROR]", err);
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") console.error("[CONSOLE ERROR]", msg.text());
    });

    await page.goto(url, { waitUntil: "networkidle" });
    await page.waitForFunction(() => window.renderReady === true, { timeout: 30000 });

    if (isCheck) {
      const previewDir = path.join(__dirname, "preview_frames");
      fs.mkdirSync(previewDir, { recursive: true });
      const checkTimes = [2.5, 8.6, 13.0, 21.0, 29.5, 38.0, 45.3, 52.5];
      for (const t of checkTimes) {
        await page.evaluate((time) => window.setTime(time), t);
        const out = path.join(previewDir, `frame_${t.toFixed(1)}s.jpg`);
        await page.screenshot({ path: out, type: "jpeg", quality: 90 });
      }
      console.log(`CHECK OK: Rendered ${checkTimes.length} preview frames to ${previewDir} (audio=${path.basename(audioPath)})`);
      return;
    }

    console.log(`Rendering ${TOTAL_FRAMES} frames (${TOTAL_DURATION}s @ ${FPS}fps) with audio: ${path.basename(audioPath)}`);

    const ffmpegArgs = [
      "-y",
      "-f", "image2pipe",
      "-vcodec", "mjpeg",
      "-r", String(FPS),
      "-i", "-",
      "-i", audioPath,
      "-c:v", "libx264",
      "-preset", "fast",
      "-crf", "18",
      "-pix_fmt", "yuv420p",
      "-c:a", "aac",
      "-b:a", "192k",
      "-shortest",
      "-movflags", "+faststart",
      OUTPUT_PATH,
    ];

    const ffmpeg = spawn("ffmpeg", ffmpegArgs, { stdio: ["pipe", "inherit", "pipe"] });
    let ffmpegErr = "";
    ffmpeg.stderr.on("data", (chunk) => {
      ffmpegErr += chunk.toString();
      if (ffmpegErr.length > 8000) ffmpegErr = ffmpegErr.slice(-8000);
    });

    const startMs = Date.now();
    for (let f = 0; f < TOTAL_FRAMES; f++) {
      const t = f / FPS;
      await page.evaluate((time) => window.setTime(time), t);
      const buf = await page.screenshot({ type: "jpeg", quality: 92 });

      if (!ffmpeg.stdin.write(buf)) {
        await new Promise((res) => ffmpeg.stdin.once("drain", res));
      }

      if (f % 150 === 0 || f === TOTAL_FRAMES - 1) {
        const elapsed = ((Date.now() - startMs) / 1000).toFixed(1);
        console.log(`Rendered ${f + 1}/${TOTAL_FRAMES} frames (t=${t.toFixed(1)}s, elapsed=${elapsed}s)`);
      }
    }

    ffmpeg.stdin.end();
    const exitCode = await new Promise((res) => ffmpeg.on("close", res));
    if (exitCode !== 0) {
      console.error("FFMPEG ERROR:\n", ffmpegErr);
      process.exit(exitCode);
    }

    const totalSec = ((Date.now() - startMs) / 1000).toFixed(1);
    console.log(`SUCCESS! Saved 3D animated Short to ${OUTPUT_PATH} in ${totalSec}s`);
  } finally {
    await browser.close();
    server.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
