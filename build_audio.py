#!/usr/bin/env python3
"""
Synthesize subtle cinematic suspense BGM + synced SFX for Pajak Jendela 1696
and mix cleanly underneath voiceover.mp3 -> mixed_audio.m4a.
Pure Python stdlib + FFmpeg (no numpy/scipy required).
"""

import array
import math
import os
import random
import shutil
import subprocess
import sys
import wave

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
VOICEOVER_PATH = os.path.join(PROJECT_DIR, "voiceover.mp3")
BED_WAV_PATH = os.path.join(PROJECT_DIR, "_bgm_sfx_bed.wav")
MIXED_AUDIO_PATH = os.path.join(PROJECT_DIR, "mixed_audio.m4a")

SR = 44100
DURATION = 55.20
N = int(SR * DURATION)


def resolve_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def add_thud(buf, t_sec, amp=0.55, dur=0.35, f_start=145.0, f_end=36.0):
    i0 = int(t_sec * SR)
    length = int(dur * SR)
    phase = 0.0
    rng = random.Random(int(t_sec * 1000))
    for k in range(length):
        idx = i0 + k
        if idx >= N:
            break
        u = k / length
        freq = f_start * ((f_end / f_start) ** (u ** 0.7))
        phase += 2.0 * math.pi * freq / SR
        env = math.exp(-u * 6.5)
        punch = math.sin(phase) * env
        noise = (rng.random() * 2.0 - 1.0) * math.exp(-u * 14.0) * 0.45
        buf[idx] += (punch + noise) * amp


def add_whoosh(buf, t_sec, amp=0.18, dur=0.38):
    i0 = max(0, int((t_sec - dur * 0.5) * SR))
    length = int(dur * SR)
    rng = random.Random(int(t_sec * 1000) + 7)
    lp = 0.0
    for k in range(length):
        idx = i0 + k
        if idx >= N:
            break
        u = k / length
        env = math.sin(math.pi * u) ** 1.5
        white = rng.random() * 2.0 - 1.0
        alpha = 0.04 + 0.16 * env
        lp += alpha * (white - lp)
        buf[idx] += lp * env * amp


def add_chime(buf, t_sec, freq=1174.66, amp=0.16, dur=0.32):
    i0 = int(t_sec * SR)
    length = int(dur * SR)
    for k in range(length):
        idx = i0 + k
        if idx >= N:
            break
        t = k / SR
        env = math.exp(-t * 12.0) * min(1.0, k / (0.005 * SR))
        val = (
            math.sin(2.0 * math.pi * freq * t)
            + 0.45 * math.sin(2.0 * math.pi * freq * 2.0 * t) * math.exp(-t * 18.0)
        )
        buf[idx] += val * env * amp


def add_brick_clink(buf, t_sec, amp=0.12):
    i0 = int(t_sec * SR)
    length = int(0.08 * SR)
    rng = random.Random(int(t_sec * 10000))
    lp = 0.0
    for k in range(length):
        idx = i0 + k
        if idx >= N:
            break
        u = k / length
        env = math.exp(-u * 16.0)
        w = rng.random() * 2.0 - 1.0
        lp += 0.28 * (w - lp)
        ring = math.sin(2.0 * math.pi * 620.0 * (k / SR)) * 0.35
        buf[idx] += (lp + ring) * env * amp


def add_hiss(buf, t_start, t_end, amp=0.075):
    i0 = int(t_start * SR)
    i1 = min(N, int(t_end * SR))
    rng = random.Random(606)
    lp1 = 0.0
    lp2 = 0.0
    span = max(1, i1 - i0)
    for idx in range(i0, i1):
        u = (idx - i0) / span
        env = math.sin(math.pi * u) ** 0.7
        w = rng.random() * 2.0 - 1.0
        lp1 += 0.14 * (w - lp1)
        lp2 += 0.03 * (w - lp2)
        band = lp1 - lp2
        buf[idx] += band * env * amp


def add_smash(buf, t_sec):
    # Heavy sledgehammer impact + crumbling bricks rumble
    add_thud(buf, t_sec, amp=0.72, dur=0.55, f_start=180.0, f_end=30.0)
    rng = random.Random(4510)
    for i in range(18):
        add_brick_clink(buf, t_sec + 0.04 + rng.random() * 0.95, amp=0.14 * (1.0 - i / 24.0))


