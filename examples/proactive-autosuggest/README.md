# Proactive Context-Aware Next-Steering Suggestions (`/suggest`)

> "Watch TOKN analyze live tool outputs mid-turn and propose your exact next steering move before the agent finishes — powered by your cloud model or an air-gapped local model at $0 marginal cost."

When a multi-step agent turn is running in `tokn agent-repl` (or `tokn`), TOKN
streams bounded, secret-redacted live tool observations to your configured
model and surfaces a concrete next-steering suggestion right in the terminal.
You can continue immediately with `Enter`, queue a follow-up with `Ctrl+Q`,
edit at the prompt with `Tab`, or dismiss cleanly without interrupting work.

This walkthrough targets **TOKN v0.3.178+** on the **Community tier** (no
trial or license required). `verify.py` runs 100% offline with zero API keys
to validate the fixture; the interactive REPL steps work with either a Cloud
provider (OpenAI, Anthropic, Azure OpenAI, Gemini) or an Air-Gap Local server
(`llama.cpp` `llama-server` or Ollama).

> **First time using TOKN? Four words in plain English:**
> - **Proactive next steer (`/suggest`)** = while a turn is running (or right after it finishes), TOKN watches real tool outputs and suggests the single most useful next prompt to send.
> - **Mid-sentence inline autocomplete** = as you type a longer prompt (4+ words) and pause briefly (~500ms), TOKN predicts the rest of your sentence in muted gray ghost text right after your cursor (`Tab` / `→` accept, `Alt+→` word-by-word, `Esc` dismiss).
> - **Live-model first, `0-tok` safety lock** = your active cloud or local model writes contextual suggestions first with zero boilerplate filler; authoritative safety/domain boundary detents stay locked to their verified unlock path so small models cannot override clinical or safety gates.
> - **Air-gap local (`◎ LOCAL`)** = passing `--air-gap --sovereignty LOCAL` with `llama-server` or Ollama keeps every prompt, observation, and ghost completion strictly on your machine with zero cloud egress.

## Before you start

