# Terminal UI & Mission Control (`/topbar`, `/tasks`, `/theme`, `/keys`, `/learn`, `/playground`)

> "See every running subagent, shell, workflow, and safety gate in one pinned dock — then steer, inspect logs, theme for accessibility, learn all 38 domains, and save standalone HTML playgrounds without leaving the terminal."

TOKN v0.3.145 upgrades the interactive REPL into a full Mission Control workspace while preserving native terminal scrollback and standard coding-CLI muscle memory.

## Before you start

| Requirement | Why |
|---|---|
| TOKN v0.3.145+ (`tokn` on `PATH`) | Ships the pinned TopBar, `/tasks` TUI, 7 WCAG themes, 38-domain `/learn`, and `/playground` HTML export |
| Modern terminal emulator | Windows Terminal, Ghostty, WezTerm, iTerm2, VS Code terminal, or xterm-256color (`OSC 9;4` taskbar progress activates in supported terminals) |
| Model / API key | **Not needed** for exploring `/topbar`, `/tasks`, `/theme`, `/statusline`, `/keys`, `/learn`, or `/playground`; required only when running live prompts or `/every` loops |

Never commit `.nospace/`, `.tokn/`, `.env`, or generated playground files. Start inside a temporary scratch directory so your working tree stays clean.

---

## 1. Open an isolated scratch session

**PowerShell**

```powershell
$WORK = Join-Path $env:TEMP ("tokn-tui-demo-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $WORK | Out-Null
Set-Location $WORK
git init --quiet
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
tokn
```

**Bash**

```bash
WORK="${TMPDIR:-/tmp}/tokn-tui-demo-$$"
mkdir -p "$WORK" && cd "$WORK"
git init --quiet
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
tokn
```

---

## 2. Pinned TopBar activity dock & OS taskbar progress (`/topbar`, `Ctrl+X g`)

By default (`auto`), TOKN pins a fixed activity dock at row 1 using scroll-region pinning so normal conversation output scrolls cleanly underneath:

- **What it tracks live:** active subagents, background shells (with last output line), dynamic workflows, scheduled `/every` and `/after` loops, automatic `STUCK` alerts (tasks idle >3 minutes), domain safety-gate pulse, local vs. cloud model badge, git branch/dirty flag, and live context-budget gauge.
- **Native OS progress & title:** emits `OSC 9;4` taskbar progress indicators (Windows Terminal, Ghostty, WezTerm, ConEmu, iTerm2) and sanitized `OSC 0` tab titles. Automatically disabled when `TERM=dumb` or `CI` is set.

Try switching density modes inside the REPL (or press **`Ctrl+X g`** to cycle):

```text
/topbar status
/topbar full
/topbar compact
/topbar auto
/topbar off
```

| Mode | Layout |
|---|---|
| `auto` | 1 pinned row that swaps cleanly between idle telemetry and live running work |
| `compact` | 1 dense single-line status & activity strip |
| `full` | 2 pinned rows (live activity strip + domain/safety/context telemetry) |
| `off` | Disables scroll-region pinning and restores full native scrollback |

---

## 3. Interactive `/tasks` Mission Control split-pane TUI (`Ctrl+X t` / `Alt+T`)

Launch the live split-pane dashboard at any time with **`Ctrl+X t`**, **`Alt+T`**, or **`/tasks`**:

```text
/tasks
```

Mission Control refreshes every 500ms across **6 filter tabs** (`Tab` or keys `1`–`6`):

1. `All` — every active, scheduled, stuck, and recently finished item
2. `Agents` — running, idle, and completed subagents
3. `Shells` — background shell commands (`!<cmd>` or backgrounded turns)
4. `Workflows` — multi-agent dynamic workflow runs
5. `Loops` — `/every` and `/after` scheduled prompts
6. `Plan` — active session plan items

Inside the dashboard:

