#!/usr/bin/env python3
"""
Render 1080x1920 (9:16) YouTube Short with smooth Ken Burns camera motion,
cross-dissolve transitions, impact shake, kinetic highlighted subtitles,
and synced Indonesian voiceover audio.
"""

import argparse
import math
import os
import shutil
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
SCENES_DIR = os.path.join(PROJECT_DIR, "scenes")
AUDIO_PATH = os.path.join(PROJECT_DIR, "voiceover.mp3")
OUTPUT_PATH = os.path.join(PROJECT_DIR, "pajak_jendela_1696_shorts.mp4")

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def resolve_font() -> str:
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(f"No bold font found in {FONT_CANDIDATES}")


def resolve_ffmpeg() -> str:
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

W, H = 1080, 1920
FPS = 30
TOTAL_DURATION = 55.15
TOTAL_FRAMES = int(round(TOTAL_DURATION * FPS))
TRANSITION_SEC = 0.25

# Scene definitions: (filename, start_sec, end_sec, zoom_start, zoom_end, fx_start, fy_start, fx_end, fy_end)
# fx, fy are normalized focal points (0.5, 0.5 = center)
SCENES = [
    ("scene1.jpg", 0.00, 6.20,  1.00, 1.24, 0.50, 0.50, 0.50, 0.48),
    ("scene2.jpg", 6.20, 16.00, 1.20, 1.10, 0.50, 0.22, 0.50, 0.68),
    ("scene3.jpg", 16.00, 25.40, 1.22, 1.08, 0.45, 0.75, 0.52, 0.30),
    ("scene4.jpg", 25.40, 33.30, 1.02, 1.24, 0.50, 0.55, 0.50, 0.52),
    ("scene5.jpg", 33.30, 41.20, 1.24, 1.00, 0.58, 0.42, 0.50, 0.50),
    ("scene6.jpg", 41.20, 51.90, 1.00, 1.18, 0.48, 0.50, 0.52, 0.46),
    ("scene7.jpg", 51.90, TOTAL_DURATION, 1.16, 1.04, 0.40, 0.64, 0.54, 0.36),
]

# Kinetic subtitles: (start_sec, end_sec, list of lines, where each line is list of (word, color))
WHITE = (255, 255, 255)
YELLOW = (255, 221, 51)
RED = (255, 82, 82)
CYAN = (100, 235, 255)

SUBTITLES = [
    (0.00, 2.00, [[("Pernah lihat", WHITE), ("gedung tua", YELLOW)], [("di Inggris", WHITE)]]),
    (2.00, 3.80, [[("yang punya bingkai", WHITE)], [("jendela rapi,", YELLOW)]]),
    (3.80, 6.10, [[("tapi isinya", WHITE), ("tembok bata", RED)], [("tertutup rapat?", WHITE)]]),
    (6.20, 8.80, [[("Tahun", WHITE), ("1696,", YELLOW), ("Raja William III", WHITE)]]),
    (8.80, 10.80, [[("butuh", WHITE), ("dana perang besar,", RED)]]),
    (10.80, 13.10, [[("sementara warga", WHITE), ("menolak keras", RED)]]),
    (13.10, 15.80, [[("kalau harta pribadi mereka", WHITE)], [("diintip petugas pajak.", YELLOW)]]),
    (16.00, 18.80, [[("Pemerintah akhirnya", WHITE)], [("menghitung kekayaan seseorang", WHITE)]]),
    (18.80, 20.40, [[("langsung dari", WHITE), ("jalanan", YELLOW)]]),
    (20.40, 22.40, [[("lewat", WHITE), ("jumlah jendela", YELLOW), ("rumahnya.", WHITE)]]),
    (22.40, 23.90, [[("Makin banyak", WHITE), ("jendela,", YELLOW)]]),
    (23.90, 25.30, [[("makin mahal", RED), ("pajaknya.", WHITE)]]),
    (25.50, 27.00, [[("Bukannya membayar,", WHITE)]]),
    (27.00, 29.20, [[("pemilik rumah", WHITE), ("dan tuan tanah", YELLOW)]]),
    (29.20, 31.60, [[("justru menyuruh tukang", WHITE)], [("menembok mati", RED), ("jendela mereka", WHITE)]]),
    (31.60, 33.20, [[("demi memangkas", WHITE), ("tagihan.", YELLOW)]]),
    (33.40, 36.20, [[("Akibatnya, rumah susun", WHITE)], [("warga miskin", YELLOW)]]),
    (36.20, 38.30, [[("jadi", WHITE), ("gelap dan pengap", RED)], [("tanpa udara segar,", WHITE)]]),
    (38.30, 41.10, [[("sampai memperparah", WHITE)], [("wabah tifus", RED), ("serta", WHITE), ("kolera.", RED)]]),
    (41.30, 44.50, [[("Setelah diprotes para dokter", WHITE)], [("selama", WHITE), ("155 tahun,", YELLOW)]]),
    (44.50, 47.90, [[("pajak ini dihapus", WHITE)], [("pada", WHITE), ("1851,", YELLOW)]]),
    (47.90, 51.80, [[("menyisakan ratusan", WHITE), ("jendela bata", YELLOW)], [("di London sampai hari ini.", WHITE)]]),
    (52.00, 55.10, [[("Subscribe", RED), ("buat fakta sejarah", WHITE)], [("unik lainnya.", YELLOW)]]),
]


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def load_scenes():
    loaded = []
    for entry in SCENES:
        fname = entry[0]
        img = Image.open(os.path.join(SCENES_DIR, fname)).convert("RGB")
        # Ensure base resolution is large enough for smooth 1.25x zoom
        target_w = int(W * 1.30)
        target_h = int(H * 1.30)
        src_ratio = img.width / img.height
        tgt_ratio = target_w / target_h
        if src_ratio > tgt_ratio:
            new_h = target_h
            new_w = int(round(new_h * src_ratio))
        else:
            new_w = target_w
            new_h = int(round(new_w / src_ratio))
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        # Center crop to exact 9:16 at 1.30x scale
        left = (new_w - target_w) // 2
        top = (new_h - target_h) // 2
        img = img.crop((left, top, left + target_w, top + target_h))
        loaded.append(img)
    return loaded


