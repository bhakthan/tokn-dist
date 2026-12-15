#!/usr/bin/env python3
"""TOKN /explain-video Tier-1 Procedural Renderer (Pure-Stdlib Python + optional FFmpeg).

Reads storyboard.json strictly (never modifies receipt data), renders real
receipt-grounded 1280x720 keyframes with a built-in 5x7 ASCII bitmap font
(titles, badges, QC gauges, bipartite graphs, volcano plots, corridors,
scorecards, callouts, narration, and honesty disclaimers), synthesizes a
per-scene duration-synced WAV track, and encodes out/explainer.mp4 when ffmpeg
is available on PATH (propagating any non-zero ffmpeg exit code).
"""

from __future__ import annotations

import argparse
from typing import Any, Dict, List, Tuple


from array import array
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

SR = 22050
LEAD = round(.18 * SR)
TAIL = round(.04 * SR)

# Narration is passed as JSON on stdin, never interpolated into shell source.
SAPI_BATCH = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$items = [Console]::In.ReadToEnd() | ConvertFrom-Json
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $english = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'en-*' } | Select-Object -First 1
    if ($env:TOKN_TTS_VOICE) { $s.SelectVoice($env:TOKN_TTS_VOICE) }
    elseif ($english) { $s.SelectVoice($english.VoiceInfo.Name) }
    $format = [System.Speech.AudioFormat.SpeechAudioFormatInfo]::new(22050, 'Sixteen', 'Mono')
    $i = 0
    foreach ($item in $items) {
        $path = Join-Path $PWD.Path ($i.ToString() + '.wav')
        foreach ($rate in 0, 1, 2) {
            $s.Rate = $rate
            $s.SetOutputToWaveFile($path, $format)
            $s.Speak([string]$item.text)
            $s.SetOutputToNull()
            if ((Get-Item -LiteralPath $path).Length / 44100.0 -le $item.limit) { break }
        }
        $i++
    }
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
    [Console]::Write($s.Voice.Name)
} finally { $s.Dispose() }
"""


def tts_candidates(notes):
    model = Path(os.getenv("TOKN_PIPER_MODEL", ""))
    piper = shutil.which("piper")
    if piper and model.suffix.lower() == ".onnx" and model.is_file():
        yield "piper", piper, str(model.resolve())
    else:
        notes.append("Piper requires piper and a local TOKN_PIPER_MODEL .onnx file.")
    if sys.platform == "win32":
        for shell in ("powershell", "pwsh"):
            binary = shutil.which(shell)
            if binary:
                yield "sapi", binary, ""
            else:
                notes.append(shell + " not installed for Windows SAPI.")
    names = (["say"] if sys.platform == "darwin" else []) + ["espeak-ng", "espeak", "flite"]
    for name in names:
        binary = shutil.which(name)
        if binary:
            yield name, binary, ""
        else:
            notes.append(name + " not installed.")


def synthesize(engine, binary, model, scenes, directory):
    lines = [{"text": sc["narration"], "limit": sc["duration_sec"] - .22} for sc in scenes]
    if engine == "sapi":
        proc = subprocess.run([binary, "-NoProfile", "-NonInteractive", "-Command", SAPI_BATCH],
                              cwd=directory, input=json.dumps(lines).encode("ascii"),
                              check=True, capture_output=True, timeout=45)
        return proc.stdout.decode("utf-8-sig").strip()
    for i, item in enumerate(lines):
        target = str(directory / f"{i}.wav")
        text = item["text"]
        stdin = None
        if engine == "piper":
            args = ["--model", model, "--output_file", target]
            stdin = (text + "\n").encode("utf-8")
        elif engine == "say":
            args = ["-o", target, "--file-format=WAVE", "--data-format=LEI16@22050", text]
        elif engine == "flite":
            args = ["-t", text, "-o", target]
        else:
            args = ["-w", target, "-s", "155", text]
        subprocess.run([binary, *args], input=stdin, check=True, capture_output=True, timeout=25)
    return Path(model).stem if model else "default"


def read_voice(path, slot):
    with wave.open(str(path), "rb") as wav:
        rate, channels = wav.getframerate(), wav.getnchannels()
        if wav.getsampwidth() != 2 or channels not in (1, 2) or not rate:
            raise ValueError("unsupported voice PCM")
        samples = array("h", wav.readframes(wav.getnframes()))
    if sys.byteorder == "big":
        samples.byteswap()
    if channels == 2:
        samples = array("h", ((a + b) // 2 for a, b in zip(samples[::2], samples[1::2])))
    n = round(len(samples) * SR / rate)
    if not n or not any(samples) or n > slot - LEAD - TAIL:
        raise ValueError("missing, silent or overlong speech")
    if rate == SR:
        return samples
    # Interpolate the whole utterance. Never trim speech to the slot.
    samples.append(samples[-1])
    resampled = array("h")
    for i in range(n):
        pos, rem = divmod(i * rate, SR)
        resampled.append(round(samples[pos] + (samples[pos+1] - samples[pos]) * rem / SR))
    return resampled


def voice_tracks(scenes, out_dir, notes):
    for engine, binary, model in tts_candidates(notes):
        try:
            with tempfile.TemporaryDirectory(prefix=".voice-", dir=out_dir) as work:
                folder = Path(work).resolve()
                voice = synthesize(engine, binary, model, scenes, folder)
                tracks = [read_voice(folder / f"{i}.wav", round(sc["duration_sec"] * SR))
                          for i, sc in enumerate(scenes)]
                return engine, voice, tracks
        except (OSError, ValueError, EOFError, wave.Error, subprocess.SubprocessError) as err:
            notes.append(f"{engine} unavailable or incomplete ({type(err).__name__}); trying next offline engine.")
    notes.append("Offline TTS unavailable. Ambient synth only; no spoken narration.")
    return "ambient_synth_only", "", [()] * len(scenes)


def mix_scene(sc, speech, pad):
    n = round(sc["duration_sec"] * SR)
    end = LEAD + len(speech)
    gain = (32767 * 10**(-3/20)) / max(map(abs, speech)) if speech else 0
    duck = 10**(-18/20)
    freq = (330, 392, 440, 494, 523, 587)[sc["index"] % 6]
    pulse = sc.get("badge_tone") in ("block", "fail")
    pcm = array("h", [0]) * (2 * n)
    peak = energy = 0
    for i in range(n):
        vocal = 0
        if LEAD <= i < end:
            vocal = speech[i-LEAD] * gain * min(1, (end-i) / TAIL, (i-LEAD) / 110)
        # Smooth attack before speech and release over the gap after it.
        bed = min(1, i / 2205, (n-i) / 4410)
        if speech and i < end + 11025:
            bed *= duck + (1-duck) * min(1, max(0, (LEAD-i)/2205, (i-end)/11025))
        if i < SR:
            t = i / SR
            phase = math.tau * t
            chime = 900 * (math.sin(phase*freq) + .45*math.sin(phase*freq*1.5))
            if pulse:
                chime += 850 * math.sin(phase*65)
            vocal += chime * math.exp(-6*t) * min(1, t*50)
        a, b = pad[i % SR]
        left, right = int(vocal + bed*a), int(vocal + bed*b)
        peak = max(peak, abs(left), abs(right))
        energy += left*left + right*right
        pcm[2*i], pcm[2*i+1] = left, right
    if sys.byteorder == "big":
        pcm.byteswap()
    def db(value):
        return round(20 * math.log10(max(1, value) / 32768), 3)
    info = dict(scene_index=sc["index"], slot_duration_sec=n/SR, speech_duration_sec=len(speech)/SR,
                peak_dbfs=db(peak), rms_dbfs=db(math.sqrt(energy / (2*n))), clipped=peak >= 32767)
    return pcm, info


def mix_audio(story, path, scenes, manifest_dir=None):
    if not scenes:
        raise ValueError("storyboard contains zero scenes")
    path.parent.mkdir(parents=True, exist_ok=True)
    notes = []
    if not shutil.which("ffmpeg"):
        notes.append("FFmpeg unavailable for video muxing.")
    engine, voice, tracks = voice_tracks(scenes, path.parent, notes)
    spoken = engine != "ambient_synth_only"
    # Integer frequencies loop seamlessly in a one-second stereo wavetable.
    pad = [(720*math.sin(110*p) + 460*math.sin(165*p), 720*math.sin(110*p) + 460*math.sin(220*p))
           for p in (math.tau * i / SR for i in range(SR))]
    measurements = []
    with wave.open(str(path), "wb") as wav:
        wav.setparams((2, 2, SR, 0, "NONE", "not compressed"))
        for sc, track in zip(scenes, tracks):
            pcm, info = mix_scene(sc, track, pad)
            wav.writeframesraw(pcm.tobytes())
            measurements.append(info)
        duration = wav.getnframes() / SR
    manifest = dict(engine=engine, voice=voice, sample_rate=SR, channels=2, speech_rendered=spoken,
                    fallback=not spoken, wav_path=Path(os.path.relpath(path.resolve(), story.resolve().parent)).as_posix(),
                    wav_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), total_duration_sec=duration,
                    scenes=measurements, notes=notes)
    manifest_dir = manifest_dir or path.parent
    manifest_dir.mkdir(parents=True, exist_ok=True)
    (manifest_dir / "audio_manifest.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    print(f"AUDIO: {engine} ({len(scenes)} scenes, {duration:.2f}s, speech={spoken})")
    return duration

GLYPHS_5X7: Dict[str, Tuple[int, ...]] = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1C, 0x12, 0x11, 0x11, 0x11, 0x12, 0x1C),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x12, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F),
    "3": (0x1E, 0x01, 0x01, 0x0E, 0x01, 0x01, 0x1E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    ".": (0x00, 0x00, 0x00, 0x00, 0x00, 0x0C, 0x0C),
    ",": (0x00, 0x00, 0x00, 0x00, 0x04, 0x04, 0x08),
    ":": (0x00, 0x0C, 0x0C, 0x00, 0x0C, 0x0C, 0x00),
    ";": (0x00, 0x04, 0x04, 0x00, 0x04, 0x04, 0x08),
    "-": (0x00, 0x00, 0x00, 0x1F, 0x00, 0x00, 0x00),
    "_": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x1F),
    "+": (0x00, 0x04, 0x04, 0x1F, 0x04, 0x04, 0x00),
    "=": (0x00, 0x00, 0x1F, 0x00, 0x1F, 0x00, 0x00),
    "/": (0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10),
    "%": (0x19, 0x19, 0x02, 0x04, 0x08, 0x13, 0x13),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    "[": (0x0E, 0x08, 0x08, 0x08, 0x08, 0x08, 0x0E),
    "]": (0x0E, 0x02, 0x02, 0x02, 0x02, 0x02, 0x0E),
    "<": (0x02, 0x04, 0x08, 0x10, 0x08, 0x04, 0x02),
    ">": (0x08, 0x04, 0x02, 0x01, 0x02, 0x04, 0x08),
    "!": (0x04, 0x04, 0x04, 0x04, 0x04, 0x00, 0x04),
    "?": (0x0E, 0x11, 0x01, 0x06, 0x04, 0x00, 0x04),
    "|": (0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "'": (0x04, 0x04, 0x08, 0x00, 0x00, 0x00, 0x00),
    '"': (0x0A, 0x0A, 0x00, 0x00, 0x00, 0x00, 0x00),
    " ": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
}

RGB = Tuple[int, int, int]
BG: RGB = (5, 9, 20)
PANEL: RGB = (13, 22, 41)
BORDER: RGB = (30, 48, 82)
TEXT: RGB = (237, 243, 252)
MUTED: RGB = (142, 161, 190)
CYAN: RGB = (34, 211, 238)
EMERALD: RGB = (16, 185, 129)
AMBER: RGB = (245, 158, 11)
CRIMSON: RGB = (244, 63, 94)
VIOLET: RGB = (167, 139, 250)


def write_ppm(path: Path, width: int, height: int, rgb: bytearray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(f"P6\n{width} {height}\n255\n".encode("ascii"))
        f.write(rgb)


def fill_rect(buf: bytearray, w: int, h: int, x0: int, y0: int, rw: int, rh: int, color: RGB) -> None:
    x1 = max(0, min(w, x0 + rw))
    y1 = max(0, min(h, y0 + rh))
    x0 = max(0, min(w, x0))
    y0 = max(0, min(h, y0))
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(color) * (x1 - x0)
    for y in range(y0, y1):
        off = (y * w + x0) * 3
        buf[off : off + len(row)] = row


def stroke_rect(buf: bytearray, w: int, h: int, x0: int, y0: int, rw: int, rh: int, color: RGB, t: int = 2) -> None:
    fill_rect(buf, w, h, x0, y0, rw, t, color)
    fill_rect(buf, w, h, x0, y0 + rh - t, rw, t, color)
    fill_rect(buf, w, h, x0, y0, t, rh, color)
    fill_rect(buf, w, h, x0 + rw - t, y0, t, rh, color)


def fill_circle(buf: bytearray, w: int, h: int, cx: float, cy: float, r: float, color: RGB) -> None:
    x0 = max(0, int(cx - r - 1))
    x1 = min(w - 1, int(cx + r + 1))
    y0 = max(0, int(cy - r - 1))
    y1 = min(h - 1, int(cy + r + 1))
    r2 = r * r
    col = bytes(color)
    for y in range(y0, y1 + 1):
        dy2 = (y - cy) ** 2
        row_off = y * w * 3
        for x in range(x0, x1 + 1):
            if (x - cx) ** 2 + dy2 <= r2:
                off = row_off + x * 3
                buf[off : off + 3] = col


def draw_line(buf: bytearray, w: int, h: int, x0: float, y0: float, x1: float, y1: float, color: RGB, r: float = 1.5) -> None:
    dx, dy = x1 - x0, y1 - y0
    steps = max(1, int(math.hypot(dx, dy)))
    for i in range(0, steps + 1, 2):
        t = i / steps
        fill_circle(buf, w, h, x0 + dx * t, y0 + dy * t, r, color)


def draw_text(buf: bytearray, w: int, h: int, x: int, y: int, text: str, color: RGB, scale: int = 2, max_chars: int = 120) -> None:
    cur_x = x
    for ch in str(text)[:max_chars]:
        rows = GLYPHS_5X7.get(ch.upper(), GLYPHS_5X7[" "])
        for ry, bits in enumerate(rows):
            for rx in range(5):
                if (bits >> (4 - rx)) & 1:
                    fill_rect(buf, w, h, cur_x + rx * scale, y + ry * scale, scale, scale, color)
        cur_x += 6 * scale
        if cur_x >= w - 16:
            break


def draw_wrapped(buf: bytearray, w: int, h: int, x: int, y: int, max_px: int, text: str, color: RGB, scale: int = 1, max_lines: int = 3) -> None:
    max_cols = max(8, max_px // max(1, 6 * scale))
    words = str(text or "").split()
    lines: List[str] = []
    cur = ""
    for word in words:
        cand = f"{cur} {word}" if cur else word
        if len(cand) <= max_cols or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    line_h = 9 * scale + 3
    for i, ln in enumerate(lines[:max_lines]):
        draw_text(buf, w, h, x, y + i * line_h, ln, color, scale, max_cols)


def tone_rgb(tone: str) -> RGB:
    return {
        "pass": EMERALD,
        "emerald": EMERALD,
        "block": CRIMSON,
        "crimson": CRIMSON,
        "fail": CRIMSON,
        "warn": AMBER,
        "amber": AMBER,
        "demo": AMBER,
        "violet": VIOLET,
    }.get(str(tone or "").lower(), CYAN)


def draw_callouts(buf: bytearray, w: int, h: int, callouts: List[str], x: int, y: int, cw: int, accent: RGB) -> None:
    items = [str(c) for c in (callouts or [])[:6]]
    ch = min(430, 56 + len(items) * 58)
    fill_rect(buf, w, h, x, y, cw, ch, PANEL)
    stroke_rect(buf, w, h, x, y, cw, ch, BORDER, 2)
    draw_text(buf, w, h, x + 16, y + 16, "RECEIPT CALLOUTS", accent, 2, 30)
    for i, line in enumerate(items):
        cy = y + 48 + i * 58
        fill_circle(buf, w, h, x + 20, cy + 7, 4, accent)
        draw_wrapped(buf, w, h, x + 34, cy, cw - 48, line, TEXT, 1, 3)


def draw_focus(buf, w, h, cue, anchor):
    x, y, r = anchor
    style = cue["style"]
    color = CRIMSON if style == "shield" else AMBER if style == "laser" else CYAN
    if style == "shield":
        outline = [(0,-1), (.9,-.6), (.75,.4), (0,1), (-.75,.4), (-.9,-.6)]
    else:
        outline = [(math.cos(i*math.tau/48), math.sin(i*math.tau/48)) for i in range(48)]
    for i, (a, b) in enumerate(outline):
        c, d = outline[i-1]
        draw_line(buf, w, h, x+r*a, y+r*b, x+r*c, y+r*d, color, 2)
    if style == "laser":
        draw_line(buf, w, h, x-60, y, x+60, y, color, 2)
    stroke_rect(buf, w, h, 830, 440, 386, 48, color, 2)
    draw_wrapped(buf, w, h, 846, 454, 350, cue["label"], color, 1, 2)


def render_keyframe_ppm(spec: Dict[str, Any], scene: Dict[str, Any], total_scenes: int, width: int, height: int, progress: float, fraction: float = .75) -> bytearray:
    buf = bytearray(width * height * 3)
    fill_rect(buf, width, height, 0, 0, width, height, BG)
    accent = tone_rgb(scene.get("badge_tone", "info"))
    mode_label = "SYNTHETIC DEMO" if spec.get("mode") == "showcase_demo" else "VERIFIED RECEIPT"

    # Subtle grid + top accent ribbon.
    for gx in range(0, width, 64):
        fill_rect(buf, width, height, gx, 0, 1, height, (12, 24, 46))
    for gy in range(0, height, 64):
        fill_rect(buf, width, height, 0, gy, width, 1, (12, 24, 46))
    fill_rect(buf, width, height, 0, 0, width, 5, accent)

    # Header chrome.
    idx = int(scene.get("index", 0))
    draw_text(buf, width, height, 40, 20, f"SCENE {idx + 1}/{total_scenes}  {mode_label}", accent, 2, 46)
    badge = str(scene.get("badge") or "")
    if badge:
        fill_rect(buf, width, height, width - 280, 16, 240, 26, (18, 32, 58))
        stroke_rect(buf, width, height, width - 280, 16, 240, 26, accent, 2)
        draw_text(buf, width, height, width - 268, 22, badge, accent, 2, 18)

    draw_text(buf, width, height, 40, 56, str(scene.get("title") or ""), TEXT, 3, 64)
    draw_text(buf, width, height, 40, 86, str(scene.get("subtitle") or ""), MUTED, 2, 92)

    visual = str(scene.get("visual") or "generic_telemetry")
    data = scene.get("data") or {}
    callouts = scene.get("callouts") or []
    active = {cue["target_id"]: cue for cue in scene.get("focus_cues", [])
              if cue["start_frac"] <= fraction <= cue["end_frac"]}
    anchors = {}

    if visual == "title_hero":
        cx, cy = 310, 355
        anchors["hub_seal"] = (cx, cy, 65)
        for k in range(4):
            rad = 68 + k * 38
            ang = 0.8 + k * 1.15
            fill_circle(buf, width, height, cx + math.cos(ang) * rad, cy + math.sin(ang) * rad, 8, accent)
        fill_circle(buf, width, height, cx, cy, 52, (14, 29, 56))
        draw_text(buf, width, height, cx - 28, cy - 12, "TOKN", TEXT, 2, 8)
        draw_text(buf, width, height, cx - 56, cy + 12, str(spec.get("domain") or "").upper(), accent, 1, 20)
        draw_callouts(buf, width, height, callouts, 600, 150, width - 640, accent)

    elif visual == "qc_gauges":
        px, py, pw, ph = 40, 128, 720, 460
        fill_rect(buf, width, height, px, py, pw, ph, PANEL)
        stroke_rect(buf, width, height, px, py, pw, ph, BORDER, 2)
        draw_text(buf, width, height, px + 16, py + 14, "SAMPLE      RIN (GATE>=6)         MAP%  RRNA%  STATUS", MUTED, 1, 80)
        samples = [s for s in data.get("samples") or [] if isinstance(s, dict)]
        samples.sort(key=lambda s: 1 if str((s or {}).get("verdict", "")).upper() == "PASS" else 0)
        shown = samples[:7]
        for i, s in enumerate(shown):
            ry = py + 40 + i * 56
            anchors.setdefault("sample:" + str(s.get("sample") or "S").strip(), (720, ry+16, 19))
            v = str((s or {}).get("verdict", "")).upper()
            col = AMBER if v == "WARN" else (CRIMSON if v != "PASS" else EMERALD)
            rin = float((s or {}).get("rin") or 0)
            mr = float((s or {}).get("unique_mapping_rate") or 0)
            rr = float((s or {}).get("rrna_rate") or 0)
            draw_text(buf, width, height, px + 16, ry + 10, str((s or {}).get("sample", f"S{i}")), TEXT, 2, 10)
            bx, bw = px + 140, 220
            fill_rect(buf, width, height, bx, ry + 8, bw, 18, (22, 36, 64))
            fill_rect(buf, width, height, bx, ry + 8, int(max(0.0, min(1.0, rin / 10.0)) * bw), 18, col)
            fill_rect(buf, width, height, bx + int(bw * 0.6), ry + 4, 2, 26, AMBER)
            draw_text(buf, width, height, bx + bw + 10, ry + 10, f"{rin:.1f} {mr:.0f}% {rr:.0f}%", TEXT, 1, 24)
            draw_text(buf, width, height, px + 560, ry + 10, str((s or {}).get("phase") or v), col, 1, 18)
        if len(samples) > len(shown):
            draw_text(buf, width, height, px + 16, py + ph - 22, f"+ {len(samples) - len(shown)} MORE IN RECEIPTS.JSON", AMBER, 1, 48)
        draw_callouts(buf, width, height, callouts, 780, 148, width - 820, accent)

    elif visual == "bipartite_graph":
        px, py, pw, ph = 40, 128, 720, 460
        fill_rect(buf, width, height, px, py, pw, ph, PANEL)
        stroke_rect(buf, width, height, px, py, pw, ph, BORDER, 2)
        bd = data.get("batch_design") or {}
        conn = bd.get("connected", True) is not False and str(bd.get("status", "")).lower() not in ("hard_block", "fail")
        ec = EMERALD if conn else CRIMSON
        draw_text(buf, width, height, px + 18, py + 16, str(bd.get("status_label") or bd.get("status") or "BATCH DESIGN"), ec, 2, 54)
        by = {str(b): py + 110 + i * 84 for i, b in enumerate((bd.get("batches") or [])[:5])}
        cy = {str(c): py + 110 + i * 84 for i, c in enumerate((bd.get("conditions") or [])[:5])}
        for e in (bd.get("edges") or []):
            b, c = str((e or {}).get("batch", "")), str((e or {}).get("condition", ""))
            if b in by and c in cy:
                anchors.setdefault("bipartite_graph", (400, (by[b]+cy[c])/2, 35))
                draw_line(buf, width, height, px + 190, by[b], px + 530, cy[c], ec, 2.0)
        for name, y in by.items():
            fill_rect(buf, width, height, px + 70, y - 22, 160, 44, (11, 21, 40))
            stroke_rect(buf, width, height, px + 70, y - 22, 160, 44, CYAN, 2)
            draw_text(buf, width, height, px + 82, y - 6, name, TEXT, 2, 12)
        for name, y in cy.items():
            fill_rect(buf, width, height, px + 490, y - 22, 160, 44, (11, 21, 40))
            stroke_rect(buf, width, height, px + 490, y - 22, 160, 44, ec, 2)
            draw_text(buf, width, height, px + 502, y - 6, name, TEXT, 2, 12)
        draw_callouts(buf, width, height, callouts, 780, 148, width - 820, ec)

    elif visual == "volcano_plot":
        px, py, pw, ph = 40, 128, 720, 460
        fill_rect(buf, width, height, px, py, pw, ph, PANEL)
        stroke_rect(buf, width, height, px, py, pw, ph, BORDER, 2)
        de = data.get("differential_expression") or {}
        pts = list(de.get("points") or [])
        alpha = max(1e-12, min(0.99, float(de.get("alpha") or 0.05)))
        lfc_thr = max(0.0, float(de.get("lfc_threshold") or 1.0))
        adj_col = str(de.get("adjusted_output_column") or "padj")
        method = str(de.get("correction_method") or "MTC").upper()
        max_x = max(4.0, lfc_thr + 1.0, *(abs(float((p or {}).get("log2_fc") or 0)) + 0.5 for p in pts))
        alpha_y = -math.log10(alpha)
        max_y = max(8.0, alpha_y + 1.0, *(float((p or {}).get("neg_log10_padj") or 0) + 0.5 for p in pts))
        gx, gy, gw, gh = px + 70, py + 44, pw - 104, ph - 104
        mx = lambda v: gx + ((v + max_x) / (2 * max_x)) * gw
        my = lambda v: gy + gh - (max(0.0, min(max_y, v)) / max_y) * gh
        draw_line(buf, width, height, gx, gy, gx, gy + gh, (90, 115, 155), 1.5)
        draw_line(buf, width, height, gx, gy + gh, gx + gw, gy + gh, (90, 115, 155), 1.5)
        draw_line(buf, width, height, gx, my(alpha_y), gx + gw, my(alpha_y), AMBER, 1.5)
        anchors["fdr_threshold"] = (mx(0), my(alpha_y), 14)
        for i, p in enumerate(pts):
            sig = str((p or {}).get("sig") or "ns")
            sx, sy = mx(float((p or {}).get("log2_fc") or 0)), my(float((p or {}).get("neg_log10_padj") or 0))
            key = "gene:" + str(p.get("gene") or "").strip()
            if key in active:
                anchors[key] = (sx, sy, 18)
            col = CRIMSON if sig == "up" else (CYAN if sig == "down" else (110, 130, 160))
            fill_circle(buf, width, height, sx, sy, 6.5 if sig != "ns" else 4.0, col)
            if sig != "ns" and i < 16:
                draw_text(buf, width, height, int(sx) + 9, int(sy) - 4, str((p or {}).get("gene") or ""), TEXT, 1, 14)
        draw_text(buf, width, height, gx + 8, py + 16, f"{method} {adj_col} ADJUSTED VOLCANO (ALPHA={alpha})", AMBER, 2, 46)
        draw_text(buf, width, height, gx + 120, gy + gh + 22, f"LOG2 FOLD CHANGE  |  Y = -LOG10({adj_col})", TEXT, 1, 60)
        draw_callouts(buf, width, height, callouts, 780, 148, width - 820, accent)

    elif visual == "pipeline_corridor":
        px, py, pw, ph = 40, 128, 740, 460
        fill_rect(buf, width, height, px, py, pw, ph, PANEL)
        stroke_rect(buf, width, height, px, py, pw, ph, BORDER, 2)
        pos = {
            "compbio": (px + 115, py + 145), "genomics": (px + 115, py + 315),
            "transcriptomics": (px + 365, py + 230),
            "oncology": (px + 625, py + 65), "precmed": (px + 625, py + 145),
            "drugdisc": (px + 625, py + 225), "clintrial": (px + 625, py + 305),
            "neurosci": (px + 625, py + 385),
        }
        anchors["corridor_hub"] = (*pos["transcriptomics"], 96)
        for c in (data.get("corridors") or []):
            src, dst = str((c or {}).get("source", "")), str((c or {}).get("target", ""))
            if src in pos and dst in pos:
                blocked = "BLOCK" in str((c or {}).get("status", "")).upper()
                if blocked:
                    anchors[f"corridor:{src}:{dst}"] = ((pos[src][0]+pos[dst][0])/2, (pos[src][1]+pos[dst][1])/2, 20)
                draw_line(buf, width, height, pos[src][0], pos[src][1], pos[dst][0], pos[dst][1], CRIMSON if blocked else EMERALD, 2.0)
        for name, (nx, ny) in pos.items():
            hub = name == "transcriptomics"
            rw, rh = (176, 48) if hub else (132, 36)
            fill_rect(buf, width, height, nx - rw // 2, ny - rh // 2, rw, rh, (11, 21, 40))
            stroke_rect(buf, width, height, nx - rw // 2, ny - rh // 2, rw, rh, EMERALD if hub else CYAN, 2)
            draw_text(buf, width, height, nx - rw // 2 + 10, ny - 4, name, TEXT, 1, 18)
        draw_callouts(buf, width, height, callouts, 800, 148, width - 840, accent)

    elif visual == "verdict_scorecard":
        for i, row in enumerate((data.get("scores") or [])[:5]):
            y = 136 + i * 86
            col = tone_rgb((row or {}).get("tone", "info"))
            fill_rect(buf, width, height, 40, y, 720, 74, PANEL)
            stroke_rect(buf, width, height, 40, y, 720, 74, col, 2)
            draw_text(buf, width, height, 58, y + 14, str((row or {}).get("label", "")), MUTED, 1, 64)
            draw_text(buf, width, height, 58, y + 36, str((row or {}).get("value", "")), col, 2, 54)
            if row.get("label") == "Provenance Confidence":
                anchors["confidence_gauge"] = (694, y+37, 30)
                if spec.get("confidence_tier") in (None, "unclassified"):
                    draw_text(buf, width, height, 690, y+30, "?", MUTED)
                else:
                    for j in range(100):
                        angle = j * math.tau / 100
                        ink = col if j < 100 * spec.get("confidence_cap", 0) else BORDER
                        fill_circle(buf, width, height, 694+20*math.sin(angle), y+37-20*math.cos(angle), 2, ink)
        draw_callouts(buf, width, height, callouts, 780, 148, width - 820, accent)

    else:
        px, py, pw, ph = 40, 128, 720, 460
        fill_rect(buf, width, height, px, py, pw, ph, PANEL)
        stroke_rect(buf, width, height, px, py, pw, ph, BORDER, 2)
        metrics = list(data.get("metrics") or [])
        for i, m in enumerate(metrics[:4]):
            y = py + 24 + i * 58
            anchors[f"metric:{i}"] = (px+60, y+30, 15)
            val = float((m or {}).get("value") or 0)
            mxv = max(1.0, float((m or {}).get("max") or 100))
            draw_text(buf, width, height, px + 18, y, f"{(m or {}).get('label', 'Metric')} ({val}{(m or {}).get('unit', '')})", TEXT, 2, 48)
            fill_rect(buf, width, height, px + 18, y + 22, pw - 80, 16, (22, 36, 64))
            fill_rect(buf, width, height, px + 18, y + 22, int((pw - 80) * max(0.0, min(1.0, val / mxv))), 16, tone_rgb((m or {}).get("status", "info")))
        gates = list(data.get("gates") or [])
        gates.sort(key=lambda g: 1 if str((g or {}).get("status", "")).upper() == "PASS" else 0)
        for i, g in enumerate(gates[:4]):
            y = py + 276 + i * 38
            anchors[f"gate:{i}"] = (696, y+4, 15)
            st = str((g or {}).get("status", "INFO")).upper()
            gc = EMERALD if st == "PASS" else (AMBER if st == "DEMO" else CRIMSON)
            draw_text(buf, width, height, px + 18, y, f"[{st}] {(g or {}).get('gate', '')} - {(g or {}).get('detail', '')}", gc, 1, 96)
        draw_callouts(buf, width, height, callouts, 780, 148, width - 820, accent)

    for key, cue in active.items():
        draw_focus(buf, width, height, cue, anchors.get(key, (800, 464, 16)))

    # Footer with wrapped narration, wrapped honesty disclaimer, SHA-256 stamp, and progress bar.
    footer_h = 104
    fill_rect(buf, width, height, 0, height - footer_h, width, footer_h, (5, 9, 20))
    fill_rect(buf, width, height, 0, height - footer_h, width, 1, BORDER)
    draw_wrapped(buf, width, height, 36, height - footer_h + 10, width - 72, str(scene.get("narration") or ""), TEXT, 1, 3)
    draw_wrapped(buf, width, height, 36, height - 54, width - 260, "HONESTY: " + str(spec.get("disclaimer") or ""), AMBER, 1, 3)
    sha = str((spec.get("receipt") or {}).get("receipt_sha256") or "")[:14]
    draw_text(buf, width, height, width - 210, height - 26, f"SHA256 {sha}", EMERALD, 1, 24)
    fill_rect(buf, width, height, 0, height - 5, width, 5, (22, 36, 64))
    fill_rect(buf, width, height, 0, height - 5, int(width * max(0.05, min(1.0, progress))), 5, accent)
    return buf


def ffmpeg_escape_path(p: Path) -> str:
    return p.resolve().as_posix().replace("'", "'\\''")


def main() -> int:
    ap = argparse.ArgumentParser(description="TOKN /explain-video Tier-1 Python renderer")
    ap.add_argument("--storyboard", default="storyboard.json")
    ap.add_argument("--out", default="out")
    args = ap.parse_args()

    spec = json.loads(Path(args.storyboard).read_text(encoding="utf-8"))
    out_dir = Path(args.out)
    kf_dir = out_dir / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)

    width = int(spec.get("width", 1280))
    height = int(spec.get("height", 720))
    scenes = spec.get("scenes") or []
    if not scenes:
        print("ERROR: storyboard contains zero scenes", file=sys.stderr)
        return 1

    # Split the still-frame timeline at cue edges and reuse identical states.
    timeline = []
    for i, sc in enumerate(scenes):
        cues = sc.get("focus_cues", [])
        cuts = sorted({0, 1} | {cue[k] for cue in cues for k in ("start_frac", "end_frac")})
        frames = {}
        for start, end in zip(cuts, cuts[1:]):
            fraction = (start + end) / 2
            state = tuple(j for j, cue in enumerate(cues) if cue["start_frac"] <= fraction <= cue["end_frac"])
            if state not in frames:
                suffix = "" if start <= .75 < end else f"_focus_{len(frames)}"
                kf = kf_dir / f"scene_{i + 1:02d}{suffix}.ppm"
                buf = render_keyframe_ppm(spec, sc, len(scenes), width, height, (i + 1) / len(scenes), fraction)
                write_ppm(kf, width, height, buf)
                frames[state] = kf
            timeline.append((frames[state], (end-start)*sc["duration_sec"]))

    wav_path = out_dir / "audio_mix.wav"
    total_dur = mix_audio(Path(args.storyboard), wav_path, scenes)

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print(f"RENDERED_KEYFRAMES: {len(scenes)} scenes in {kf_dir} (ffmpeg not found; install ffmpeg to mux explainer.mp4)")
        return 0

    concat_file = out_dir / "concat.txt"
    lines: List[str] = []
    for kf, dur in timeline:
        lines.append(f"file '{ffmpeg_escape_path(kf)}'")
        lines.append(f"duration {dur:.6f}")
    lines.append(f"file '{ffmpeg_escape_path(timeline[-1][0])}'")
    concat_file.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))

    mp4_path = out_dir / "explainer.mp4"
    cmd = [
        ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-i", str(wav_path),
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(int(spec.get("fps", 30))),
        "-c:a", "aac", "-shortest", str(mp4_path),
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        err_tail = (proc.stderr or "").strip()[-400:]
        print(f"ERROR: ffmpeg failed with exit {proc.returncode}: {err_tail}", file=sys.stderr)
        return proc.returncode
    concat_file.unlink()
    print(f"RENDERED_MP4: {mp4_path} ({len(scenes)} scenes, {total_dur:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