| Key | Action |
|---|---|
| `↑` / `↓` | Select task in the left pane |
| `Tab` or `1`–`6` | Switch category tab |
| `s` | **Steer inline** — send a message to an idle agent without leaving `/tasks` |
| `l` | **Inspect full log** in the scrollable detail pane (`PgUp`/`PgDn`, `Esc` back) |
| `x` | **Cancel / kill** the selected running or stuck item |
| `c` | Clean finished rows from the list |
| `r` | Force an immediate refresh |
| `q` | Close Mission Control and return to the REPL prompt |

If you have a live model configured, test backgrounding mid-turn: start a prompt, press **`Ctrl+X b`** (or **`Ctrl+B`**) to move it to the background, then press **`Ctrl+X t`** to watch and steer it in Mission Control.

---

## 4. 7 WCAG-verified themes, status line & Turn Economy Receipt

Switch across all 7 built-in palettes, customize your prompt accent, and configure your footer widgets:

```text
/theme list
/theme colorblind
/theme nord
/theme dracula
/theme light
/theme high-contrast
/theme minimal
/theme auto
/color cyan
```

- **`colorblind`** uses an Okabe-Ito daltonized palette (sky blue / amber / vermilion) with no red/green dependency.
- **`minimal`** provides a monochrome / `NO_COLOR`-friendly look (`TOKN_THEME=auto` also honors `NO_COLOR`, `TOKN_THEME`, and light `COLORFGBG`).

Customize the live status line (`/statusline`, alias `/footer`) with any subset of widgets (`mode`, `posture`, `git`, `model`, `effort`, `context`, `cost`, `cache`, `tasks`, `safety`, `vim`, `custom`) or wire an external JSON-reading status command:

```text
/statusline show
/statusline items mode,posture,git,model,context,cost,tasks,safety
/statusline reset
```

After every agent turn completes, TOKN prints a 1-line **Turn Economy Receipt** summarizing steps, tokens, cache hit rate, context gauge, cost, and a proactive `/compact` nudge once context utilization reaches `>=75%`.

---

## 5. Coding-CLI commands & keyboard shortcuts (`/keys`)

Run `/keys` (or `/shortcuts`) inside the REPL to view the complete shortcut card:

```text
/keys
```

Key bindings you can try right away:

