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
import json
import math
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, Dict, List, Tuple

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


def render_keyframe_ppm(spec: Dict[str, Any], scene: Dict[str, Any], total_scenes: int, width: int, height: int, progress: float) -> bytearray:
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

    if visual == "title_hero":
        cx, cy = 310, 355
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
        samples = list(data.get("samples") or [])
        samples.sort(key=lambda s: 1 if str((s or {}).get("verdict", "")).upper() == "PASS" else 0)
        shown = samples[:7]
        for i, s in enumerate(shown):
            ry = py + 40 + i * 56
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
        for i, p in enumerate(pts):
            sig = str((p or {}).get("sig") or "ns")
            sx, sy = mx(float((p or {}).get("log2_fc") or 0)), my(float((p or {}).get("neg_log10_padj") or 0))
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
        for c in (data.get("corridors") or []):
            src, dst = str((c or {}).get("source", "")), str((c or {}).get("target", ""))
            if src in pos and dst in pos:
                blocked = "BLOCK" in str((c or {}).get("status", "")).upper()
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
        draw_callouts(buf, width, height, callouts, 780, 148, width - 820, accent)

    else:
        px, py, pw, ph = 40, 128, 720, 460
        fill_rect(buf, width, height, px, py, pw, ph, PANEL)
        stroke_rect(buf, width, height, px, py, pw, ph, BORDER, 2)
        metrics = list(data.get("metrics") or [])
        for i, m in enumerate(metrics[:4]):
            y = py + 24 + i * 58
            val = float((m or {}).get("value") or 0)
            mxv = max(1.0, float((m or {}).get("max") or 100))
            draw_text(buf, width, height, px + 18, y, f"{(m or {}).get('label', 'Metric')} ({val}{(m or {}).get('unit', '')})", TEXT, 2, 48)
            fill_rect(buf, width, height, px + 18, y + 22, pw - 80, 16, (22, 36, 64))
            fill_rect(buf, width, height, px + 18, y + 22, int((pw - 80) * max(0.0, min(1.0, val / mxv))), 16, tone_rgb((m or {}).get("status", "info")))
        gates = list(data.get("gates") or [])
        gates.sort(key=lambda g: 1 if str((g or {}).get("status", "")).upper() == "PASS" else 0)
        for i, g in enumerate(gates[:4]):
            y = py + 276 + i * 38
            st = str((g or {}).get("status", "INFO")).upper()
            gc = EMERALD if st == "PASS" else (AMBER if st == "DEMO" else CRIMSON)
            draw_text(buf, width, height, px + 18, y, f"[{st}] {(g or {}).get('gate', '')} - {(g or {}).get('detail', '')}", gc, 1, 96)
        draw_callouts(buf, width, height, callouts, 780, 148, width - 820, accent)

    # Footer with wrapped narration, wrapped honesty disclaimer, SHA-256 stamp, and progress bar.
    footer_h = 104
    fill_rect(buf, width, height, 0, height - footer_h, width, footer_h, (5, 9, 20))
    fill_rect(buf, width, height, 0, height - footer_h, width, 1, BORDER)
    draw_wrapped(buf, width, height, 36, height - footer_h + 10, width - 72, str(scene.get("narration") or ""), TEXT, 1, 2)
    draw_wrapped(buf, width, height, 36, height - 54, width - 260, "HONESTY: " + str(spec.get("disclaimer") or ""), AMBER, 1, 3)
    sha = str((spec.get("receipt") or {}).get("receipt_sha256") or "")[:14]
    draw_text(buf, width, height, width - 210, height - 26, f"SHA256 {sha}", EMERALD, 1, 24)
    fill_rect(buf, width, height, 0, height - 5, width, 5, (22, 36, 64))
    fill_rect(buf, width, height, 0, height - 5, int(width * max(0.05, min(1.0, progress))), 5, accent)
    return buf


def synth_ambient_wav(path: Path, scenes: List[Dict[str, Any]]) -> float:
    sr = 22050
    path.parent.mkdir(parents=True, exist_ok=True)
    freqs = [220.0, 261.63, 329.63, 392.0, 440.0, 523.25]
    total_sec = 0.0
    samples = bytearray()
    for idx, sc in enumerate(scenes):
        dur = max(1.0, float(sc.get("duration_sec", 4.0)))
        total_sec += dur
        n_frames = max(1, int(round(dur * sr)))
        f = freqs[idx % len(freqs)]
        for n in range(n_frames):
            t = n / sr
            env = math.exp(-2.2 * t) * 0.18 + 0.03
            val = math.sin(2.0 * math.pi * f * t) * env
            samples.extend(struct.pack("<h", int(max(-1.0, min(1.0, val)) * 32767)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(samples))
    return total_sec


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

    keyframe_paths: List[Path] = []
    for i, sc in enumerate(scenes):
        buf = render_keyframe_ppm(spec, sc, len(scenes), width, height, (i + 1) / len(scenes))
        kf = kf_dir / f"scene_{i + 1:02d}.ppm"
        write_ppm(kf, width, height, buf)
        keyframe_paths.append(kf)

    wav_path = out_dir / "narration_pulse.wav"
    total_dur = synth_ambient_wav(wav_path, scenes)

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print(f"RENDERED_KEYFRAMES: {len(keyframe_paths)} scenes in {kf_dir} (ffmpeg not found; install ffmpeg to mux explainer.mp4)")
        return 0

    concat_file = out_dir / "concat.txt"
    lines: List[str] = []
    for kf, sc in zip(keyframe_paths, scenes):
        dur = max(1.0, float(sc.get("duration_sec", 4.0)))
        lines.append(f"file '{ffmpeg_escape_path(kf)}'")
        lines.append(f"duration {dur:.2f}")
    if keyframe_paths:
        lines.append(f"file '{ffmpeg_escape_path(keyframe_paths[-1])}'")
    concat_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    mp4_path = out_dir / "explainer.mp4"
    cmd = [
        ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-i", str(wav_path),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(int(spec.get("fps", 30))),
        "-c:a", "aac", "-shortest", str(mp4_path),
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        err_tail = (proc.stderr or "").strip()[-400:]
        print(f"ERROR: ffmpeg failed with exit {proc.returncode}: {err_tail}", file=sys.stderr)
        return proc.returncode
    print(f"RENDERED_MP4: {mp4_path} ({len(keyframe_paths)} scenes, {total_dur:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
