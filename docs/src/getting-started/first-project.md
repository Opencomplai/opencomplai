# First Project: CI compliance gate for an AI model

This tutorial takes a small AI service from nothing to a compliance gate in CI,
with a real gap list and next steps along the way. Allow about 30 minutes.

The example is a recruitment service that scores candidates with an LLM, the kind
of system the EU AI Act treats as high-risk. Every command was run against release
0.18.0. If you have your own AI project, use it instead; the steps are the same.

## What you will build

- A committed `system-manifest.json` that declares what the system does and who
  you are under the Act.
- A local check that prints a per-article gap list and the templates to fix it.
- A GitHub Actions workflow that runs the check on every pull request and keeps
  `compliance-artifact.json` for auditors.

## Prerequisites

- Opencomplai installed ([Installation](installation.md))
- A project in a Git repository
- Python 3.11+

To follow along without a project, create two files in a new Git repository:

```python
# app.py
from openai import OpenAI

client = OpenAI()


def score_candidate(resume_text: str, job_description: str) -> dict:
    prompt = f"Rank this candidate from 1-10 for the job.\nJob: {job_description}\nResume: {resume_text}"
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
    )
    return {"score": resp.choices[0].message.content}
```

```text
# requirements.txt
openai>=1.0
```

## Step 1: Look at what the repo contains

=== "macOS / Linux"
    ```bash
    opencomplai scan --quick
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai scan --quick
    ```

You should see `evidence:` lines for the `openai` SDK (in `requirements.txt` and
twice in `app.py`), then `Discovery only — not a compliance verdict.` The `Detected
categories` line reads `(none)`: the default scan reaches only biometric and
critical-infrastructure signals, not employment. Read that as "not reached", not as
"does not apply". The last line, `No AI signals detected in this repo`, is a known
limitation (0.17.0 and 0.18.0): it is printed whenever `Detected categories` is `(none)`, even above
evidence lines like these. Trust the evidence lines. For areas 3 to 8, install
`opencomplai-ai` and run `scan --ai-intent` (see [Detect AI in your code](scanner.md)).
The scan wrote a `.ocignore` file at the repo root; review it and commit it.

## Step 2: Create the system manifest

=== "macOS / Linux"
    ```bash
    opencomplai init \
      --system-id "hiring-screener" \
      --intended-purpose "recruitment screening of candidates"
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai init --system-id "hiring-screener" --intended-purpose "recruitment screening of candidates"
    ```

Describe the real use case in plain words. `intended_purpose` is what the EU rules
read, and it is matched by keyword, so a vague purpose can pass a check it should
not. This creates `system-manifest.json`.

## Step 3: Record your role with the applicability checker

The checker stores your role and the risk tier in the manifest, so `check` fails a
high-risk or prohibited verdict even when the purpose text matches no keyword.
Run it interactively:

=== "macOS / Linux"
    ```bash
    opencomplai checker --write-manifest system-manifest.json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai checker --write-manifest system-manifest.json
    ```

or replay answers from a file, which you can commit and re-run (save it as plain
UTF-8 without a BOM: Windows PowerShell 5 `Out-File` and `>` add one, and
Opencomplai rejects it; write the manifest only with `opencomplai init`):

```json
{
  "answers": {
    "gate_is_ai_system": true,
    "e1_entity_type": "provider",
    "hr2_annex_iii": true,
    "s1_in_scope": true
  }
}
```

=== "macOS / Linux"
    ```bash
    opencomplai checker --answers answers.json --entity-type provider --write-manifest system-manifest.json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai checker --answers answers.json --entity-type provider --write-manifest system-manifest.json
    ```

The checker prints `High risk — Provider` with the obligations that follow and ends
with `Manifest written to system-manifest.json`. Commit the manifest:

=== "macOS / Linux"
    ```bash
    git add system-manifest.json answers.json .ocignore
    git commit -m "feat: add EU AI Act system manifest"
    ```

=== "Windows (PowerShell)"
    ```powershell
    git add system-manifest.json answers.json .ocignore
    git commit -m "feat: add EU AI Act system manifest"
    ```

