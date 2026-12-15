#!/usr/bin/env python3
"""TOKN /explain-video offline speech and stereo mix for the C++ engine."""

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

if __name__ == "__main__":
    story = Path(sys.argv[1] if len(sys.argv) > 1 else "storyboard.json")
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "out/narration.wav")
    spec = json.loads(story.read_text(encoding="utf-8"))
    mix_audio(story, out, spec["scenes"], story.parent / "out")