def render_ken_burns(img: Image.Image, progress: float, scene_cfg, shake_px=(0, 0)) -> Image.Image:
    _, _, _, z0, z1, fx0, fy0, fx1, fy1 = scene_cfg
    e = ease_in_out(progress)
    zoom = z0 + (z1 - z0) * e
    fx = fx0 + (fx1 - fx0) * e
    fy = fy0 + (fy1 - fy0) * e

    iw, ih = img.size
    crop_w = iw / zoom
    crop_h = ih / zoom

    cx = fx * iw + shake_px[0]
    cy = fy * ih + shake_px[1]

    left = max(0.0, min(iw - crop_w, cx - crop_w / 2.0))
    top = max(0.0, min(ih - crop_h, cy - crop_h / 2.0))

    cropped = img.crop((left, top, left + crop_w, top + crop_h))
    return cropped.resize((W, H), Image.Resampling.BILINEAR)


def draw_subtitle(frame: Image.Image, t: float, font_main, font_pop):
    active = None
    for s_start, s_end, lines in SUBTITLES:
        if s_start <= t < s_end:
            active = (s_start, s_end, lines)
            break
    if not active:
        return frame

    s_start, _, lines = active
    age = t - s_start
    # Subtle pop-in over first 0.10s
    font = font_pop if age < 0.09 else font_main

    # Create RGBA overlay for clean semi-transparent shadow pill behind text
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    line_spacing = 18
    space_w = draw.textbbox((0, 0), " ", font=font)[2]
    line_metrics = []
    max_line_w = 0
    total_h = 0

    for line in lines:
        words_w = []
        line_w = 0
        line_h = 0
        for idx, (word, color) in enumerate(line):
            bbox = draw.textbbox((0, 0), word, font=font, stroke_width=8)
            ww = bbox[2] - bbox[0]
            wh = bbox[3] - bbox[1]
            words_w.append((word, color, ww))
            line_w += ww + (space_w if idx < len(line) - 1 else 0)
            line_h = max(line_h, wh)
        line_metrics.append((words_w, line_w, line_h))
        max_line_w = max(max_line_w, line_w)
        total_h += line_h

    total_h += line_spacing * (len(lines) - 1)
    # Place in lower-middle safe zone for YouTube Shorts (above title/UI bar)
    y_center = 1365
    y_cursor = y_center - total_h // 2

    # Soft dark pill backdrop for maximum readability on bright bricks
    pad_x, pad_y = 34, 22
    pill_box = [
        (W - max_line_w) // 2 - pad_x,
        y_cursor - pad_y,
        (W + max_line_w) // 2 + pad_x,
        y_cursor + total_h + pad_y,
    ]
    draw.rounded_rectangle(pill_box, radius=24, fill=(10, 10, 14, 145))

    for words_w, line_w, line_h in line_metrics:
        x_cursor = (W - line_w) // 2
        for word, color, ww in words_w:
            # Drop shadow
            draw.text(
                (x_cursor + 4, y_cursor + 5),
                word,
                font=font,
                fill=(0, 0, 0, 210),
                stroke_width=8,
                stroke_fill=(0, 0, 0, 210),
            )
            # Crisp foreground text with thick black outline
            draw.text(
                (x_cursor, y_cursor),
                word,
                font=font,
                fill=color + (255,),
                stroke_width=8,
                stroke_fill=(0, 0, 0, 255),
            )
            x_cursor += ww + space_w
        y_cursor += line_h + line_spacing

    composited = Image.alpha_composite(frame.convert("RGBA"), overlay)
    return composited.convert("RGB")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Verify assets, font, ffmpeg, and 1 test frame")
    args = parser.parse_args()

    ffmpeg_exe = resolve_ffmpeg()
    font_path = resolve_font()
    print(f"Using ffmpeg: {ffmpeg_exe}", flush=True)
    print(f"Using font: {font_path}", flush=True)
    scene_imgs = load_scenes()
    font_main = ImageFont.truetype(font_path, 62)
    font_pop = ImageFont.truetype(font_path, 66)

    if args.check:
        test_frame = render_ken_burns(scene_imgs[0], 0.0, SCENES[0])
        test_frame = draw_subtitle(test_frame, 0.5, font_main, font_pop)
        assert test_frame.size == (W, H)
        assert os.path.exists(AUDIO_PATH)
        print(f"CHECK OK: {len(scene_imgs)} scenes, audio={AUDIO_PATH}, size={test_frame.size}")
        return

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        OUTPUT_PATH,
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    try:
        for f in range(TOTAL_FRAMES):
            t = f / FPS

            # Locate active scene
            cur_idx = len(SCENES) - 1
            for i, sc in enumerate(SCENES):
                if sc[1] <= t < sc[2]:
                    cur_idx = i
                    break

            sc = SCENES[cur_idx]
            dur = sc[2] - sc[1]
            prog = (t - sc[1]) / dur if dur > 0 else 0.0

            # Subtle impact camera shake on Scene 6 smash moment (44.5s - 45.0s)
            shake = (0.0, 0.0)
            flash_boost = 1.0
            if cur_idx == 5 and 44.50 <= t <= 45.05:
                decay = 1.0 - (t - 44.50) / 0.55
                shake = (
                    math.sin(t * 75.0) * 18.0 * decay,
                    math.cos(t * 63.0) * 14.0 * decay,
                )
                if t < 44.72:
                    flash_boost = 1.0 + 0.25 * (1.0 - (t - 44.50) / 0.22)

            frame = render_ken_burns(scene_imgs[cur_idx], prog, sc, shake_px=shake)

            if flash_boost > 1.0:
                frame = ImageEnhance.Brightness(frame).enhance(flash_boost)

            # Smooth cross-dissolve from previous scene at scene start
            if cur_idx > 0 and (t - sc[1]) < TRANSITION_SEC:
                alpha = (t - sc[1]) / TRANSITION_SEC
                prev_sc = SCENES[cur_idx - 1]
                prev_frame = render_ken_burns(scene_imgs[cur_idx - 1], 1.0, prev_sc)
                frame = Image.blend(prev_frame, frame, alpha)

            # Draw kinetic subtitles
            frame = draw_subtitle(frame, t, font_main, font_pop)

            proc.stdin.write(frame.tobytes())

            if f % 300 == 0:
                print(f"Rendered {f}/{TOTAL_FRAMES} frames ({t:.1f}s)...", flush=True)

        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="replace")
        ret = proc.wait()
        if ret != 0:
            print("FFMPEG ERROR:", stderr_out[-2000:], file=sys.stderr)
            sys.exit(ret)
        print(f"SUCCESS! Saved video to: {OUTPUT_PATH}", flush=True)
    except Exception as e:
        proc.kill()
        raise


if __name__ == "__main__":
    main()
