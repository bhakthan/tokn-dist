# TOKN Studio: check your own work without being an engineer

> **Catch a real mistake in a map file with one command, see it explained in plain words, and leave with a report someone else can verify.**

Mira is a land-use scientist. A colleague sends her a parcel map and a number:
*100 hectares*. She has never used an AI agent and rarely opens a terminal. She
wants to know whether the number is safe to put in a report.

It isn't. By the end of this page you will have found out why, the same way she does.

All data here is synthetic. **Only Step 4 can use an AI model, and it has an
offline practice option.**

## What you'll do

| Step | You will |
|---|---|
| 1 | Open Studio and meet its four controls |
| 2 | See a safety check catch a real mistake |
| 3 | Turn a sentence into a checklist |
| 4 | Work in a guided session, and undo a change |
| 5 | Do it all in a browser |
| 6 | Export a report and verify it |

## Before you start

| You need | Why |
|---|---|
| TOKN v0.3.183+ | Studio arrived in v0.3.180. This page uses controls and fixes added since. |
| Git | Undo uses it to restore files |
| An API key | **No.** Optional, for live work in Step 4 |
| A trial or licence | **No.** Optional, for a live `geospatial` session in Step 4 |

**Opening a terminal.** On Windows, press Start and type `PowerShell`. On a Mac,
press `Cmd+Space` and type `Terminal`. Type a command, then press `Enter`.

Check your version. You should see a list that includes `starters`, `try`,
`goal` and `web`:

```text
tokn studio --help
```

