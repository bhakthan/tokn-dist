# Projects: one audit, three threads, one sealed report

> **Split a review across parallel threads, settle disagreements on the record, and refuse to sign off work that never happened.**

Alder Valley Energy is a fictional storage developer. Next week it must hand over
a joint report on a battery passport and the parcel the battery will sit on.
A compliance analyst owns the passport. A map specialist owns the parcel. An
editor joins their findings. They need to work at the same time without
overwriting each other, and they need a record of who decided what.

All data here is synthetic. **Steps 0 to 7 need no API key and no model.**

## What you'll build

```text
             +------------------+
wave 0       |  passport-audit  |  writes reports/passport/findings.md
             |  parcel-audit    |  writes reports/parcel/findings.md
             +------------------+
                      |
             +------------------+
wave 1       |  joint-report    |  writes reports/joint/summary.md
             +------------------+
                      |
             review -> stitch -> signed dossier
```

## Two paths, and why they stay apart

| | Zero-key path (Steps 0-7) | Live path (Steps 8-11) |
|---|---|---|
| Needs | TOKN v0.3.183+, Git 2.38+ | The same, plus a local or cloud model |
| Plan, limits, write protection | Real | Real |
| Shared memory and adjudication | Real | Real |
| Git merge preview and apply | Real | Real |
| Thread and workflow steps | **Simulated.** Nothing is read or written. | Real |
| Can it be approved and sealed? | **No. TOKN refuses.** | Yes, after review |

Domain threads (`batterypass`, `geospatial`) also need `tokn license trial` or a
licence on the live path. General threads run on the Community tier.

Check that your build is recent enough:

```text
tokn project --help
```

