#!/usr/bin/env node
// TOKN /explain-video Kinetic Caption Exporter (CommonJS .cjs — works in ESM & CJS repos)
const fs = require("fs");
const path = require("path");

const specPath = process.argv[2] || "storyboard.json";
const outDir = process.argv[3] || "cpp";
const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));
const cues = Array.isArray(spec.captions) ? spec.captions : [];
if (cues.length === 0) {
  console.error("ERROR: storyboard contains zero caption cues");
  process.exit(1);
}

function fmtTime(ms, sep) {
  const safe = Math.max(0, Math.round(Number(ms) || 0));
  const h = String(Math.floor(safe / 3600000)).padStart(2, "0");
  const m = String(Math.floor((safe % 3600000) / 60000)).padStart(2, "0");
  const s = String(Math.floor((safe % 60000) / 1000)).padStart(2, "0");
  const rem = String(safe % 1000).padStart(3, "0");
  return h + ":" + m + ":" + s + sep + rem;
}

function sanitizeSRT(text) {
  return String(text || "")
    .replace(/\r\n/g, "\n")
    .replace(/\n{2,}/g, "\n")
    .replace(/-->/g, "->")
    .trim();
}

function escapeVTT(text) {
  return sanitizeSRT(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

const srt = cues.map((c, i) =>
  (i + 1) + "\n" +
  fmtTime(c.start_ms, ",") + " --> " + fmtTime(c.start_ms + c.duration_ms, ",") + "\n" +
  sanitizeSRT(c.text) + "\n"
).join("\n");

const vtt = "WEBVTT\n\n" + cues.map((c) =>
  fmtTime(c.start_ms, ".") + " --> " + fmtTime(c.start_ms + c.duration_ms, ".") + "\n" +
  escapeVTT(c.text) + "\n"
).join("\n");

fs.mkdirSync(outDir, { recursive: true });
fs.writeFileSync(path.join(outDir, "captions.srt"), srt, "utf8");
fs.writeFileSync(path.join(outDir, "captions.vtt"), vtt, "utf8");
console.log("CAPTIONS_WRITTEN: " + cues.length + " cues to " + outDir);
