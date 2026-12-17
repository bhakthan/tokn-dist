# Multimodal Video & Audio Decisions with Gemini (`gemini-decision-2`) & Proactive Model Recommendations

> "Score a product demo video on a custom rubric, route a customer support `.wav` call recording, or audit lecture audio — returning calibrated probabilities, SHA-256 media evidence hashes, and per-modality token counts."

Google's Gemini Decisions API is TOKN's multimodal System One decision backend. From v0.3.164 the default model is `gemini-decision-2`; `gemini-decision-1` stays selectable for existing calibrations. Unlike text-only decision models, it accepts **Video**, **Audio**, **Images**, and **PDFs** directly (local files up to 20 MiB inline or public `https://` URIs) and returns calibrated `score`, `choice`, or yes/no (`noul`) probabilities with zero chat-prose parsing.

Compare with:
- [decisions-api](../decisions-api/README.md) for OpenAI / Azure OpenAI text decisions (`gpt-6-luna`).
- [gemini-api](../gemini-api/README.md) for driving the separate `gemini-api` CLI tool (`generate`, `tts`, `image`, `agent_run`).

## Before you start

| Requirement | Why | Check |
|---|---|---|
| TOKN v0.3.164+ (`tokn` on `PATH`) | Ships `gemini-decision-2` as the default, plus `/decide-media`, `tokn system-one media`, and proactive `/models recommend` | `tokn version` |
| Gemini API key ([Google AI Studio](https://aistudio.google.com/apikey)) | Required for live `gemini-decision-2` calls (no key needed for status, `/models recommend`, or air-gap refusal checks) | Check `GEMINI_API_KEY` without printing it |
| Network access to `generativelanguage.googleapis.com` | Gemini Decisions API is cloud-hosted; strictly refused under `--air-gap` / `/offline` | — |
| Optional: local media file (`.mp4`, `.wav`, `.mp3`, etc.) or public `https://` media URL | To score or classify your own clip | — |

### What leaves your machine

- `tokn system-one models gemini-decision-2`, `tokn system-one models gemini-decision-1`, `/decide-media status`, and `/models recommend` run **100% locally** with zero network calls.
- `/decide-media` and `tokn system-one media` send **only** the explicitly named media file/URI and `--task` rubric to Google's Gemini Decisions API (`POST /v1beta/decisions`). Local bytes are SHA-256 hashed in the response audit record; URI query strings are stripped from logs.
- Note that TOKN refuses non-`https://` URIs and YouTube links, and caps inline local media at 20 MiB.

---

## 1. Check readiness & air-gap behavior (offline)

Inspect the built-in catalog entry and check air-gap enforcement without making any API call:

```bash
tokn system-one models gemini-decision-2
tokn system-one models gemini-decision-1
tokn system-one --air-gap status
```

Inside the interactive REPL (`tokn`), run:

```text
/decide-media status
```

- **Auto-detection:** If `GEMINI_API_KEY` is exported in your environment, `/decide-media` and `tokn system-one media` automatically configure `gemini-decision-2` — even if `SYSTEMONE_BACKEND` is unset or pointed at another backend for text decisions.
- **Strict fail-closed under air-gap:** Under `tokn --air-gap` (or `/offline on` in the REPL), Gemini media calls are refused before any network request is attempted. For 100% offline text-only decisions, switch to the on-device engine (`SYSTEMONE_BACKEND=local`, see `tokn system-one models tokn-local`).

---

## 2. Configure `GEMINI_API_KEY` for live scoring

Set your credential in your shell (or `~/.tokn/config/credentials.env`) — never commit real keys into `.env` or git:

**PowerShell**

```powershell
# Load GEMINI_API_KEY from your secret store or prompt securely:
$env:GEMINI_API_KEY = Read-Host -Prompt "Gemini API key" -MaskInput
$env:SYSTEMONE_BACKEND = "gemini"   # optional for /decide-media; required if using `tokn system-one evaluate`
```

**Bash**

```bash
read -rs -p 'Gemini API key: ' GEMINI_API_KEY; echo
export GEMINI_API_KEY
export SYSTEMONE_BACKEND=gemini     # optional for /decide-media
```

Confirm readiness inside the REPL (`tokn`):

```text
/decide-media status
```

Expected: `Ready (SYSTEMONE_BACKEND=gemini)` or `Ready (GEMINI_API_KEY (auto-detected))`.

**Model compatibility.** `gemini-decision-2` is the default. Its noul probabilities span the full [0, 1] range, and its score confidence reflects how tightly the probability mass clusters. `gemini-decision-1` clamps noul to [0.01, 0.99]. TOKN has not yet verified `gemini-decision-2` live, so run one `check` on a non-sensitive clip before you rely on its scores. Existing calibrations can keep the legacy model until you recalibrate:

```powershell
$env:SYSTEMONE_MODEL = "gemini-decision-1"
```

```bash
export SYSTEMONE_MODEL=gemini-decision-1
```

---

## 3. Score & classify Video and Audio in the REPL (`/decide-media`)

Prepare or point to your own sample files (e.g. `demo.mp4`, `call.wav`, `lecture.mp3` — or inspect `rubric-examples.json` for full rubric templates):

### Score a video against a task rubric (`score` mode)

```text
/decide-media score demo.mp4 --task "Evaluate walkthrough clarity and pacing"
```

Customize rubric levels (2–10 levels) and frame sampling resolution (`low`, `medium`, `high`, `ultra_high`):

```text
/decide-media score demo.mp4 --resolution medium --levels "0:Unusable,1:Poor,2:Acceptable,3:Strong,4:Excellent" --task "Evaluate walkthrough clarity and pacing"
```

### Route a customer support audio recording (`choice` mode)

```text
/decide-media choice call.wav --choices resolved,escalate,callback --task "Route customer support call"
```

You can also provide explicit `key=description` definitions so the decision model scores each choice against your exact routing policy (see `rubric-examples.json`).

### Run a binary quality gate on audio (`check` mode)

```text
/decide-media check lecture.mp3 --task "Audio is free of clipping and background noise"
```

Every response prints:
- The SHA-256 digest and byte count (or sanitized `https://` host) of the evaluated media evidence
- Calibrated scores / winning choice / `P(true)` with per-level probability distribution and confidence
- Token usage broken down by modality (e.g. `video=600, text=40`)

---

## 4. Headless CLI automation for scripts & CI (`tokn system-one media`)

Use `tokn system-one media` to emit strict JSON from scripts, CI quality gates, or pipelines:

```bash
# Score a video clip
tokn system-one media \
  --media clip.mp4 \
  --mode score \
  --task "Score product walkthrough"

# Classify and route an audio recording
tokn system-one media \
  --media call.wav \
  --mode choice \
  --choices resolved,escalate,callback \
  --task "Route support call"
```

`--media` is repeatable if you need to evaluate multiple artifacts together (within the 20 MiB total inline limit). To verify offline failure behavior in CI air-gap tests, pass `--air-gap`:

```bash
tokn system-one --air-gap media --media clip.mp4 --mode score --task "Score product walkthrough"
```

---

## 5. Proactive interactive model recommendations & `@` media mentions

TOKN surfaces the right model for the files and keys in your session without guesswork:

1. **REPL startup hint:** When you launch `tokn` in a folder containing video/audio files (such as `.mp4` or `.wav`) and/or `GEMINI_API_KEY`, TOKN automatically prints a concise startup hint showing ready-to-run `/decide-media score ...` commands.
2. **Task-specific recommendations (`/models recommend` / `/decide-media recommend`):**

   ```text
   /models recommend
   ```

   Displays tailored recommendations across categories — **Video & Audio Decisions** (`gemini-decision-2`), **Fast Text Decisions** (when Azure/Microsoft/Jev backends are configured), **Safety/Multimodal Domain** pairings (when a domain mode such as `physai`, `synbio`, or `precmed` is active), and **Air-Gap / On-Device** (`tokn-local` + local GGUF/Ollama).
3. **`@video.mp4` / `@audio.wav` REPL guidance:** Mentioning a media file with `@` in the REPL (for example `@demo.mp4` or `@call.wav`) never crashes as an unreadable binary — instead, TOKN recognizes the modality and prints copy-paste `/decide-media score`, `/decide-media choice`, and `/decide-media check` commands for that exact file.

Run `/learn media-decisions` inside the REPL anytime for an interactive recap.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `Not ready: set GEMINI_API_KEY...` | No key in environment | Export `GEMINI_API_KEY` in your shell or `~/.tokn/config/credentials.env` |
| `unavailable in air-gap/offline mode` | `--air-gap` or `/offline on` is active | Disable air-gap for cloud Gemini calls, or use `SYSTEMONE_BACKEND=local` for text-only offline decisions |
| `exceeds 20 MiB inline cap` | Local video/audio exceeds 20 MiB | Trim/transcode the clip, or pass a public `https://` URI instead |
| `cannot infer supported media MIME type` | Missing or unsupported file extension | Use `.mp4`/`.mov`/`.webm`/`.avi` (video), `.wav`/`.mp3`/`.m4a`/`.aac`/`.ogg`/`.flac`/`.opus` (audio), image, or `.pdf` |
| YouTube URL rejected | Vendor API rejects YouTube links for Decisions | Download or host a direct media file (`https://` or local `<=20 MiB`) |
| Scores shifted after upgrading | `gemini-decision-2` is now the default | Set `SYSTEMONE_MODEL=gemini-decision-1` to keep the old model, or recalibrate on `gemini-decision-2` |