The files the next steps write (`compliance-artifact.json`, `scan-report.json`,
`fixes/`) stay out of Git; the list of what to commit and ignore is in
[Quick Start](quick-start.md#what-to-commit-and-what-to-ignore). Add them to
`.gitignore` now:

```gitignore
compliance-artifact.json
scan-report.json
eval-report.json
fixes/
```

## Step 4: Run the check the way CI will

=== "macOS / Linux"
    ```bash
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    ```

```text
Opencomplai Compliance Check
  system_id:    hiring-screener
  commit_ref:   9f2c1ab...
  result:       CONTROL_FAIL
  duration_ms:  0
  signed:       no (OSS unsigned)
  failed_controls: EU_AIA_ART6_HIGH_RISK, EU_AIA_ART6_PROFILING
  scan_severity:     none
```

The exit code is `1`. That is the correct answer for this system: employment
screening is an Annex III use case, so the high-risk obligations apply, and
profiling of candidates always counts as high-risk (Art. 6(3)). It is a finding
about the use case, not a bug in the model. The next steps turn it into a list of
work. See [Reading your result](quick-start.md#reading-your-result) for what every
result value and control means.

!!! note "What the flags do"
    `--scan` runs the code scan. `--with-gaps` stores the per-article gap report in
    `compliance-artifact.json`. `--scan-mode ci` only sets the exit-code policy and
    never scans. A check without `--scan` and `--with-gaps` returns the verdict
    and two control ids and nothing else.

## Step 5: Read the gap list

=== "macOS / Linux"
    ```bash
    opencomplai gaps
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai gaps
    ```

`gaps` prints a six-column table, and at the default 80 columns the Evidence and
Rationale columns are cut off. Widen the terminal to more than 150 columns, or set
`COLUMNS` for one run (`COLUMNS=200 opencomplai gaps` in bash;
`$env:COLUMNS = 200; opencomplai gaps` in PowerShell), or print JSON with
`opencomplai gaps -o json` (the rows are under `payload.articles`). The
[`gaps` reference](../cli/gaps.md#read-the-table-at-80-columns) has a `jq` and a
PowerShell one-liner.

You get one row per EU AI Act article that applies to a provider of a high-risk
system. Twelve read `MISSING` in the 0.18.0 run of this example (Art. 6, 9, 11, 12,
13, 14, 16, 17, 43, 49, 72 and 73), and some read `UNVERIFIED` because nothing was
run for them. `Source` says whether a rule, an obligation, an evaluator or a
repository file decided the row, and `Rationale` says what is missing. Rows that
depend on files read `MISSING` until the file exists, and `PARTIAL` after, since a
file shows that something exists, not that it is adequate: an empty scaffold already
reads `PARTIAL`, so `PARTIAL` is not progress until the file is filled in. Art. 25 reads
`MET` only because you declared no substantial modification; nobody reviewed anything.

## Step 6: Get the fixes

=== "macOS / Linux"
    ```bash
    opencomplai recommend
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai recommend
    ```

This writes a fill-in template per open row into `fixes/` (12 files for this
example: `art9-risk_register_entry.md`, `art12-event_logging.py`,
`art17-qms_outline.md`, and so on). Do not commit `fixes/`: copy each template to
where the probe looks for it, fill it in, and commit that. Delete `fixes/` before
you re-run `gaps`: the probes read the repository, and the Art. 14 template holds
the construct the oversight probe searches for, so Art. 14 would read `PARTIAL`
from the template alone. `recommend` is deterministic; regenerate whenever you need a
template.

Take Art. 9, whose probe looks for `risk_register.json`, `risk-register.json` or a
file under `docs/` starting with `risk`:

=== "macOS / Linux"
    ```bash
    mkdir -p docs
    cp fixes/art9-risk_register_entry.md docs/risk-register.md
    # edit docs/risk-register.md: name the risks and the mitigations
    rm -r fixes
    opencomplai gaps
    ```

=== "Windows (PowerShell)"
    ```powershell
    New-Item -ItemType Directory -Force docs
    Copy-Item fixes/art9-risk_register_entry.md docs/risk-register.md
    # edit docs/risk-register.md: name the risks and the mitigations
    Remove-Item fixes -Recurse
    opencomplai gaps
    ```

Art. 9 now reads `PARTIAL` and names `docs/risk-register.md` as its evidence. Do the
same for the other rows, using the generators where one exists:

=== "macOS / Linux"
    ```bash
    opencomplai docs generate --system-id hiring-screener --manifest system-manifest.json
    opencomplai instructions generate
    cp instructions-for-use/instructions_for_use.md docs/instructions-for-use.md
    opencomplai qms generate --system-id hiring-screener --scaffold
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai docs generate --system-id hiring-screener --manifest system-manifest.json
    opencomplai instructions generate
    Copy-Item instructions-for-use/instructions_for_use.md docs/instructions-for-use.md
    opencomplai qms generate --system-id hiring-screener --scaffold
    ```

- `docs generate` writes the Annex IV dossier as `dossier_<id>.json`, which moves
  Art. 11 to `PARTIAL`. On this high-risk manifest it prints `schema: invalid` and
  `section2_complete=false` and exits `2` until the manifest holds the Annex IV provider
  fields (`training_data_description`, `model_architecture`, and the fields for Sections
  3, 4, 6, 7, 8 and 9); the file is written either way. See
  [docs generate](../cli/docs-generate.md#why-a-high-risk-dossier-exits-2).
- `instructions generate` drafts the Art. 13(3) instructions for use from the
  manifest and lists every point the manifest does not capture as `not captured`.
  It writes to `instructions-for-use/`; copy the Markdown to `docs/` for the Art. 13
  probe to find it, then fill in the missing points.
- `qms generate --scaffold` writes the 13 starter clause files of Art. 17 under
  `docs/qms/` and a `qms-document.md` with the per-clause status. The files read
  `Unfilled` until you edit them.

See [instructions generate](../cli/instructions-generate.md) and [qms](../cli/qms.md).
Re-run `opencomplai gaps` after each change.

## Step 7: Record the classification (optional)

If you agree that the system is high-risk and want CI to track the open article
rows rather than the classification itself, record that someone reviewed it:

=== "macOS / Linux"
    ```bash
    opencomplai accept --accepted-by "Compliance lead" \
      --statement "Reviewed: employment screening is Annex III; we accept the high-risk classification."
    git add .opencomplai
    git commit -m "chore: record high-risk classification acceptance"
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai accept --accepted-by "Compliance lead" --statement "Reviewed: employment screening is Annex III; we accept the high-risk classification."
    git add .opencomplai
    git commit -m "chore: record high-risk classification acceptance"
    ```

`accept` signs a record bound to the manifest under `.opencomplai/acceptances/`.
Commit it: `check` reads it from the repository. Run the check again:

```text
  result:       CONTROL_FAIL
  failed_controls: EU_AIA_ART6_PROFILING, Art. 11, Art. 12, Art. 13, Art. 16, ...
```

`EU_AIA_ART6_HIGH_RISK` is gone and the open article rows are listed instead. Each
row you close drops out of the list. `EU_AIA_ART6_PROFILING` stays: an acceptance
does not clear it, so a system whose declared purpose describes profiling of
people keeps exiting `1`. The acceptance never changes the outcome for a prohibited
practice (exit `3`). Details: [High-risk acceptance](../concepts/high-risk-acceptance.md).

## Step 8: Add the gate to GitHub Actions

Commit the manifest, the acceptance record and your fixes, then create
`.github/workflows/compliance.yml`:

```yaml
name: EU AI Act compliance
on: [push, pull_request]

permissions:
  contents: read
  pull-requests: write # sticky comment

jobs:
  compliance:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: Opencomplai/opencomplai-action@v1
        with:
          manifest: system-manifest.json
          strict: "true"
```

`strict: "true"` adds `--with-gaps --scan --fail-on major --require-exemption-record
--sign-if-available` to the check and posts the summary on the pull request. The
Action also uploads `compliance-artifact.json` as a workflow artifact, even when the
gate fails. A softer gate is `with-gaps: "true"` plus `args: --scan`. On a high-risk
system this exits `1` until every gap is closed, and `EU_AIA_ART6_PROFILING` never clears
in 0.17.0 and 0.18.0, so while you close gaps you can add `fail-on-error: "false"` to report without
failing the job. All inputs are in [GitHub Action](../guides/github-action.md).

### Without the Action

In any CI, install the CLI and run the same check against the committed manifest.
Do not run `init` in the pipeline: it would replace your manifest with a new one
that has no checker session. On GitHub Actions:

```yaml
name: EU AI Act compliance
on: [push, pull_request]

jobs:
  compliance:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - name: Install Opencomplai
        run: pip install opencomplai

      - name: Run compliance check
        run: opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci

      - name: Upload compliance artifact
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: compliance-artifact
          path: compliance-artifact.json
```

## Step 9: Verify the gate works

Push a commit. The workflow runs. If every control passes, the job exits `0`. If a
control fails, the job exits `1` and blocks the merge. For a failure you cannot
read from the log, run the same command locally, then `opencomplai gaps` and
`opencomplai recommend`.

## Step 10: Review `compliance-artifact.json`

Download the artifact from the Actions tab. It contains the full `ScanStatusArtifact`
— the machine-readable record suitable for auditors. It is signed only when a
signing key is available (`signature` is `null` otherwise). This is the shape of a
passing check; with `--with-gaps` it also carries `gap_report`, and with `--scan`,
`scan_summary`:

```json
{
  "install_id": "...",
  "system_id": "my-project",
  "commit_ref": "abc1234",
  "result": "pass",
  "failed_controls": [],
  "evidence_hashes": ["sha256:..."],
  "rationale_hash": "sha256:...",
  "duration_ms": 0,
  "pending_verifications_count": 0,
  "signature": null,
  "eval_summary": null
}
```

For something to hand to a colleague or an auditor, `opencomplai report` renders the
manifest, the rule results and the gap report as one `report.html`
(`--output report.pdf` for a PDF).

## Next steps

- Read [Reading your result](quick-start.md#reading-your-result) for every result value and common failed control.
- Explore [Advanced Patterns](../examples/advanced-patterns.md) — batch checks, `answers`, programmatic gating.
- Set up the full Docker deployment: [Deployment Quickstart](../deployment/quickstart.md).
- Extend the rule set: [Adding Rules](../contributing/adding-rules.md).