def synthesize_bed():
    print("Synthesizing suspense BGM + synced SFX bed...", flush=True)
    buf = array.array("f", [0.0]) * N

    # Subtle dark historical suspense drone + rhythmic pulse (D minor -> Bb -> C -> A)
    chords = [
        (0.0, 16.0, 73.42, 110.00),   # D2 + A2
        (16.0, 25.4, 87.31, 130.81),  # F2 + C3
        (25.4, 41.3, 58.27, 87.31),   # Bb1 + F2 (darker tension)
        (41.3, 47.9, 65.41, 98.00),   # C2 + G2 (building)
        (47.9, 55.2, 73.42, 146.83),  # D2 + D3 (warm resolution)
    ]
    beat_sec = 0.50  # 120 BPM subtle pulse
    for seg_start, seg_end, f1, f2 in chords:
        i0 = int(seg_start * SR)
        i1 = min(N, int(seg_end * SR))
        for idx in range(i0, i1):
            t = idx / SR
            # Fade in / out overall
            master = min(1.0, t / 1.0) * min(1.0, max(0.0, (DURATION - t) / 1.5))
            # Soft warm pad
            pad = (
                0.55 * math.sin(2.0 * math.pi * f1 * t)
                + 0.30 * math.sin(2.0 * math.pi * f2 * t)
                + 0.12 * math.sin(2.0 * math.pi * f2 * 2.0 * t)
            )
            # Gentle ticking / pizzicato pulse (like Zack D. Films explainer bed)
            beat_pos = (t % beat_sec) / beat_sec
            pulse_env = math.exp(-beat_pos * 14.0)
            pulse = math.sin(2.0 * math.pi * (f2 * 2.0) * t) * pulse_env * 0.25
            buf[idx] += (pad * 0.065 + pulse * 0.055) * master

    # Scene cut whooshes
    for wt in [6.20, 10.90, 16.00, 25.40, 33.30, 41.30, 47.90]:
        add_whoosh(buf, wt, amp=0.16, dur=0.35)

    # Scene 2: King table slam
    add_thud(buf, 8.68, amp=0.42, dur=0.32, f_start=135.0, f_end=42.0)

    # Scene 3: Heavy oak door slam
    add_thud(buf, 12.98, amp=0.62, dur=0.40, f_start=165.0, f_end=35.0)

    # Scene 4: Floating window tax counter chimes
    for i in range(9):
        add_chime(buf, 17.50 + i * 0.72, freq=880.0 + i * 65.0, amp=0.13, dur=0.25)

    # Scene 5: Brick-by-brick laying clinks
    for i in range(24):
        add_brick_clink(buf, 25.95 + i * 0.25, amp=0.10)

    # Scene 6: Eerie toxic typhus/cholera fume hiss
    add_hiss(buf, 33.8, 41.1, amp=0.085)

    # Scene 7: 1851 stamp thud + Sledgehammer smash!
    add_thud(buf, 43.25, amp=0.45, dur=0.30, f_start=150.0, f_end=45.0)
    add_smash(buf, 45.10)

    # Scene 8: Warm resolution chime + Subscribe pop
    add_chime(buf, 48.00, freq=587.33, amp=0.14, dur=0.65)
    add_chime(buf, 51.90, freq=1046.50, amp=0.16, dur=0.28)

    # Write 16-bit PCM WAV
    pcm = array.array("h", [0]) * N
    for i in range(N):
        v = max(-0.98, min(0.98, buf[i]))
        pcm[i] = int(v * 32767)

    with wave.open(BED_WAV_PATH, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def mix_with_voiceover():
    ffmpeg = resolve_ffmpeg()
    if not os.path.exists(VOICEOVER_PATH):
        raise FileNotFoundError(f"Missing voiceover: {VOICEOVER_PATH}")

    cmd = [
        ffmpeg,
        "-y",
        "-i", VOICEOVER_PATH,
        "-i", BED_WAV_PATH,
        "-filter_complex",
        "[0:a]volume=1.08[vo];[1:a]volume=0.55[bed];[vo][bed]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[out]",
        "-map", "[out]",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        MIXED_AUDIO_PATH,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stderr[-1500:], file=sys.stderr)
        sys.exit(res.returncode)
    if os.path.exists(BED_WAV_PATH):
        os.remove(BED_WAV_PATH)
    print(f"SUCCESS! Mixed audio saved to {MIXED_AUDIO_PATH}", flush=True)


if __name__ == "__main__":
    synthesize_bed()
    mix_with_voiceover()