The list should include `workflow`, `adjudicate`, `git-stitch` and `metrology`. If not, install the [latest release](https://github.com/bhakthan/tokn-dist/releases/latest).

> **Six words you will meet**
> - **Project**: a named piece of work with a purpose, limits and shared memory.
> - **Thread**: one worker's own session inside that project.
> - **Seam**: the files a thread alone may write.
> - **Taint**: a handling label such as `PHI` or `EXPORT_CONTROL`. It spreads and is never quietly dropped.
> - **Workflow**: a ready-made pattern of steps, such as "draft, attack, correct".
> - **Dossier**: a self-contained HTML or JSON report that anyone can verify offline.

---

# Zero-key path

## Step 0: Set up a scratch repository

Run this from `examples/projects-orchestration`:

**Windows PowerShell**

```powershell
$env:TOKN_NO_REGISTER = "1"
$env:TOKN_NO_UPDATE_CHECK = "1"
$LAB = Join-Path $HOME "tokn-lab/alder-audit"
New-Item -ItemType Directory -Path $LAB | Out-Null
Copy-Item plan-spec.json, .gitignore $LAB
Set-Location $LAB
```

**macOS / Linux**

```bash
export TOKN_NO_REGISTER=1 TOKN_NO_UPDATE_CHECK=1
LAB="$HOME/tokn-lab/alder-audit"
mkdir -p "$HOME/tokn-lab" && mkdir "$LAB"
cp plan-spec.json .gitignore "$LAB/"
cd "$LAB"
```

Create two synthetic inputs and commit them. These commands work in either shell:

```text
git init -b main
tokn studio try battery-passport-check --dir inputs/passport
tokn studio try geo-parcel-audit --dir inputs/parcel
git add .
git -c user.name=Practice -c user.email=practice@example.com commit -m "Synthetic inputs"
```

Both starters report `Initial check ... FAIL`. That is correct. The passport
declares `LFP` chemistry with an `NMC811` cathode, and the parcel uses a map
projection that distorts area. Those two defects are what the team must report.

---

## Step 1: Create a project with limits

**Windows PowerShell**

```powershell
tokn project create alder-audit `
  --name "Alder Valley storage audit" `
  --charter "Audit the synthetic passport and parcel. Never invent a measurement." `
  --posture instrument `
  --max-concurrent 2 `
  --budget-tokens 200000 `
  --memory-channel "decisions:project:internal:inherit" `
  --memory-channel "facts:project:internal:inherit" `
  --memory-channel "artifacts:project:internal:inherit" `
  --memory-channel "review_notes:project:verified:inherit" `
  --memory-channel "glossary:read_only:verified:block_tainted_writes"
```

**macOS / Linux**

```bash
tokn project create alder-audit \
  --name "Alder Valley storage audit" \
  --charter "Audit the synthetic passport and parcel. Never invent a measurement." \
  --posture instrument \
  --max-concurrent 2 \
  --budget-tokens 200000 \
  --memory-channel "decisions:project:internal:inherit" \
  --memory-channel "facts:project:internal:inherit" \
  --memory-channel "artifacts:project:internal:inherit" \
  --memory-channel "review_notes:project:verified:inherit" \
  --memory-channel "glossary:read_only:verified:block_tainted_writes"
```

A channel is written as `name:scope:trust:taintpolicy`:

| Part | Choices | Meaning |
|---|---|---|
| scope | `project`, `thread`, `read_only` | Shared by all, private to each thread, or writable only by the operator |
| trust | `verified`, `internal`, `external`, `untrusted` | The lowest trust level a reader will be shown |
| taintpolicy | `inherit`, `block_tainted_writes`, `strict_local_only` | Pass labels on, refuse labelled entries, or keep readers local |

Your list replaces the defaults. Leave the flag out and you get the same five
names with TOKN's own limits.

Limits can change later. Add a spending cap, then try to loosen the posture:

```text
tokn project update alder-audit --budget-usd 5
tokn project update alder-audit --posture explore
```

The first works. The second fails with `cannot weaken project posture or
sovereignty floor`. You can tighten the rules mid-project. You cannot relax them
once people are relying on them.

> **Think about it: why didn't TOKN turn on the battery and map safety hooks?**
> It could tell from the files which domains apply. But a hook can block work, and
> one firing in the wrong context is a fault in itself. TOKN recommends and you
> decide. A domain becomes active only inside a thread that names it.

---

## Step 2: Divide the work without collisions

First, watch an overlap being refused:

```text
tokn project create seam-lab
tokn project thread add seam-lab --id everything --title "Edit all reports" --objective "Tidy every report." --owned reports
tokn project plan seam-lab --deterministic --spec plan-spec.json
```

```text
Error: projects: concurrent thread owned_paths overlap: passport-audit (reports/passport/findings.md) and everything (reports)
```

This is the `ErrSeamCollision` guard. Both threads could run at once and `reports`
contains the other file, so none of the new threads is saved.

Now plan the clean version:

```text
tokn project plan alder-audit --deterministic --spec plan-spec.json
```

Condensed, the part to read is:

```json
"Waves": [["passport-audit", "parcel-audit"], ["joint-report"]]
```

The audits share a wave. The joint report waits for both.

Open `plan-spec.json` and notice that each thread owns **one exact file**, the
tightest seam you can give it. When a thread needs more room, own a folder such as
`services/billing`, which covers everything beneath it, or a pattern such as
`reports/*.md`. TOKN refuses recursive `**` patterns here, so name the folder instead.

---

## Step 3: Share facts, and settle disagreements

### 3a. Secrets are scrubbed before storage

```text
tokn project memory add alder-audit --channel facts --kind fact --content "Portal password=not-a-real-secret"
tokn project memory add alder-audit --channel glossary --trust verified --kind glossary --content "SoH means state of health."
```

The first entry is stored as `Portal [redacted]` with `"redacted": true`. Pattern matching
will miss some secrets, so treat it as a safety net and keep credentials out of
memory.

### 3b. Taints follow the data

Labels cannot be removed later, so use a throwaway project:

```text
tokn project create taint-lab
tokn project memory add taint-lab --channel facts --taints export_control --content "Synthetic supplier drawing, restricted."
tokn project memory snapshot taint-lab --channels facts --role reviewer
tokn project memory add taint-lab --channel glossary --trust verified --taints export_control --content "Restricted term."
```

- The snapshot reports `propagated_taints` with `EXPORT_CONTROL`. A thread that
  reads the channel inherits the label, and TOKN then blocks its calls to cloud
  models before they leave your machine.
- The last command fails with `memory channel taint policy refused write`. The
  glossary is meant to be safe for everyone, so labelled text cannot enter it.

### 3c. Two threads disagree

Give a fact a `--key` and TOKN tracks versions of it. `--source-thread` records
whose claim it is. Here the two auditors publish different areas for one parcel:

```text
tokn project memory add alder-audit --channel facts --key parcel-area-ha --source-thread passport-audit --content "Parcel area is 100 ha, measured in EPSG:3857."
tokn project memory add alder-audit --channel facts --key parcel-area-ha --source-thread parcel-audit --content "Parcel area is about 58.6 ha, measured on the WGS 84 ellipsoid."
tokn project adjudicate list alder-audit
tokn project memory query alder-audit --channels facts --query "parcel area"
```

The second fact is stored as `contested`, and an item opens in the adjudication
list. The query returns the disagreement under `contradictions` and returns
**neither** number. While it is open, stitching is blocked too.

### 3d. A person decides

Look up the item and the entry you want to win. `memory list` shows which entry ID
belongs to which claim.

**Windows PowerShell**

```powershell
$item = (tokn project adjudicate list alder-audit --json | ConvertFrom-Json)[0]
$facts = (tokn project memory list alder-audit --channel facts --json | ConvertFrom-Json).entries_by_channel.facts
$winner = ($facts | Where-Object { $_.content -like "*58.6 ha*" }).id
tokn project adjudicate resolve alder-audit $item.id --choice ratify --winner $winner --by map-specialist --rationale "Web Mercator inflates area at this latitude. The ellipsoid figure is the defensible one."
```

**macOS / Linux**

```bash
ITEM=$(tokn project adjudicate list alder-audit --json | sed -n 's/^ *"id": "\([^"]*\)".*/\1/p' | head -n 1)
WINNER=$(tokn project memory list alder-audit --channel facts --json | grep -A 8 '58.6 ha' | sed -n 's/^ *"id": "\([^"]*\)".*/\1/p' | head -n 1)
tokn project adjudicate resolve alder-audit "$ITEM" --choice ratify --winner "$WINNER" --by map-specialist --rationale "Web Mercator inflates area at this latitude. The ellipsoid figure is the defensible one."
```

`--rationale` is required. Now ask again, with two different token budgets:

```text
tokn project memory query alder-audit --channels facts --query "parcel area" --max-tokens 120
tokn project memory query alder-audit --channels facts --query "parcel area" --max-tokens 20
```

The first returns one fact, now `ratified` and `verified`. The second returns none,
with `"truncated": true`. TOKN leaves out a whole fact instead of cutting it in half.

Finally, tidy the channel. Compaction drops superseded entries from what readers
see and records a hash of what was there before:

```text
tokn project memory compact alder-audit --channel facts
tokn project adjudicate list alder-audit --all
```

> **Think about it: what if two parallel threads publish conflicting facts?**
> "Last write wins" is convenient, and it hides the disagreement. TOKN marks both
> entries as contested and asks a person. A thread correcting its own claim is
> different: the newer entry replaces the older one, as long as nobody has ratified
> it yet. Note also what TOKN did
> **not** do. It never worked out which area was right. A person did.

---

## Step 4: Rehearse the run, and be refused

```text
tokn project run alder-audit --simulate
```

Every thread finishes with `"status": "reviewing"`, `"simulated": true` and this
summary:

```text
Offline deterministic check; no model call or file modification.
```

It looks finished. Try to approve it, first with the rule-based reviewer and then
by insisting:

```text
tokn project review alder-audit passport-audit --deterministic
tokn project review alder-audit parcel-audit --verdict approved --note "Looks fine to me."
tokn project stitch alder-audit --allow-partial --seal
```

Both reviews come back `"verdict": "rejected"` and exit with code `1`:

```json
{ "severity": "block", "code": "simulated", "message": "Simulated execution cannot be approved" }
```

The stitch fails with `cannot stitch unapproved threads`. There is no dossier.

> **Think about it: a named person typed "approved". Why was that overruled?**
> Because approval is a claim that someone checked the work, and there was no work.
> A human verdict can reject a thread that passed every rule. It cannot erase a
> blocking finding. Otherwise a rehearsal could become a signed report with one
> hurried command.

> **In scripts**, a rejected review stops the job, because it exits `1`. The full
> record still goes to standard output as JSON, so you can save the reason too.

A rejected thread can go back in the queue:

```text
tokn project thread requeue alder-audit passport-audit
```

Its status returns to `planned` and its revision count goes up by one. The default
limit is two revisions.

> **`--simulate` means it.** Even with a model configured in your terminal, in `.env`
> or on the thread, nothing is sent to it. TOKN's canned-reply `mock` provider counts
> as simulated too, so its output can't be approved either.

---

## Step 5: Preview and apply a Git merge

Seams protect files while threads run. `git-stitch` checks that separate *branches*
fit together. It works on any branches, so make three small ones by hand:

**Windows PowerShell**

```powershell
function Draft($Branch, $File, $Text) {
  git switch -c $Branch main
  New-Item -ItemType Directory -Force -Path (Split-Path $File) | Out-Null
  $Text | Set-Content $File
  git add $File
  git -c user.name=Practice -c user.email=practice@example.com commit -m "Draft on $Branch"
  git switch main
}
Draft "passport-draft" "reports/passport/draft.md" "Chemistry mismatch is open."
Draft "parcel-draft" "reports/parcel/draft.md" "Area is not established."
Draft "rival-draft" "reports/passport/draft.md" "Chemistry is fine."
```

**macOS / Linux**

```bash
draft() {
  git switch -c "$1" main
  mkdir -p "$(dirname "$2")"
  echo "$3" > "$2"
  git add "$2"
  git -c user.name=Practice -c user.email=practice@example.com commit -m "Draft on $1"
  git switch main
}
draft passport-draft reports/passport/draft.md "Chemistry mismatch is open."
draft parcel-draft reports/parcel/draft.md "Area is not established."
draft rival-draft reports/passport/draft.md "Chemistry is fine."
```

Preview a merge that fits and one that doesn't:

```text
tokn project git-stitch alder-audit --base main --branches passport-draft,parcel-draft
tokn project git-stitch alder-audit --base main --branches passport-draft,rival-draft
```

The first reports `"clean": true` and the files each branch changes. The second
reports `"clean": false`, names `reports/passport/draft.md` and exits `1`, so a script
stops there. Neither touches your checkout.

Apply the clean pair, with a check that must pass:

```text
tokn project git-stitch alder-audit --base main --branches passport-draft,parcel-draft --apply --verify-cmd "git diff --check main HEAD"
git branch
```

TOKN merges into a **new** branch named `project/alder-audit/git-...`, runs your
command there, and reports `"verified": true`. `main` has not moved. Merging that
branch is still your decision. If the check fails, the new branch is removed.

`--verify-cmd` is required, and it runs without a shell. Pipes, quotes and `&&` won't
work, so put anything complex in a script. A conflict during `--apply` opens an
adjudication item.

---

## Step 6: Borrow a proven pattern

So far you designed every thread yourself. A **workflow** gives you a tested shape
instead. List the eight that ship with TOKN:

```text
tokn project workflow templates --json
```

| Template | Shape |
|---|---|
| `adversarial-verification` | Draft, look for faults, reconcile |
| `adversarial-review` | Draft, review harshly, revise |
| `multi-angle-draft` | Draft from several angles, then combine |
| `vote` | Independent attempts, then a judge |
| `deep-research` | Research by angle, then a cross-checked summary |
| `iterative-refine` | A controller improves a draft until it is good enough |
| `find-and-refute` | A controller fans out, verifies and synthesises |
| `self-organize` | Hands work to a local agent organization. It needs a shell, which Project steps don't have, so use [agent-organization](../agent-organization/README.md) for this one. |

### 6a. Turn a template into planned threads

```text
tokn project create alder-flow --charter "Check claims about the synthetic parcel."
tokn project workflow plan alder-flow --bundled adversarial-verification --input "The parcel covers 100 hectares, measured in EPSG:3857." --json
```

No model was called. You now have three saved threads in three waves:

```text
wf-produce  ->  wf-av-verify-...  ->  wf-av-reconcile-...
```

Look at the last thread's `depends_on` and `objective`. Where the draft will go, there
is a placeholder: `[upstream-outputs: wf-produce]`. When the thread runs, TOKN supplies
that output fenced as untrusted data. The next worker reads it as material to judge,
not as instructions to follow.

These are ordinary threads, so everything from Steps 4 and 9 applies to them.

### 6b. Run a controller, offline

Some templates decide their next step as they go, so there is no fixed plan to save.
Run them directly:

```text
tokn project workflow run alder-flow --bundled iterative-refine --input "Draft a one-paragraph caveat about Web Mercator area." --simulate --json
```

The result is `"status": "completed"` with `"simulated": true` and zero tokens.
Simulated results can't be published to shared memory.

### 6c. Inspect it and save it for reuse

**Windows PowerShell**

```powershell
$run = (tokn project workflow list alder-flow --json | ConvertFrom-Json)[0].run_id
tokn project workflow show alder-flow $run --json
tokn project workflow save alder-flow $run --name area-caveat --scope project --json
```

**macOS / Linux**

```bash
RUN=$(tokn project workflow list alder-flow --json | sed -n 's/^ *"run_id": "\([^"]*\)".*/\1/p' | head -n 1)
tokn project workflow show alder-flow "$RUN" --json
tokn project workflow save alder-flow "$RUN" --name area-caveat --scope project --json
```

Run your saved copy. It takes no `--input`, because the original text is stored in it:

```text
tokn project workflow run alder-flow --saved area-caveat --simulate --json
```

The file is `.nospace/workflows/area-caveat.json`. Read it before you share it, since
it contains your prompt. TOKN won't save a run that carries taints or was made with
`--air-gap`, because a copy would lose those protections.

> **Think about it: plan or run?**
> `plan` gives you threads that you can read, edit, review and stitch one by one. `run`
> gives you one answer and a record of how it got there. Choose `plan` when someone
> must approve the steps, and `run` when you only need to judge the result.

---

## Step 7: Read the meters

```text
tokn project metrology alder-audit
```

You get turns, tokens, cost, revisions, held boundaries, grounding and timings for
the whole project.

> **Think about it: three turns, zero tokens, zero approvals. Was that productive?**
> The turn count includes the rehearsal. A dashboard that showed only "3 turns
> completed" would look like progress. Read turns next to tokens, approvals and
> grounding before you report a number to anyone.

**That is the end of the zero-key path.** You have a checked plan, a settled
disagreement, a verified merge, a reusable workflow and a refusal. You do not have an audit, and TOKN
would not let you sign one. To practise signing with no key, use
[instrument-pqc-replay-mcp](../instrument-pqc-replay-mcp/README.md).

---

# Live path

## Step 8: Run the threads for real

### 8a. Choose a model

Set it once in this terminal. Every later command, and Studio, will use it.

**Windows PowerShell**

```powershell
$env:NOSPACE_MODEL_PROVIDER = "ollama"
$env:NOSPACE_MODEL_NAME = "qwen2.5-coder:7b"
$env:OLLAMA_BASE_URL = "http://127.0.0.1:11434/v1"
```

**macOS / Linux**

```bash
export NOSPACE_MODEL_PROVIDER=ollama
export NOSPACE_MODEL_NAME=qwen2.5-coder:7b
export OLLAMA_BASE_URL=http://127.0.0.1:11434/v1
```

| Instead of Ollama | Set |
|---|---|
| GGUF on `llama-server` | `NOSPACE_MODEL_PROVIDER=gguf`, `NOSPACE_MODEL_NAME=local-coder`, `GGUF_SERVER_URL=http://127.0.0.1:18088/v1` |
| OpenAI (billed) | `NOSPACE_MODEL_PROVIDER=openai`, `NOSPACE_MODEL_NAME=gpt-4.1`, `OPENAI_API_KEY=replace-me`, and leave out `--air-gap` below |

Keep `/v1` in local addresses. Pick a model that supports tool calling, or the
thread can answer but not write its report. A thread's own `"provider"` and
`"model"` in the spec take priority, so different threads can use different models.
With `--air-gap`, all of them must be local.

### 8b. Run in separate worktrees

Use a new project, so real work never mixes with the rehearsal. The two audit threads
name a domain, which brings in that domain's tools and safety hooks. That needs a trial
or a licence, so check yours first:

```text
tokn license status
```

If it doesn't show an active trial or licence, run `tokn license trial`. Then:

```text
tokn project create alder-live --posture instrument --workspace-mode worktree --max-concurrent 2 --budget-tokens 200000
tokn project plan alder-live --deterministic --spec plan-spec.json
tokn project run alder-live --air-gap
```

| | `seam` (default) | `worktree` |
|---|---|---|
| Where threads work | Your folder | A separate checkout per thread |
| Sees uncommitted files | Yes | No |
| Result | Edited files | One commit on `project-thread/<project>/<thread>` |

Check that each thread has `modified_paths` and **no** `"simulated": true`. Evidence
for each one is in `.nospace/projects/alder-live/threads/<thread>/`: `envelopes.json`
has one `TurnEnvelope` per turn, and `messages.jsonl` has the scrubbed conversation.

> **What a thread can and cannot do.** It reads the workspace and writes only the
> files it owns. It has no shell, Git or test-running tools. A `geospatial` thread
> gets geospatial tools and hooks, and its `batterypass` neighbour never sees them.

### 8c. Steer, continue and fork

```text
tokn project thread steer alder-live passport-audit --message "Quote both chemistry values." --priority urgent
tokn project thread continue alder-live passport-audit --prompt "Add the source file name to your findings." --air-gap
tokn project thread fork alder-live parcel-audit --new-id parcel-challenge --at-turn 1 --owned reports/parcel/challenge.md --title "Challenge the parcel finding"
```

- **Steer** leaves a note. The thread reads it at the start of its next turn.
- **Continue** gives the same thread another turn.
- **Fork** starts a new thread from an earlier turn. It needs its own file. It keeps
  the original objective, so use `continue` to redirect it.

This walkthrough doesn't need the fork, so remove it:

```text
tokn project thread remove alder-live parcel-challenge
```

### 8d. When something goes wrong

| Situation | Command |
|---|---|
| Thread `failed` (model down, step limit) | `tokn project thread retry alder-live parcel-audit` |
| Thread `rejected` in review | `tokn project thread requeue alder-live parcel-audit` |
| Terminal closed mid-run, thread stuck on `running` | `tokn project recover alder-live` (waits until the run is 5 minutes stale) |

Then `run` again. Only planned threads are picked up.

---

## Step 9: Review independently

Read the reports first. In worktree mode they are on branches:

```text
git show project-thread/alder-live/passport-audit:reports/passport/findings.md
```

Then review each thread. Use a rule-based check, a second model, or a person:

```text
tokn project review alder-live passport-audit --deterministic
tokn project review alder-live parcel-audit --reviewer-provider ollama --reviewer-model qwen3:8b --air-gap
tokn project review alder-live joint-report --verdict approved --note "Read against both findings files."
```

All three can pass, and each audit should carry a **warning** like this one:

```json
{ "severity": "warning", "code": "domain-check-advisory", "message": "geospatial CRS check failed ... EPSG:3857 distorts area ...", "path": "reports/parcel/findings.md" }
```

The domain check read the report and recognised the defect it describes. In a Markdown
findings report for these two domains, that is a warning and not a block, because an
honest audit has to quote what it found. A **data file** with the same defect, such as
`.geojson` or `.json`, is still rejected. So is Markdown from any other domain with a
check, such as `precmed` or `legalai`, where the prose itself is the product.

> **Think about it: is a warning just a failure you can ignore?**
> No. It is a question for the reviewer: does this report *describe* the defect, or
> *repeat* it? "EPSG:3857 distorts area, so no hectare figure is established" describes
> it. "The parcel is 100 hectares (EPSG:3857)" repeats it. Both get the same warning, so
> only someone who reads the report can tell them apart.

How review works:

- The rules run every time. They check for missing evidence, writes outside the seam,
  weakened posture and dropped taints. In domain threads they also run the domain
  check on changed files.
- A model reviewer gets read-only tools and must return structured findings with a
  final verdict. Anything malformed counts as a rejection.
- `--deterministic` does **not** read the report for sense. Use it with another
  reviewer, not instead of one.

**Let it fix and re-review.** A bounded loop feeds findings back to the thread until
it is approved, stops improving, or runs out of revisions. If it stalls, it opens an
adjudication item and exits `1`. Use this *instead of* the last command above:

```text
tokn project review alder-live joint-report --reviewer-provider ollama --reviewer-model qwen3:8b --max-revisions 2 --escalate-on-deadlock --air-gap
```

> **Think about it: what if someone edits a file after it was approved?**
> Approval records a hash of each changed file, and the commit in worktree mode. If
> either differs later, stitching stops with a conflict. You approved those exact
> bytes, not whatever has that file name today.

---

## Step 10: Stitch, sign and verify

Check that the thread branches fit together:

```text
tokn project git-stitch alder-live --base main --branches project-thread/alder-live/passport-audit,project-thread/alder-live/parcel-audit,project-thread/alder-live/joint-report
```

Make a signing key that combines Ed25519 with ML-DSA-65, the post-quantum signature
in FIPS 204. Then stitch and seal:

```text
tokn instrument keygen --alg hybrid-ed25519-mldsa65 --out keys/team
tokn project stitch alder-live --seal --pqc-key keys/team.key
tokn project seal alder-live --pqc-key keys/team.key --theme dark --out out/alder-live
tokn instrument verify out/alder-live.html --pubkey keys/team.pub
```

```text
Verdict:        VALID
Integrity:      hybrid-ed25519-mldsa65-signed
Signature:      true
Post-quantum:   true
```

Every thread must be approved. To leave one out, add `--allow-partial`. The report
then lists it under `omitted_threads`, so the gap is visible. You can't leave out a
thread that an approved one depends on. If something blocks the stitch, the error names it.

`stitch` joins the *evidence* and previews the merge. It does not change `main`. To
build the merged branch, use `git-stitch --apply` as in Step 5.

Stitching only tightens: the result takes the strictest posture, every taint and
every residency limit from its threads. `VALID` means the record is unchanged and
signed. It does not mean the findings are right, so look at the grounded ratio too.

The warnings from Step 9 travel with the report. Open `out/alder-live.html` and find
**Detents / enforced boundaries** beside each audit's turn. Each one is a
`domain-check-advisory` note that names the file and what the check saw. They count towards
the detent total in the **Honesty Ledger**, but its own *Warnings* line doesn't list them,
so point your readers to the turns. If a thread carries taints, the note's text is withheld.

Send `keys/team.pub` by a separate, trusted route. Never share `keys/team.key`.

---

## Step 11: Run a workflow, and let it disagree with you

Workflow steps can read your files but not change them. They produce an answer, which
you can publish to shared memory. With `--domain`, each step also gets that
domain's tools and hooks. Some domains also label their results: `finrisk` adds `PII`, `legalai`
adds `PRIVILEGED` and `precmed` adds `PHI`. TOKN withholds those answers from the run
record and won't save the workflow for reuse.

### 11a. Publish an answer under a key

Record your own decision first, then let a workflow publish to the same key:

```text
tokn project memory add alder-flow --channel decisions --kind decision --key area-method --content "Report the planar 100 ha figure."
tokn project workflow run alder-flow --bundled adversarial-verification --domain geospatial --input "Read inputs/parcel/parcels.geojson. How should this parcel's area be reported?" --publish-channel decisions --publish-key area-method --air-gap --json
tokn project adjudicate list alder-flow
```

The result has a `contradiction_id`, and an item is waiting for you. This happens even
if the workflow agrees with you: its answer and your decision come from different
authors, so a person confirms which one stands. Settle it as in Step 3d.

> **Think about it: why didn't the newer, better-checked answer just win?**
> Because a machine shouldn't quietly replace what a person decided, even when the
> person is wrong. Here you are: the planar figure is about 70% too big. Each run counts
> as its own author, so a second run can't silently overrule the first one either.

### 11b. Hit a budget, then resume without paying twice

Give a project too small a budget on purpose:

```text
tokn project create alder-budget --budget-tokens 12000
tokn project workflow run alder-budget --bundled adversarial-verification --input "Is 100 hectares a safe figure for a parcel measured in EPSG:3857?" --air-gap --json
```

It should stop with `project budget cap exceeded` and exit `1`. If it finishes, your
model used fewer tokens, so try a smaller cap in a new project. Raise the cap and resume:

**Windows PowerShell**

```powershell
$run = (tokn project workflow list alder-budget --json | ConvertFrom-Json)[0].run_id
tokn project update alder-budget --budget-tokens 200000
tokn project workflow resume alder-budget $run --air-gap --json
Select-String "workflow" .nospace/projects/alder-budget/events.jsonl | ForEach-Object Line
```

**macOS / Linux**

```bash
RUN=$(tokn project workflow list alder-budget --json | sed -n 's/^ *"run_id": "\([^"]*\)".*/\1/p' | head -n 1)
tokn project update alder-budget --budget-tokens 200000
tokn project workflow resume alder-budget "$RUN" --air-gap --json
grep workflow .nospace/projects/alder-budget/events.jsonl
```

In the event log, each step has one `workflow.node.completed` line. If `produce`
finished before the stop, it appears once, *before* the failure. It was reused, not
run again.

Reuse works when a run **fails**. If you close the terminal mid-run, `resume` still
works but starts from the first step.

---

## Use it interactively

**In the REPL**, start `tokn agent-repl` in the same folder:

```text
/project use alder-audit
/project show
/project adjudicate list --all
/project memory query --query "parcel area"
/project metrology
/project workflow list
```

After `/project use` you can leave the project ID out of every command. The REPL has no `--spec` or `--memory-channel`, so create and plan from the CLI.

**In the browser**, run `tokn studio web`, open <http://127.0.0.1:8787> and expand
**Projects · Multi-Thread Work**:

- **Run** works when a model is configured as in Step 8a. Otherwise it stays grey and
  says why. **Cancel** appears during a run. For a cloud model, start Studio with
  `--air-gap=false`.
- **Workflow selector:** type your input in the main box and pick a template. **Plan
  Workflow** works offline. **Run Workflow** needs a model, and recent runs are listed
  below it. `iterative-refine` and `find-and-refute` can be run but not planned.
- **Resolve** needs an explicit choice *and* a written reason. Each choice shows the
  start of the claim and the thread it came from.
- Status updates arrive live as threads and workflows run, finish and are reviewed.

To follow the same live stream from a terminal:

```text
curl -N "http://127.0.0.1:8787/api/studio/projects/alder-audit/events?after=0"
```

In Windows PowerShell 5.1, type `curl.exe`. Actions taken in this Studio arrive as
they happen. Actions from another terminal appear when you reconnect.

---

## Your turn (guided)

Predict each result before you run it.

1. In a new project with `--posture certified`, add a thread with
   `--posture explore`. What refuses it?
2. In a copy of the spec, change the file `joint-report` owns to
   `reports/passport/findings.md`. Does the plan pass?
3. Publish a second value for `parcel-area-ha` with `--source-thread parcel-audit`.
   Is it a contradiction?

<details>
<summary>Check your answers</summary>

1. TOKN refuses with `thread cannot weaken project posture or sovereignty floor`.
2. It passes. Overlap matters only between threads that could run together, and
   `joint-report` waits for both audits.
3. Yes, even though `parcel-audit` made the winning claim. A thread can freely
   correct its own *proposed* entry. Once a person has ratified a value, a different
   one from any thread reopens the question.

</details>

## Challenge (your own repository)

Pick a repository with at least three separable workstreams. No answer key.

1. Write a four-thread spec in which at least two threads run in parallel.
2. Before planning, list every pair of paths that might collide.
3. Give one channel `block_tainted_writes` and explain who relies on it.
4. Run it, and have someone else review at least one thread.
5. Seal it and ask a colleague to verify using only the public key.

You are done when your colleague can name every omitted thread and say who settled
each disagreement, without asking you.

---

## Troubleshooting

| Message | What to do |
|---|---|
| `No model provider is configured` | Set a model (Step 8a), or add `--simulate`. Then `thread retry` the failed threads. |
| `Simulated execution cannot be approved` | Expected. Run the work with a model. |
| `is not in the mutable files list` | The thread tried to write outside its `owned_paths`. Widen them in the plan if that was intended. |
| `has unsafe path` | Use a file, a folder or a pattern like `reports/*.md`. `**` and TOKN's own folders are refused. |
| `resume requires air-gap enforcement` | Add `--air-gap`. A run that started offline must finish offline. |
| `model response missing tool or final field` | In `iterative-refine` or `find-and-refute`, the model's reply was not accepted. Use `adversarial-verification`, or `workflow resume` to try again. |
| `domain ... requires a TOKN trial or paid license` | Run `tokn license trial`, or add a licence. Then `thread retry` the failed thread. |
| Review rejected with `domain-check` | A data file, or a report from a domain other than `batterypass` and `geospatial`, contains the defect. Fix the content and keep the domain. |
| `unrecovered file edit failure(s)` | A write failed and the thread never fixed it. The message names the file. Use `thread retry`. |
| `... is not planned` | It already ran. Use `requeue`, `retry` or `continue`. |
| `blocking stitch conflict detected` | Look for an open adjudication, or a file changed after approval |

## Clean up

**Windows PowerShell**

```powershell
Set-Location $HOME
Remove-Item -Recurse -Force (Join-Path $HOME "tokn-lab/alder-audit")
Remove-Item Env:NOSPACE_MODEL_PROVIDER, Env:NOSPACE_MODEL_NAME, Env:OLLAMA_BASE_URL -ErrorAction SilentlyContinue
```

**macOS / Linux**

```bash
cd "$HOME"
rm -rf "$HOME/tokn-lab/alder-audit"
unset NOSPACE_MODEL_PROVIDER NOSPACE_MODEL_NAME OLLAMA_BASE_URL
```

## Next

- [studio-guided-ui](../studio-guided-ui/README.md): the same ideas without the terminal
- [instrument-pqc-replay-mcp](../instrument-pqc-replay-mcp/README.md): signing, tamper tests and replay in depth
- [agent-organization](../agent-organization/README.md): workers that claim tasks from a shared board