| Requirement | Why |
|---|---|
| **TOKN v0.3.177+** (`tokn` on `PATH`) | Ships proactive mid-run & prompt-time `/suggest`, `Ctrl+Q`/`Ctrl+D`/`Alt+D`/single-`Esc` bindings, and `/learn autosuggest` — download from the [latest release](https://github.com/bhakthan/tokn-dist/releases/latest) |
| **Go 1.22+** (`go` on `PATH`) | Runs `go test -v ./...` inside the sample `workspace/` package |
| **One model backend** *(choose Cloud or Local)* | **Cloud** (OpenAI, Anthropic, or Azure OpenAI key) **OR** **Air-Gap Local** (`llama-server` GGUF or `ollama`, $0) |
| **Python 3.9+** *(optional, stdlib-only)* | Runs `verify.py` offline to verify the fixture, hygiene rules, and failing baseline test |

## What's in this folder

```text
proactive-autosuggest/
├── workspace/
│   ├── go.mod                   # Synthetic Go module (example.com/ledger, go 1.22)
│   ├── ledger.go                # Contains two realistic bugs: overdraft in Transfer & zero divisor in FeeRatio
│   └── ledger_test.go           # TestTransferOverdraft fails out of the box to spark real mid-run suggestions
├── custom-prompt.example.md     # PRM006-safe template to copy to .nospace/prompts/autosuggest/next-steer.md
├── verify.py                    # 100% offline stdlib verifier (zero API keys needed)
├── .env.example                 # Prescriptive Cloud + Air-Gap Local env placeholders (zero real secrets)
├── .gitignore                   # Excludes .nospace/, .tokn/, .env, *.log, work/, __pycache__/
└── README.md                    # This step-by-step walkthrough
```

### Why the sample `workspace/` has two planted bugs

`workspace/ledger.go` implements two small accounting helpers:

1. `Transfer(fromBal, toBal, amount int) (int, int, error)` checks `amount <= 0`
   but forgets to reject `amount > fromBal`, allowing an overdraft.
2. `FeeRatio(fee, total int) int` computes `(fee * 100) / total` without guarding
   `total == 0`, panicking on divide-by-zero.

`workspace/ledger_test.go` includes `TestTransferOverdraft`, which currently
**fails**. When you ask TOKN to read both files and run `go test -v ./...`
*without editing anything yet*, the live model observes the real code and test
failure mid-run and proposes concrete next moves — such as fixing the overdraft
guard and adding a zero-divisor check + regression test.

---

## How it works: mid-run vs. prompt-time popups

During an active multi-step turn, TOKN streams bounded, secret-redacted
live tool calls and outputs to your configured model sidecar and
displays a contextual suggestion **before the turn completes**:

```text
  ↳ Next steer  <concrete contextual instruction>  (<short gap reason> · model: <model>)
    [Enter] continue next · [Ctrl+Q] queue · [Ctrl+D] dismiss
```

Once the turn finishes, if you have not already accepted, queued, or dismissed
the suggestion, the prompt-time bar appears under your empty REPL prompt:

```text
  ↳ Next steer  <concrete contextual instruction>  (<short gap reason> · model: <model>)
    [Enter] continue · [Tab] edit · [Ctrl+Q] queue · [Esc / Alt+D] dismiss
```

- **Live model speaks first:** Normal active runs use your configured cloud or
  local model — never generic boilerplate filler.
- **Zero-token (`0-tok`) deterministic path:** Fires immediately only when no
  live model is configured or a hard safety/domain boundary detent holds;
  otherwise it acts as a silent resilience fallback if the model call times out
  or fails.

---

## Step 0 — Verify the fixture offline & stage a scratch workspace

From `examples/proactive-autosuggest/`, run the offline Python verifier first:

```sh
python verify.py
```

If `tokn` is already installed on your machine, you can also verify binary
flag support (`--air-gap`, `--sovereignty`, `--model-provider`):

```sh
python verify.py --tokn tokn
```

Next, copy `workspace/` into a temporary scratch directory so live edits,
`.nospace/`, and `.tokn/` session state never clutter your checkout, and keep
`TOKN_NO_REGISTER=1` and `TOKN_NO_UPDATE_CHECK=1` active:

**PowerShell**

```powershell
$WORK = Join-Path $env:TEMP ("tokn-autosuggest-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $WORK | Out-Null
Copy-Item -Recurse .\workspace (Join-Path $WORK "workspace")
Copy-Item .\custom-prompt.example.md $WORK
Set-Location $WORK
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
```

**Bash**

```bash
WORK="${TMPDIR:-/tmp}/tokn-autosuggest-$$"
mkdir -p "$WORK"
cp -R ./workspace "$WORK/workspace"
cp ./custom-prompt.example.md "$WORK/"
cd "$WORK"
export TOKN_NO_REGISTER=1
export TOKN_NO_UPDATE_CHECK=1
```

---

## Step 1 — Cloud quickstart & seeing your first mid-run popup

All three cloud paths below run on the **Community tier** (no trial or license
needed). Pick ONE provider from `.env.example`, set its environment variable(s)
in your trusted shell, and launch `tokn agent-repl` pointing at `./workspace`.

### Option 1A — OpenAI

**PowerShell**

```powershell
$env:OPENAI_API_KEY = "sk-your-openai-api-key"
tokn agent-repl --repo-root ./workspace --model-provider openai -m gpt-4.1 --mcp-disabled
```

**Bash**

```bash
export OPENAI_API_KEY="sk-your-openai-api-key"
tokn agent-repl --repo-root ./workspace --model-provider openai -m gpt-4.1 --mcp-disabled
```

### Option 1B — Anthropic

**PowerShell**

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-your-anthropic-api-key"
tokn agent-repl --repo-root ./workspace --model-provider anthropic -m claude-sonnet-4-5 --mcp-disabled
```

**Bash**

```bash
export ANTHROPIC_API_KEY="sk-ant-your-anthropic-api-key"
tokn agent-repl --repo-root ./workspace --model-provider anthropic -m claude-sonnet-4-5 --mcp-disabled
```

### Option 1C — Azure OpenAI

**PowerShell**

```powershell
$env:AZURE_OPENAI_ENDPOINT = "https://your-resource.openai.azure.com/openai/v1"
$env:AZURE_OPENAI_API_KEY = "your-azure-openai-api-key"
$env:AZURE_OPENAI_DEPLOYMENT = "your-deployment-name"
$env:AZURE_OPENAI_USE_DEFAULT_CREDENTIAL = "false"
tokn agent-repl --repo-root ./workspace --model-provider azure-openai -m $env:AZURE_OPENAI_DEPLOYMENT --mcp-disabled
```

**Bash**

```bash
export AZURE_OPENAI_ENDPOINT="https://your-resource.openai.azure.com/openai/v1"
export AZURE_OPENAI_API_KEY="your-azure-openai-api-key"
export AZURE_OPENAI_DEPLOYMENT="your-deployment-name"
export AZURE_OPENAI_USE_DEFAULT_CREDENTIAL=false
tokn agent-repl --repo-root ./workspace --model-provider azure-openai -m "$AZURE_OPENAI_DEPLOYMENT" --mcp-disabled
```

*(Prefer an offline local model at $0 cost instead? Jump to [Step 4](#step-4--air-gap-local-walkthrough---air-gap---sovereignty-local) and use the exact same REPL prompts below.)*

### Trigger a multi-step audit turn

1. Inside the REPL, enable autopilot permissions so multi-step read/test tools
   run smoothly without pausing on each step (or press `Shift+Tab` until
   `autopilot` is shown):

   ```text
   /permissions mode autopilot
   ```

   *(Exact syntax check: the command is `/permissions mode autopilot`, with `mode`.)*

2. Send this read-only audit prompt:

   ```text
   Read ledger.go and ledger_test.go, run go test -v ./..., and report every bug you find without editing any files yet.
   ```

3. Watch the terminal as TOKN reads `ledger.go`, reads `ledger_test.go`, and
   executes `go test -v ./...` (`TestTransferOverdraft` fails). **Before the
   turn finishes**, the live mid-run suggestion pops up:

   ```text
     ↳ Next steer  Fix Transfer to reject amount > fromBal and re-run go test -v ./...  (TestTransferOverdraft failed · model: gpt-4.1)
       [Enter] continue next · [Ctrl+Q] queue · [Ctrl+D] dismiss
   ```

*(Exact wording and model label reflect your chosen provider/model and live context.)*

---

## Step 2 — Practice active-run keyboard shortcuts (while a turn is running)

Start another multi-step prompt (for instance asking TOKN to audit `FeeRatio`
edge cases and run `go test -v ./...`) and practice the three mid-run bindings
**while the turn is still executing** (verified on Windows ConPTY & POSIX):

| Shortcut (while running) | Condition | What it does | Expected terminal line |
|---|---|---|---|
| **`Enter`** | Type-ahead buffer is empty | Accepts & queues the active mid-run suggestion to run automatically the moment the current turn finishes | `⏎ continuing with next steer: <suggested prompt>` |
| **`Ctrl+Q`** | Any time mid-run | Queues whatever you typed in your type-ahead buffer — **or** queues the active mid-run suggestion if your buffer is empty | `⏎ queued next steer: <prompt>` *(marked `(queued)`)* |
| **`Ctrl+D`** | Mid-run popup visible | Dismisses the mid-run popup cleanly **without** stopping or interrupting the active turn | `✕ next-steer suggestion dismissed` |

> **Why `Ctrl+D` instead of `Esc` during a run:** While an agent turn is
> actively running, `Esc` and `Ctrl+C` stay bound to **stopping the run**.
> `Ctrl+D` dismisses only the mid-run suggestion overlay so your active turn
> finishes uninterrupted.

Try **`Ctrl+Q`** on one running turn while typing a custom follow-up (or with an
empty buffer to queue the suggestion), and try **`Ctrl+D`** on another running
turn to confirm the turn keeps streaming smoothly to completion.

---

## Step 3 — Practice prompt-time shortcuts, `/suggest` commands & disabling

Once a turn completes and the prompt is idle, the prompt-time bar appears:

```text
  ↳ Next steer  <concrete contextual instruction>  (<short gap reason> · model: <model>)
    [Enter] continue · [Tab] edit · [Ctrl+Q] queue · [Esc / Alt+D] dismiss
```

### Prompt-time keyboard shortcuts (at the idle empty prompt)

| Shortcut (idle prompt) | What it does |
|---|---|
| **`Enter`** | Executes the active suggestion immediately as your next turn |
| **`Tab`** | Stages the active suggestion into your editable prompt buffer so you can inspect or tweak it before pressing `Enter` (use `Ctrl+U` to clear the line) |
| **`Ctrl+Q`** | Queues the active suggestion (or your typed line); press `Enter` on an empty line to execute the queued prompt |
| **`Esc`** *(single press)* or **`Alt+D`** | Dismisses the active suggestion cleanly **without** arming double-`Esc` rewind (`Esc Esc`) |

Try pressing **`Tab`** first so you can inspect and refine a suggestion (for
example adding `"and add TestFeeRatioZeroTotal in ledger_test.go"`), then press
`Enter` to watch TOKN fix both bugs and pass all tests!

### Step 3B — Mid-sentence inline AI ghost-text autocomplete (while typing)

As you type a natural-language prompt in the REPL, once you cross the **word &
length threshold** (default **4 words** and **18 characters**) and pause
briefly (default **500ms** cloud / **700ms** local air-gap), TOKN calls your
configured model in the background and renders the predicted remaining sentence
in muted gray ghost text right after your cursor:

```text
◈ default ❯ Fix the overdraft bug in ledger.go and handle zero totals in FeeRatio, then run the tests.
                                                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                                                  muted gray inline ghost text (cursor stays after "and")
```

Short prompts (under 4 words, like `Fix bug`), slash commands (`/…`), shell
escapes (`!…`), and `@file` mentions never trigger inline AI ghost text so
normal command and file completion stay instantaneous.

| Shortcut (while typing with ghost text) | What it does |
|---|---|
| **`Tab`** or **`→` (Right Arrow at end-of-line)** | Accepts the full inline AI completion directly into your edit buffer |
| **`Alt+→`** or **`Ctrl+→`** *(at end-of-line)* | Accepts **one word at a time** so you can steer clause by clause |
| **Keep typing matching characters** | Ghost text shrinks character-by-character with zero flicker and zero extra model calls |
| **`Esc`** *(single press)* or **`Alt+D`** | Dismisses the ghost text cleanly without touching your typed text or arming `Esc Esc` rewind |
| **`Enter`** | Erases any unaccepted ghost text and submits **only** what you actually typed |

Try it live right after your Step 1 audit turn:

1. Type `Fix bug` and pause 1 second — confirm **zero** ghost text appears (below the 4-word threshold). Press `Ctrl+U` to clear.
2. Type `Fix the overdraft bug in ledger.go and` (do **not** press `Enter`) and pause ~0.5–2 seconds. Watch the gray continuation appear right after your cursor.
3. Tap **`Alt+→`** once or twice to accept word-by-word, then press **`→`** (or **`Tab`**) to accept the rest of the sentence.
4. On a fresh prompt, type `Add a unit test for FeeRatio when` and wait for ghost text, then press single **`Esc`** to dismiss it without losing what you typed.

### Slash commands (`/suggest` & `/learn autosuggest`)

Control both proactive next-steering and inline autocomplete from the prompt:

```text
/suggest                           # show next-steer + inline autocomplete status
/suggest status                    # same as /suggest
/suggest refresh                   # ask the configured model for a fresh next-steer suggestion
/suggest inline on                 # enable mid-sentence inline ghost-text autocomplete
/suggest inline off                # disable inline ghost text while keeping mid-run /suggest popups
/suggest complete Fix the overdraft bug in ledger.go and   # test inline completion directly
/suggest accept                    # execute the active next-steer suggestion immediately
/suggest queue                     # queue the active next-steer suggestion
/suggest dismiss                   # dismiss the active next-steer suggestion
/suggest off                       # turn off both proactive next-steer and inline autocomplete
/suggest on                        # re-enable both
/learn autosuggest                 # open the interactive built-in lesson
```

### Tuning & disabling via environment variables

Set `TOKN_AUTOSUGGEST=off` to disable both features, or `TOKN_AUTOCOMPLETE=off`
to disable only mid-sentence inline ghost text. You can also tune the word
threshold (`2`–`20`, default `4`) and idle pause (`150`–`5000` ms, default
`500` cloud / `700` local):

**PowerShell**

```powershell
$env:TOKN_AUTOCOMPLETE_MIN_WORDS = "4"
$env:TOKN_AUTOCOMPLETE_DELAY_MS = "500"
# Disable only inline ghost text:  $env:TOKN_AUTOCOMPLETE = "off"
# Disable both features:           $env:TOKN_AUTOSUGGEST = "off"
tokn agent-repl --repo-root ./workspace --mcp-disabled
```

**Bash**

```bash
export TOKN_AUTOCOMPLETE_MIN_WORDS=4
export TOKN_AUTOCOMPLETE_DELAY_MS=500
# Disable only inline ghost text:  export TOKN_AUTOCOMPLETE=off
# Disable both features:           export TOKN_AUTOSUGGEST=off
tokn agent-repl --repo-root ./workspace --mcp-disabled
```

---

## Step 4 — Air-Gap Local walkthrough (`--air-gap --sovereignty LOCAL`)

You can run the entire live mid-run and prompt-time `/suggest` loop **100%
offline on your own machine** at **$0 cost** with zero cloud egress.

### Option 4A — `llama.cpp` (`llama-server` GGUF)

1. Start `llama-server` on loopback (`127.0.0.1`) in Terminal 1 with **2 parallel
   slots (`-np 2`)**, generous total context (**`-c 32768`** — or `-c 16384` on
   tighter VRAM), and **`--reasoning-budget 0`** for Qwen3 / Qwen3.5 GGUF
   models:

   ```sh
   llama-server -m /path/to/your-model.gguf --host 127.0.0.1 --port 18088 --alias local-coder -c 32768 -np 2 --reasoning-budget 0
   ```

   **Why `-c 32768 -np 2` and `--reasoning-budget 0` matter:**
   - `llama-server` divides the total KV cache `-c` evenly across `-np` slots
     (`32768 / 2 = 16384` tokens per slot, or `16384 / 2 = 8192` tokens per
     slot). Giving `-np 2` ensures ≥8K–16K context per slot **and** allows the
     mid-run autosuggest sidecar to run concurrently on slot 1 while the main
     agent turn executes on slot 0 instead of blocking behind it.
   - `--reasoning-budget 0` suppresses verbose internal thinking loops on
     Qwen3/3.5 GGUF checkpoints so local turns and mid-run suggestions appear
     quickly.

2. In Terminal 2 (inside `$WORK`), point TOKN at the local server with air-gap
   and `LOCAL` sovereignty enforced:

   **PowerShell**

   ```powershell
   $env:GGUF_SERVER_URL = "http://127.0.0.1:18088/v1"
   $env:TOKN_NO_REGISTER = "1"
   $env:TOKN_NO_UPDATE_CHECK = "1"
   tokn agent-repl --repo-root ./workspace --model-provider gguf -m local-coder --air-gap --sovereignty LOCAL --mcp-disabled
   ```

   **Bash**

   ```bash
   export GGUF_SERVER_URL=http://127.0.0.1:18088/v1
   export TOKN_NO_REGISTER=1
   export TOKN_NO_UPDATE_CHECK=1
   tokn agent-repl --repo-root ./workspace --model-provider gguf -m local-coder --air-gap --sovereignty LOCAL --mcp-disabled
   ```

### Option 4B — Ollama

1. Stage a tool-capable local model once before disconnecting (for example
   `ollama pull qwen2.5-coder:7b` or `ollama pull qwen3:8b`).
2. Launch TOKN against local Ollama with `--air-gap --sovereignty LOCAL`:

   **PowerShell**

   ```powershell
   $env:OLLAMA_HOST = "http://127.0.0.1:11434"
   $env:TOKN_NO_REGISTER = "1"
   $env:TOKN_NO_UPDATE_CHECK = "1"
   tokn agent-repl --repo-root ./workspace --model-provider ollama -m qwen2.5-coder:7b --air-gap --sovereignty LOCAL --mcp-disabled
   ```

   **Bash**

   ```bash
   export OLLAMA_HOST=http://127.0.0.1:11434
   export TOKN_NO_REGISTER=1
   export TOKN_NO_UPDATE_CHECK=1
   tokn agent-repl --repo-root ./workspace --model-provider ollama -m qwen2.5-coder:7b --air-gap --sovereignty LOCAL --mcp-disabled
   ```

Once connected, run `/permissions mode autopilot`, send the Step 1 audit prompt,
and verify that mid-run suggestions appear on-device with zero outbound network
calls.

---

## Step 5 — Privacy, safety filtering & customizing the prompt

### Built-in privacy & safety rails

- **Secret & hazard scrubbing:** Before any observation reaches the sidecar or
  any suggestion reaches your prompt or queue, TOKN's built-in secret scrubber strips detected
  secrets and tokens, and TOKN blocks destructive shell commands (`rm -rf`,
  `git push --force`, `git reset --hard`, `DROP TABLE`, etc.) as well as
  unfilled `<placeholder>` templates.
- **Tainted & `StreamerMode` remote withholding:** On tainted sessions (`PHI`,
  `ITAR`, `BIOSAFETY`, `PRIVILEGED`) or when `StreamerMode` is enabled with a
  remote cloud model, TOKN withholds raw prompts, answers, live tool
  observations, and tool arguments — and suppresses remote mid-sentence inline
  autocomplete completely (as well as any typed line containing a detected
  secret). Local air-gap models (`◎ LOCAL`) keep all context strictly on-device.

### Customizing the suggestion prompts (without recompiling)

TOKN treats prompt text as data, not compiled code. Override either prompt by
placing a Markdown file under `.nospace/prompts/autosuggest/` (project-local)
or `~/.nospace/prompts/autosuggest/` (user-global):

- Next-steering popups: `next-steer.md`
- Mid-sentence inline ghost text: `inline-complete.md`

Try the supplied `custom-prompt.example.md` in your scratch workspace:

**PowerShell**

```powershell
$promptDir = Join-Path $WORK "workspace\.nospace\prompts\autosuggest"
New-Item -ItemType Directory -Force -Path $promptDir | Out-Null
Copy-Item .\custom-prompt.example.md (Join-Path $promptDir "next-steer.md")
```

**Bash**

```bash
mkdir -p "$WORK/workspace/.nospace/prompts/autosuggest"
cp ./custom-prompt.example.md "$WORK/workspace/.nospace/prompts/autosuggest/next-steer.md"
```

> **Prompt override contract (PRM006):** Keep custom overrides focused strictly
> on compact JSON output (`{"text":"...","reason":"..."}`). Never ask the
> suggestion model for scratchpad or reasoning fields.

Run `/suggest refresh` inside the REPL (or start another turn) to see your
override take effect immediately.

---

## Troubleshooting

| Symptom | Cause & fix |
|---|---|
| No mid-run popup appeared during a quick prompt | A single-step prompt that finishes in one response has no tool stream to watch mid-run. Use a multi-step prompt (read files + run `go test -v ./...`) or run `/suggest refresh` at the prompt. |
| `llama-server` stalls mid-run suggestion until the turn ends | Ensure `llama-server` was started with `-np 2` and enough total context (`-c 32768` or `-c 16384`). Add `--reasoning-budget 0` for Qwen3/3.5 GGUF models. |
| `/permissions autopilot` reports an unknown subcommand | Use the full subcommand `/permissions mode autopilot`, or press `Shift+Tab` to cycle modes. |
| `Esc` stopped my running agent instead of dismissing the popup | While a turn is running, `Esc` and `Ctrl+C` stop the turn; use **`Ctrl+D`** to dismiss a mid-run popup without interrupting work. At an idle prompt, single `Esc` or `Alt+D` dismisses the popup without arming `Esc Esc` rewind. |
| Suggestions no longer appear at all | Run `/suggest status` to inspect state; run `/suggest on` or unset `TOKN_AUTOSUGGEST=off`. |

---

## Cleanup

Leave and delete your temporary scratch directory when finished. Never commit
`.nospace/`, `.tokn/`, `.env`, or `*.log` files back into source control.

**PowerShell**

```powershell
Set-Location $HOME
Remove-Item -Recurse -Force $WORK
```

**Bash**

```bash
cd "$HOME"
rm -rf -- "$WORK"
```