| Binding / Prefix | What it does |
|---|---|
| `Ctrl+S` | **Stash** the prompt you are typing, or **pop** the stashed prompt back |
| `Ctrl+O` | Cycle timeline detail (`compact` → `verbose` → `full` inline diffs; same as `/verbose`) |
| `Ctrl+G` or `Ctrl+X e` | Open `$EDITOR` to compose a long multiline prompt cleanly |
| `Ctrl+Y` | Open your active plan or last report in `$EDITOR` (or pager) |
| `Ctrl+X b` / `Ctrl+B` | Move the active agent turn to the background |
| `Ctrl+X t` / `Alt+T` | Open `/tasks` Mission Control dashboard |
| `Ctrl+X g` | Cycle TopBar density (`auto` / `full` / `compact` / `off`) |
| `Ctrl+X o` | Open the most recent URL in your default browser (`/open-link`) |
| `Ctrl+X v` | Check voice prerequisites / toggle dictation (`/voice`) |
| `Ctrl+Q` | Queue a follow-up prompt (or active proactive next-steering suggestion) |
| `Enter` *(empty prompt or running)* | Continue immediately with the proactive next-steering suggestion |
| `Tab` *(empty prompt)* | Stage the proactive next-steering suggestion into the edit buffer |
| `Esc` / `Alt+D` *(prompt)* · `Ctrl+D` *(running)* | Dismiss the proactive next-steering suggestion (`/suggest off` to disable) |
| `Ctrl+R` | Reverse-search prompt history |
| `Ctrl+L` | Clear viewport and repaint the pinned TopBar |
| `Shift+Tab` | Cycle permission posture (`default` / `accept_edits` / `plan` / `autopilot`) |
| `Esc Esc` | Open `/rewind` checkpoint picker (on empty prompt) |
| `Shift+Enter` / `Ctrl+J` / trailing `\` | Insert a newline without submitting |
| `Meta` / `Ctrl` + `←` / `→` | Jump backward / forward by word |
| `@<file>` + `TAB` | Tab-complete and attach repository files |
| `/` | Interactive fuzzy command finder |
| `>` | Command Palette (commands, modes, tools) |

Productivity slash commands available in the REPL:

- `/suggest [status|on|off|refresh|accept|queue|dismiss]` — manage proactive mid-run & post-turn next-steering suggestions (powered by your configured cloud or air-gap local model with zero-token deterministic fallback)
- `/worktree new feat-ui`, `/worktree list` — isolate parallel edits in git worktrees
- `/every 5m run tests`, `/after 5m check build` — recurring & one-shot prompt schedules
- `/search <query>` — search the live conversation timeline
- `/export markdown` (or `json`) — export the session transcript cleanly
- `/refine <prompt>` — sharpen a rough prompt before running
- `/vim on` / `/vim off` — Vim editing mode at the REPL prompt
- `/autopilot on|off|status` — toggle autopilot posture (domain safety gates always stay enforced)
- `/rubber-duck [focus]` — read-only adversarial critique of current uncommitted work
- `/keep-alive 2h` (or `on`, `off`, `busy`, `30m`, `1d`) — prevent OS sleep during long loops
- `/code` / `/code-insiders` — open the active repo or worktree in VS Code

---

## 6. Interactive `/learn` coverage across all 38 domain harnesses

Run `/learn` to browse the full interactive tutorial catalog. When a lesson opens in the alt-screen pager, TOKN automatically suspends the pinned TopBar so the dock never paints over the text, and restores it cleanly when you press `q`:

```text
/learn
/learn terminal-ui
/learn pqc
/learn media-decisions
/learn synbio
/learn physai
/learn nucsci
/learn precmed
/learn quantumsci
/learn structbio
/learn atmchem
/learn finrisk
/learn geospatial
/learn legalai
/learn powergrid
```

All **38 domain harnesses** have a dedicated `/learn <domain>` lesson (plus fuzzy suggestions on typos):
`appsec`, `atmchem`, `batterypass`, `climsci`, `clintrial`, `compbio`, `cybersec`, `drugdisc`, `edagent`, `energy`, `esg`, `finrisk`, `genomics`, `geospatial`, `greenenergy`, `grideng` (`/learn powergrid`), `gridfm`, `healthrcm`, `insurance`, `legalai`, `matsci`, `mfgquality`, `mobility`, `neurosci`, `nucsci`, `oilgas`, `oncology`, `pharmacovig`, `physai`, `precmed`, `quantumsci`, `robotics`, `semicon`, `spacemarine`, `structbio`, `synbio`, `tradecomp`, `transcriptomics`.

---

## 7. Standalone interactive HTML playgrounds (`/playground`)

Generate self-contained, zero-dependency interactive HTML playgrounds directly from the REPL:

```text
/playground
/playground workflow-design
/playground workflow-design --out custom-playground.html
/playground workflow-design --open
/playground workflow-design > my-playground.html
```

- **Default output:** `/playground workflow-design` writes `.tokn/playgrounds/workflow-design-playground.html` inside the current repository (gitignored runtime directory).
- **Custom file:** `--out <file.html>` writes to an explicit path.
- **Instant browser preview:** `--open` saves the file and opens it in your default browser.
- **Shell-style redirection:** `/playground workflow-design > my-playground.html` writes pure standalone HTML directly to `my-playground.html`.
- **Available playground domains (with tab-completion):** `workflow-design`, `decision-matrix`, `system-prompt-tuner`, `api-schema-explorer`, `email-composer`, `data-model-planner`, `risk-assessor`, `budget-allocator`, `roadmap-builder`, `persona-configurator`.

---

## Cleanup

Leave and remove the temporary scratch workspace when you are done:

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