If you get an error, install the [latest release](https://github.com/bhakthan/tokn-dist/releases/latest).

Make a practice folder, so nothing touches your real files:

**Windows PowerShell**

```powershell
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
New-Item -ItemType Directory -Path "$HOME/tokn-lab/studio" | Out-Null
Set-Location "$HOME/tokn-lab/studio"
```

**macOS / Linux**

```bash
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
mkdir -p "$HOME/tokn-lab" && mkdir "$HOME/tokn-lab/studio"
cd "$HOME/tokn-lab/studio"
```

---

## Step 1: Open Studio

```text
tokn studio
tokn studio starters
```

The first command shows a welcome screen. The second lists six practice packs.

**Four controls** cover everything you do:

| Control | Ask yourself | Typed version |
|---|---|---|
| **Ask / Build** | What do I want? | `/studio goal` |
| **Check** | What is proven, and what isn't? | `/inspect` |
| **Fix / Challenge** | Could this be wrong? | `/challenge` |
| **Export Report** | Can someone else check this? | `/seal` |

**One dial** says how careful to be:

| Setting | Use it when | Technical name |
|---|---|---|
| **Sandbox** | You are trying an idea | `explore` |
| **Build** | You are doing real work | `instrument` |
| **Audit-Ready** | Someone will inspect the result | `certified` |

The dial changes how much evidence TOKN asks for. It never switches off a
safety rule and never gives TOKN more permission to act.

---

## Step 2: Catch a mistake in 60 seconds

```text
tokn studio try geo-parcel-audit --dir my-parcel
```

```text
Parcel Area Audit — synthetic starter (no domain activated)
  Domain:      geospatial
    Reason: geospatial dataset
Initial check (geospatial, zero LLM): FAIL — geospatial CRS check failed with 1 blocking detent(s)
```

`FAIL` is what you want here. It means the check worked. Ask for the details:

```text
tokn instrument check --repo-root my-parcel --domain geospatial --file parcels.geojson
```

**In plain words.** The map uses Web Mercator, the projection most web maps use.
It stretches the world more the further you go from the equator, and area suffers
more than length:

| Latitude | Lengths look | Areas look |
|---|---|---|
| 40° (this parcel) | about 31% too long | **about 70% too big** |
| 45° | 41.4% too long | 100% too big (doubled) |

So a 58.6-hectare field measures as 100 hectares here. The number Mira was given is
about 70% too big.

Now try a battery record:

```text
tokn studio try battery-passport-check --dir my-passport
```

This one says the battery is type `LFP`, but its cathode is made of `NMC811`.
Both cannot be true.

**What just happened.** TOKN looked at your files, recognised the subject and ran
fixed rules. No AI model was involved, so the same file gives the same finding
every time.

> **Think about it: "no domain activated". Why didn't TOKN just switch on map mode?**
> Because guessing right is not the same as being asked. Domain rules can block
> work. If they switched on by themselves you could be stopped by a rule you
> never chose, or trust a check you never requested. TOKN suggests. You decide.

> **Think about it: what does this check *not* do?**
> It reads the projection named in the file. It does not calculate the area or
> confirm that the coordinates match. If someone edits the label from
> `EPSG:3857` to `EPSG:3035` and leaves the coordinates alone, the check passes
> and the map is now wrong in a new way. A pass means "this known mistake was
> not found". It does not mean "this is correct".

---

## Step 3: Turn a sentence into a checklist

```text
tokn studio goal --objective "Audit the parcel area" --files parcels.geojson --done "The area uses an equal-area projection; the map check passes" --audience regulator --domain geospatial --repo-root my-parcel
```

```text
Goal Card
Objective: Audit the parcel area
Domain: geospatial
Posture: Audit-Ready
Verify: tokn instrument check --repo-root my-parcel --domain geospatial --file parcels.geojson
Checklist:
  · Done when: The area uses an equal-area projection
  · Done when: the map check passes
```

*(Shortened.)* Notice three things:

- **It read your audience.** `regulator` set the dial to Audit-Ready. `auditor`
  and `irb` do the same.
- **It split your finish line.** Separate conditions with a semicolon and each
  gets its own line.
- **It found a test.** Here, the map check. In a software folder it may suggest
  `pytest`, `npm test` or `go test ./...` instead.

The card is a plan. Nothing has been checked yet, and naming a domain here does
not switch it on.

**Try changing it.** Run the command again with `--audience colleague`, and then
with the objective `"Try a map idea"`. Which one moves the dial to Sandbox?

---

## Step 4: Work in a guided session

A guided session is a conversation. TOKN saves a restore point before each of
your turns and explains any held boundary in plain words.

### 4a. Practise offline, including undo

This uses a stand-in model with one fixed reply, so you can press every button
safely. First, make a small file to break:

**Windows PowerShell**

```powershell
New-Item -ItemType Directory -Path practice | Out-Null
Set-Location practice
git init -b main
"My original notes" | Set-Content notes.txt
git add notes.txt
git -c user.name="Practice" -c user.email="practice@example.com" commit -m "Start"
$env:NOSPACE_MOCK_MODEL_RESPONSE = "This is a canned practice reply."
tokn agent-repl --experience guided --model-provider mock --air-gap
```

**macOS / Linux**

```bash
mkdir practice && cd practice
git init -b main
echo "My original notes" > notes.txt
git add notes.txt
git -c user.name="Practice" -c user.email="practice@example.com" commit -m "Start"
export NOSPACE_MOCK_MODEL_RESPONSE="This is a canned practice reply."
tokn agent-repl --experience guided --model-provider mock --air-gap
```

At the `tokn>` prompt, type these one at a time:

```text
Say hello
!echo oops > notes.txt
/studio undo
/exit
```

The `!` line runs an ordinary command that ruins your file. After `/studio undo`
you should see `Restored 1 file(s)`. Open `notes.txt` and your original line is
back.

**What undo covers.** It returns your files to the start of the latest turn *in
this session*. It never reaches into another session. It also reverts edits
*you* made since then, and says so. If that was a mistake, `/rewind undo` brings
them back. It cannot recall an email or anything else that left your computer.

Go back up a level when you're done:

```text
cd ..
```

### 4b. Work with a real model

Pick one. The first keeps everything on your computer.

**Windows PowerShell**

```powershell
$env:OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"
tokn agent-repl --repo-root my-parcel --experience guided --model-provider ollama -m qwen2.5-coder:7b --air-gap
```

```powershell
$env:OPENAI_API_KEY = "replace-me"
tokn agent-repl --repo-root my-parcel --experience guided --model-provider openai -m gpt-4.1
```

**macOS / Linux**

```bash
export OLLAMA_BASE_URL=http://127.0.0.1:11434/v1
tokn agent-repl --repo-root my-parcel --experience guided --model-provider ollama -m qwen2.5-coder:7b --air-gap
```

```bash
export OPENAI_API_KEY=replace-me
tokn agent-repl --repo-root my-parcel --experience guided --model-provider openai -m gpt-4.1
```

OpenAI calls leave your computer and may be billed.

TOKN notices the map and asks whether to latch `geospatial`. Saying yes, or
typing `/latch apply`, turns on the map tools and rules. That needs a trial
(`tokn license trial`) or a licence. Without one, say no and carry on in general mode.

TOKN also says there are no file snapshots here, because `my-parcel` isn't a Git
repository. That's fine for this step, since you won't change any files. Before you let a
model edit your own work, put the folder under Git so that undo can restore it.

Then ask:

```text
Explain in plain words why this parcel cannot be measured in its current projection. Do not change any files.
```

| You see | What to do |
|---|---|
| Grey text after your cursor | `Tab` accepts it. Keep typing to ignore it. |
| `Next steer ...` under the prompt | `Enter` accepts, `Tab` edits first, `Esc` dismisses |
| A card starting with a solid bar `▮` | A rule stopped something. Read *why* before *what next*. |
| `[Enter]` on that card | Runs one approved local action |

Suggestions can be wrong. `Tab`, read, then `Enter` is a good habit.

> **Think about it: what does "safe fix" mean?**
> Less than you might hope. For this map, the approved action *looks up* a
> better projection. It does not convert your file. "Safe" means the action is
> local and pre-approved. It does not mean the problem is solved, so check again
> afterwards.

Useful at any time: `/inspect` shows the evidence, `/challenge` looks for weak
points, `/guided off` returns to the standard view.

---

## Step 5: Use the browser instead

From your practice folder (`tokn-lab/studio`), run:

```text
tokn studio web
```

Leave that window open and visit <http://127.0.0.1:8787>.

1. Set **Posture Dial** to **Audit-Ready**.
2. Under **Starter**, choose **Parcel Area Audit** and click **Create sandbox**.
   The file box fills in for you.
3. Under **Workspace latch**, choose **geospatial** and click **Apply domain**.
   You should see `Domain selected · offline checks active`.
4. Click **Check**. A card explains what stopped, why it matters and a safe next step.
5. Click **Export Dossier**. Your browser downloads a file named like
   `dos-1a2b3c4d5e6f.html`.

With a trial or licence for this domain, the card also has an **Inspect / Diagnose**
button. It looks up a suitable projection and does not change your file. Without
one, the button is not shown and everything else still works. **Undo** does not
appear, because this page makes no edits.

**What just happened.** The address `127.0.0.1` means *this computer*. The page
loads nothing from the internet, and other machines cannot reach it. With no model
attached, the main button reads **Plan Goal** and makes a checklist instead of an
answer.

### Watch several workers at once

If this folder has a [Project](../projects-orchestration/README.md), expand
**Projects · Multi-Thread Work**. A Project splits one job between several workers,
called threads.

- **Run** starts the planned threads. It needs a model. Without one it stays grey
  and tells you why. To use a cloud model, start Studio with
  `tokn studio web --air-gap=false`.
- **Cancel** appears while work is running.
- **Status updates arrive live**, so you don't need to refresh. A project with a long
  history can take a few seconds to fill in when you open it.
- **Resolve** settles a disagreement. Each choice shows the start of the claim and,
  if a thread made it, that thread's name, so you can see what you are choosing. Pick
  one, or keep both, *and* write your reason. There is no "newest wins" shortcut,
  because the newest answer is not always the right one.

**Try a ready-made pattern.** A *workflow* is a tested set of steps, such as "draft,
look for faults, correct". You can plan one with no model:

1. In the box marked *id*, type `my-first-project` and click **New**.
2. In the main box at the top, type a question, such as
   `Is 100 hectares a safe figure for this parcel?`
3. In the workflow list, choose **adversarial-verification** and click
   **Plan Workflow**.

You should see `Workflow plan ready.` and three planned threads: one to draft, one to
look for faults, and one to reconcile them. Nothing has been answered yet.

**Run Workflow** does the work in one go and needs a model. Recent runs appear in a
list below it with their status and the start of the answer. Two of the eight patterns,
`iterative-refine` and `find-and-refute`, choose their steps as they go, so they can be
run but not planned.

### Why is it so plain?

A small page with no outside parts is easy to inspect and works on a disconnected
machine. It is a launchpad, not a full workspace.

The page is built on a local interface that other tools can use:

- `/api/studio/handshake` is the first call. It tells a client what this copy of
  Studio can do, such as whether it can run Projects and workflows, and gives it the token that
  every change must carry. Requests from other websites are refused.
- `/api/studio/*` covers checks, goals, Projects and reports.
- `instrument/v1` is the shared report format.

**Synapse**, the full desktop workspace, is designed to use that
same interface. Check your Synapse release notes for Studio support before you
rely on it.

> **Sharing with a colleague?** Don't open this page to your network. It uses
> unencrypted HTTP, and TOKN refuses any other address unless you set
> `TOKN_STUDIO_TOKEN`. Send the exported report instead.

---

## Step 6: Hand over a report that can be checked

In a second terminal, go to the folder where your browser saves files. Use the
name of your own file:

```text
tokn instrument verify dos-1a2b3c4d5e6f.html
```

```text
Verdict:        VALID
Integrity:      sha256-tamper-evident
Domain:         geospatial
Grounded ratio: 0.0%
```

Open the file in any browser. It works offline. Look for:

- **Margin notes** beside each step: evidence, limits, cost and time.
- **The held boundary**, in amber: what stopped and what would clear it.
- **The Honesty Ledger** at the end: what was *not* proven.

> **Think about it: how can a report be VALID with a grounded ratio of 0%?**
> They answer different questions. `VALID` means nobody has changed this file
> since it was made. `0%` means the one check it records did not pass. This is a
> trustworthy record of a problem, which is just what Mira needs.

**Sign it before it matters.** What you have now is a checksum. It reveals
accidental changes, but anyone who edits the file could recompute it. For a
regulator, review board or auditor, sign it:

```text
tokn instrument keygen --alg hybrid-ed25519-mldsa65 --out my-key
tokn instrument seal --input dos-1a2b3c4d5e6f.html --sign-key my-key.key --format both --out signed-report
tokn instrument verify signed-report.html --pubkey my-key.pub
```

Share `signed-report.html` and `my-key.pub` by two different routes. Never share
`my-key.key`. Read the report before you send it, because it can include file
names and excerpts from your work.

---

## Your turn (guided)

Pick a starter you haven't tried:

```text
tokn studio try finrisk-10k-check --dir my-finance
```

1. Run the command shown after `Next:`. Which sentence was held?
2. Open the text file and rewrite that sentence honestly.
3. Check again. Did you fix the problem, or only avoid the trigger words?

## Challenge: your own folder

Use a **copy** of a folder you know well.

1. Run `tokn studio goal` with a finish line a colleague could test.
2. If a check exists for your subject, run it. If not, write down how a person
   would verify the result.
3. Export a report and give it to a colleague who has not seen the work.
4. Ask them two questions: *What is proven here? What isn't?*

If they can answer both without your help, you're done.

Checks without a model exist for `batterypass`, `finrisk`, `geospatial`,
`legalai`, `powergrid`, `precmed` and `structbio`.

---

## Troubleshooting

| You see | Try this |
|---|---|
| `unknown command "studio"` | Install the latest release |
| `is not empty (refusing overwrite)` | Choose a new name after `--dir` |
| `requires a TOKN trial or paid license` | Stay in general mode, or run `tokn license trial` |
| The browser page will not open | Check that the `tokn studio web` window is still running |
| Port 8787 is in use | Run `tokn studio web --addr 127.0.0.1:8790` and open that address |
| `No turn checkpoints from this session are available` | Send one message first. Undo starts with your first turn. |

## Clean up

Press `Ctrl+C` in the Studio window, then delete the practice folder:

**Windows PowerShell**

```powershell
Set-Location $HOME
Remove-Item -Recurse -Force "$HOME/tokn-lab/studio"
```

**macOS / Linux**

```bash
cd "$HOME"
rm -rf "$HOME/tokn-lab/studio"
```

## Next

- [projects-orchestration](../projects-orchestration/README.md): several people or agents on one piece of work
- [instrument-pqc-replay-mcp](../instrument-pqc-replay-mcp/README.md): signing, tamper tests and use from other tools
- [proactive-autosuggest](../proactive-autosuggest/README.md): every suggestion shortcut
