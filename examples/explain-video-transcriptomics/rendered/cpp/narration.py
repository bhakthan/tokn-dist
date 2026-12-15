#!/usr/bin/env python3
"""Render the studio score from the compiled renderer's --timeline JSON."""

import json
import math
import struct
import sys
import wave
from pathlib import Path

RATE = 44_100
TAU = math.tau
CHORDS = (
    (38, 50, 57, 64, 69),  # D suspended
    (34, 46, 53, 57, 62),
    (41, 48, 55, 60, 64),
    (36, 48, 55, 62, 64),
    (31, 43, 50, 57, 58),
    (38, 50, 57, 62, 66),
)


def smooth(x):
    u = max(0, min(1, x))
    return u * u * (3 - 2 * u)


def scene_pcm(index, samples, alert):
    chord = CHORDS[index % len(CHORDS)]
    bass, root, fifth, color, top = (TAU * 440 * 2 ** ((key - 69) / 12) for key in chord)
    pcm = bytearray(samples * 4)
    sin, exp = math.sin, math.exp
    for i in range(samples):
        t, tail = i / RATE, (samples - 1 - i) / RATE
        swell = smooth(t / 0.64) * smooth(tail / 0.56)
        drift = 0.24 * sin(1.38 * t + index)
        base = 0.15 * sin(bass * t) + 0.09 * sin(root * t + drift)
        body = 0.077 * sin(fifth * t - drift) + 0.065 * sin(color * t + drift)
        air_l = 0.056 * sin(top * t - drift) + 0.047 * sin(1.002 * root * t)
        air_r = 0.056 * sin(top * t + drift + 0.7) + 0.047 * sin(0.998 * root * t)
        pad = swell * (0.84 + 0.13 * sin(1.7 * t + index))

        # A struck partial at the cut and a quieter, delayed stereo answer.
        bell = smooth(t / 0.015) * exp(-2.35 * t) * (
            0.134 * sin(2 * top * t) + 0.046 * sin(4.014 * top * t)
        )
        delay = max(0, t - 0.192)
        echo = 0.075 * smooth(delay / 0.024) * exp(-2.0 * delay) * sin(3 * fifth * delay)
        pulse = 0.0
        if alert:
            phase = t % 1.48
            pulse = 0.138 * smooth(phase / 0.034) * exp(-5.8 * phase) * sin(
                bass * phase + 2.1 * (1 - exp(-18 * phase))
            )
        gain = 32767 * smooth(t / 0.012) * smooth(tail / 0.15)
        left = pad * (base + body + air_l) + bell + 0.43 * echo + pulse
        right = pad * (base + 0.87 * body + air_r) + 0.73 * bell + echo + pulse
        struct.pack_into("<hh", pcm, i * 4, round(gain * left), round(gain * right))
    return pcm


def main():
    if len(sys.argv) != 3:
        raise SystemExit("Usage: tokn_explainer --timeline | python cpp/narration.py - out/narration.wav")
    source, output = sys.argv[1], Path(sys.argv[2])
    spec = json.load(sys.stdin) if source == "-" else json.loads(Path(source).read_text(encoding="utf-8"))
    scenes, fps = spec["scenes"], spec["fps"]
    if not scenes or fps <= 0:
        raise SystemExit("Empty or invalid scene timeline.")
    output.parent.mkdir(parents=True, exist_ok=True)
    total_frames = 0
    with wave.open(str(output), "wb") as track:
        track.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        for index, scene in enumerate(scenes):
            frames = max(fps, round(scene["duration_sec"] * fps))
            if frames != scene["frames"]:
                raise SystemExit(f"Scene {index + 1}: audio and video frame clocks disagree.")
            # Round cumulative boundaries, not independent sample counts.
            start = round(total_frames * RATE / fps)
            total_frames += frames
            stop = round(total_frames * RATE / fps)
            track.writeframes(scene_pcm(index, stop - start, scene["alert"]))
    print(f"AUDIO_SYNTH_SYNCED: {len(scenes)} scenes, {total_frames / fps:.3f}s, stereo {RATE} Hz",
          file=sys.stderr)


if __name__ == "__main__":
    main()
