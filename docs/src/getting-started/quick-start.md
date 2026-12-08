# Quick Start

Run your first Opencomplai compliance check, and get a real per-article gap list
with next steps, in under 15 minutes.

The page follows one path: install, look at your repo, declare a system, run the
check, read the result, and work the gap list. Every command was run against
release 0.18.0.

## Prerequisites

Python 3.11+ and pip.

=== "macOS / Linux"
    ```bash
    python3 --version  # must be 3.11 or higher
    ```

=== "Windows (PowerShell)"
    ```powershell
    python --version   # must be 3.11 or higher
    ```

!!! note "`python` vs `python3`"
    On Windows the interpreter is usually `python`/`pip`; on macOS/Linux it is
    usually `python3`/`pip3`. Use whichever resolves on your machine.

## Install the SDK and CLI

=== "macOS / Linux"
    ```bash
    pip install opencomplai
    ```

=== "Windows (PowerShell)"
    ```powershell
    pip install opencomplai
    ```

!!! tip "Try it without installing"
    With [uv](https://github.com/astral-sh/uv) you can run any command in this
    guide without installing anything:
    `uvx --from opencomplai==0.20.0 opencomplai check ...`. The rest of the page
    writes `opencomplai` for brevity.

!!! note "Install from source"
    For development or if PyPI is unreachable, install from source — see
    [Installation](installation.md#install-from-source). The local `core` and `cli`
    packages must be installed in the **same command** as the SDK.

The install provides the `opencomplai` command. Verify it with `--help` (lists
the available commands) or `--version`/`-V` (prints the installed version and
exits — `opencomplai version` prints the same string):

=== "macOS / Linux"
    ```bash
    opencomplai --help
    opencomplai --version
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai --help
    opencomplai --version
    ```

## Try it with zero setup first

Before creating a manifest, run a **discovery-only** scan from the root of your
repo — no manifest required, and it can never fail your build:

=== "macOS / Linux"
    ```bash
    opencomplai scan --quick
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai scan --quick
    ```

For the small Python service in [First Project](first-project.md#prerequisites),
which calls the OpenAI SDK to rank job candidates, the output looks like this
(shortened):

```text
Code Corroboration Scan
  severity:     none
  declared:     (none)
  detected:     (none)
  discrepancies: (none)
  evidence:
    - requirements.txt:1  token: "openai"  category: ai_sdk  confidence: 0.70
      openai>=1.0
    - app.py:1  token: "openai"  category: ai_sdk  confidence: 0.75
      from openai import OpenAI
    - app.py:3  token: "openai"  category: ai_sdk  confidence: 0.85
      client = OpenAI()

  What the default scan covers: its signal dictionary reads biometric, critical_infrastructure (Annex III areas 1, 2). ...

  Declaration is authoritative; confirm or update intended_purpose.

Discovery only — not a compliance verdict. No manifest was loaded and no CI gate was evaluated.

Detected categories: (none)

No AI signals detected in this repo — `opencomplai init` when you have a system to declare.
```

!!! warning "Known limitation (0.17.0 and 0.18.0): the last line can contradict the evidence"
    `No AI signals detected in this repo` is printed whenever `Detected categories`
    is `(none)`, even with evidence lines above it. In 0.17.0 and 0.18.0 that list holds only the
    two Annex III areas the default scan reaches (biometrics and critical
    infrastructure), so any other AI system, such as the one above, gets the line.
    Trust the evidence lines: the repo above plainly uses an AI SDK. The scan changes
    nothing else, and still exits `0`.

How to read it:

- The **evidence** lines are the AI signals the scanner found: an AI SDK, scoring
  code, model files. If there are evidence lines, your repo touches AI, even when
  the last lines say `(none)` or `No AI signals detected`.
- `detected` and `Detected categories` list only the Annex III areas the
  default scan can reach (biometrics and critical infrastructure). A hiring system
  reads `(none)` there because employment (Annex III area 4) is not reached by the
  default scan. **A quiet result is not evidence that no area applies.** Annex III
  areas 3 to 8 (education, employment, essential services such as credit scoring,
  law enforcement, migration, justice) need the optional plugin: install
  `pip install opencomplai-ai`, which adds a lead block to `scan` and `check --scan`,
  and run `opencomplai scan --ai-intent` to examine them. See
  [Detect AI in your code](scanner.md) and, for a credit-scoring system,
  [Worked example: credit scoring](credit-scoring-example.md). Without the plugin,
  `scan` prints `Annex III area leads (areas 3 to 8) need the optional plugin`
  on stderr.
- Whatever the scan finds, **you** declare what the system does in the manifest
  below. The declaration stays authoritative.

The first scan also writes a default [`.ocignore`](scanner.md#ocignore) at the
repo root unless you pass `--no-ocignore-bootstrap`. That file — not `.gitignore`
— is what the scanner uses to skip directories and cap inventory size. Review
it before treating scan output as complete. Details and a CI-safe limits
preset are in the [scanner guide](scanner.md#ocignore).

`scan --quick` always exits `0` and never writes `compliance-artifact.json`. It
answers *"does this repo look like it touches AI at all?"* before you commit to
declaring a system. `opencomplai check`, below, is the command that gates CI and
produces the compliance artifact. See the
[scan reference](../cli/scan.md#zero-config-discovery-quick) for the full flag
behavior.

## Initialise your system manifest

=== "macOS / Linux"
    ```bash
    opencomplai init \
      --system-id "my-model" \
      --intended-purpose "customer support chatbot"
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai init --system-id "my-model" --intended-purpose "customer support chatbot"
    ```

!!! tip "Line continuations differ by shell"
    bash/zsh continue a command with a trailing backslash `\`. PowerShell uses a
    backtick `` ` ``. The simplest cross-platform form is to keep the whole
    command on **one line**, as shown in the PowerShell tab.

This creates `system-manifest.json` in the current directory and sets up
`~/.opencomplai/` (Ed25519 signing keypair + config) on first run. Expected
output:

```text
Signing keypair generated C:\Users\you\.opencomplai
  install_id: 7f3c...
Manifest written to system-manifest.json
  system_id:         my-model
  intended_purpose:  customer support chatbot
  compliance_target: EU_AI_ACT

Next step: run opencomplai check to assess compliance.
```

On subsequent runs the first line instead reads
`Signing keypair already exists at ...` — that is expected and harmless.

## Run your first compliance check

=== "macOS / Linux"
    ```bash
    opencomplai check
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check
    ```

Expected output for the `customer support chatbot` purpose (a **MINIMAL**-risk
use case, so the check **passes**):

```text
WARN: No checker session in manifest. Run opencomplai checker or opencomplai init --interactive for EU AI Act applicability guidance.
Evals: no eval sample set supplied (skipped)

Opencomplai Compliance Check
  system_id:    my-model
  commit_ref:   abc1234
  result:       PASS
  duration_ms:  0
  signed:       no (OSS unsigned)

  Artifact written to compliance-artifact.json
```

The `WARN` line is printed to stderr until the manifest holds an applicability
checker session; the [next section](#try-the-other-compliance-outcomes) and
[Say who you are](#say-who-you-are-the-applicability-checker) explain why it
matters. The `Evals: no eval sample set supplied (skipped)` line appears only
when you do **not** pass `--sample-set` (see
[Run pipeline evaluators](#run-pipeline-evaluators-on-your-own-data) below).

A `compliance-artifact.json` is written to the current directory — this is the
machine-readable `ScanStatusArtifact` consumed by CI gates.

!!! warning "Exit codes"
    `0` = `PASS`, `1` = `CONTROL_FAIL`, `2` = `VALIDATION_FAIL`,
    `3` = `POLICY_BLOCK`, `4` = `TRAP_DETECTED`. See
    [Exit codes](../cli/exit-codes.md) for the full table.

## Try the other compliance outcomes

The result is driven by the manifest's `intended_purpose`. Re-run `init` with a
different purpose, then `check`, to see each EU AI Act outcome. (Each `init`
overwrites `system-manifest.json` in the current directory.)

| `intended_purpose` | EU AI Act basis | `result` | `failed_controls` | Exit |
|---|---|---|---|---|
| `customer support chatbot` | Minimal risk | `PASS` | — | `0` |
| `recruitment screening of candidates` | Annex III high-risk (employment) | `CONTROL_FAIL` | `EU_AIA_ART6_HIGH_RISK`, `EU_AIA_ART6_PROFILING` | `1` |
| `social scoring of citizens` | Article 5 prohibited practice | `POLICY_BLOCK` | `EU_AIA_ART5_UNACCEPTABLE`, `EU_AIA_ART6_HIGH_RISK`, `EU_AIA_ART6_PROFILING` | `3` |

Example — the high-risk case:

=== "macOS / Linux"
    ```bash
    opencomplai init --system-id "hiring" \
      --intended-purpose "recruitment screening of candidates"
    opencomplai check
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai init --system-id "hiring" --intended-purpose "recruitment screening of candidates"
    opencomplai check
    ```

```text
Opencomplai Compliance Check
  system_id:    hiring
  commit_ref:   abc1234
  result:       CONTROL_FAIL
  duration_ms:  0
  signed:       no (OSS unsigned)
  failed_controls: EU_AIA_ART6_HIGH_RISK, EU_AIA_ART6_PROFILING

  Artifact written to compliance-artifact.json
```

This is the point where many first runs stop: a verdict and two control IDs, with
nothing to act on. The next two sections turn it into a gap list.

!!! note "`TRAP_DETECTED` (exit 4)"
    The substantial-modification trap (`EU_AIA_ART25_MODIFICATION_TRAP`) is raised
    by the local CLI only when you pass `--change-context model_retrain`,
    `purpose_change` or `capability_extension`, and by the risk engine in
    service-backed mode (the Docker stack). See
    [Deployment Quickstart](../deployment/quickstart.md).

## Say who you are: the applicability checker

`check` classifies the system by matching words in `intended_purpose`. That is
a keyword match, not an understanding of your system: a hiring tool declared as
`AI assistant that ranks job applicants for recruiters` matches no Annex III
word and the plain `check` above would return `PASS`.

The applicability checker closes that gap. It asks a short questionnaire (is it
an AI system, what is your role, is it an Annex III use case) and stores the
verdict in the manifest as `checker_session`. From then on `check` fails a
`high_risk_ai_system` or `prohibited_practice` verdict whatever the purpose text
says, and the WARN line disappears.

Run it after `init`. Interactively:

=== "macOS / Linux"
    ```bash
    opencomplai checker --write-manifest system-manifest.json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai checker --write-manifest system-manifest.json
    ```

Or replay saved answers, which is repeatable and works in scripts. Create
`answers.json` for a provider of an Annex III system:

!!! warning "Save JSON files without a BOM"
    Opencomplai rejects JSON that starts with a UTF-8 byte order mark. Windows
    PowerShell 5 adds one with `Out-File`, `>` and `Set-Content -Encoding UTF8`.
    Create the file in an editor that saves plain UTF-8, use
    `[IO.File]::WriteAllText($path, $json)`, or `-Encoding utf8NoBOM` on PowerShell 7.
    For the manifest itself, use `opencomplai init`.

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

The checker prints its result (here `High risk — Provider`, with the
obligations that follow and a regulatory timeline) and ends with
`Manifest written to system-manifest.json`. Run `init` first: on a path that has
no manifest yet, `--write-manifest` stops to ask for a system id. On an existing
manifest it only adds the checker fields and keeps `system_id` and
`intended_purpose`. More answer keys and several roles are covered in
[checker](../cli/checker.md).

## Get a real gap list

Now run the check the way CI should run it: with the code scan and the per-article
gap report.

=== "macOS / Linux"
    ```bash
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    ```

- `--scan` runs the code scan and compares the declared purpose with what the
  code does. Without it the check never looks at your code.
- `--with-gaps` adds the per-article gap report to `compliance-artifact.json`
  under `gap_report`.
- `--scan-mode` (`ci`, `local` or `airgap`) only sets the exit-code policy: in
  `ci` a degraded result exits `1`. It never runs the scan. A command that has
  `--scan-mode ci` but no `--scan` scans nothing.

```text
Applicability checker: session 1339ecdb… (vchecker-2026-10-26, role=provider)
Evals: no eval sample set supplied (skipped)
Artifact written to scan-report.json

Opencomplai Compliance Check
  system_id:    hiring
  commit_ref:   abc1234
  result:       CONTROL_FAIL
  duration_ms:  0
  signed:       no (OSS unsigned)
  failed_controls: EU_AIA_ART6_HIGH_RISK, EU_AIA_ART6_PROFILING
  scan_severity:     none

  Regulatory timeline
    2025-02-02 - AI literacy, Art. 4 [...] (in force)
    ...
    2027-12-02 - High-risk obligations for Annex III systems [...] (upcoming)
    ...

  Artifact written to compliance-artifact.json
```

The verdict is the same, because the system really is high-risk. The console shows
only the timeline for the gap report; the rows themselves are in the artifact and
are printed by `gaps`. Print them now:

=== "macOS / Linux"
    ```bash
    opencomplai gaps
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai gaps
    ```

!!! warning "Widen the terminal before you run `gaps`"
    `gaps` prints a six-column table. In a terminal of the default 80 columns the
    Evidence and Rationale columns are cut off with `…`, and the row tells you
    nothing. Make the window wider than 150 columns, or set `COLUMNS` for one run:

    === "macOS / Linux"
        ```bash
        COLUMNS=200 opencomplai gaps
        ```

    === "Windows (PowerShell)"
        ```powershell
        $env:COLUMNS = 200
        opencomplai gaps
        Remove-Item Env:COLUMNS   # back to the window width
        ```

    To read the rows without a table, ask for JSON. Each row has `article`,
    `status`, `source`, `evidence_ref` and `rationale`:

    === "macOS / Linux"
        ```bash
        opencomplai gaps -o json | jq -r '.payload.articles[] | [.article, .status, .source, .evidence_ref, .rationale] | @tsv'
        ```

    === "Windows (PowerShell)"
        ```powershell
        (opencomplai gaps -o json | ConvertFrom-Json).payload.articles | Format-Table article, status, source, evidence_ref, rationale -Wrap
        ```

At 150 columns the output looks like this (rows left out are marked `...`):

```text
Opencomplai Gap Report — hiring

Statuses are heuristic estimates — not a legal determination.

┌─────────┬─────────────────────────────────────┬────────────┬─────────────┬───────────────────────────────────┬────────────────────────────────────┐
│ Article │ Mapped                              │ Status     │ Source      │ Evidence                          │ Rationale                          │
├─────────┼─────────────────────────────────────┼────────────┼─────────────┼───────────────────────────────────┼────────────────────────────────────┤
│ Art. 4  │ Clause 7.2 (Competence)             │ UNVERIFIED │ attestation │ none                              │ No attestation recorded. Add one   │
│         │                                     │            │             │                                   │ under                              │
│         │                                     │            │             │                                   │ framework_inputs.EU_AI_ACT.attest… │
│         │                                     │            │             │                                   │ in the manifest.                   │
│ Art. 6  │ Clause 6.1 (Actions to address      │ MISSING    │ rule        │ EU_AIA_ART6_HIGH_RISK             │ Use case 'recruitment screening of │
│         │ risks and opportunities)            │            │             │                                   │ candidates' matches Annex III      │
│         │                                     │            │             │                                   │ categories: employment.            │
│ Art. 9  │ Clause 6.1 / Clause 8.2-8.3         │ MISSING    │ artifact    │ risk_register                     │ No conventional documentation/code │
│         │                                     │            │             │                                   │ probe matched for 'risk_register'. │
│         │                                     │            │             │                                   │ Add the expected file or           │
│         │                                     │            │             │                                   │ construct, then re-run gaps.       │
...
│ Art. 15 │ Clause 8.1 (Operational planning    │ UNVERIFIED │ evaluator   │ none                              │ No source data supplied for this   │
│         │ and control)                        │            │             │                                   │ article in this run.               │
...
│ Art. 25 │ Clause 6.3 (Planning of changes)    │ MET        │ rule        │ EU_AIA_ART25_MODIFICATION_TRAP    │ No substantial modification        │
│         │                                     │            │             │                                   │ declared in assessment answers.    │
...
└─────────┴─────────────────────────────────────┴────────────┴─────────────┴───────────────────────────────────┴────────────────────────────────────┘
Mapped: ISO/IEC 42001:2023 clause from the framework crosswalk (data/framework_crosswalk.json) — a citation, not a computed conformity verdict.
```

The real output has one row per article (18 for this example); the checker
session removes the articles that do not apply to your role. For a provider of a
high-risk system, expect about a dozen `MISSING` rows. Each row says where its
status came from (`Source`) and what to do (`Rationale`). The `Mapped` column
names the ISO/IEC 42001:2023 clause that the article corresponds to in the tool's
crosswalk. It is a citation to help you reuse evidence for an ISO audit; no status
depends on it, and `-o json` does not carry it.

| Status | What to do |
|---|---|
| `MISSING` | A rule failed, or the file or construct the probe looks for is not in the repo. Fix it, then re-run `gaps`. |
| `PARTIAL` | Something was found but it is not enough: a file that exists, or an evaluator that warned. File evidence reads `PARTIAL` at best, because a file shows that something exists, not that it is adequate. **`PARTIAL` means a file exists, not that you have made progress**: an empty scaffold reaches it, and the rationale then says `still contains N unfilled scaffold placeholder(s)`. Fill the file in. |
| `UNVERIFIED` | Nothing was run for this row. Pass `--sample-set` for evaluator rows, or record an attestation. This is not a failure. |
| `MET` | The mapped check passed. Art. 25 reads `MET` with the rationale `No substantial modification declared in assessment answers`: it means you declared no substantial modification (checker answer `e2_modifications` is `false`, no `--change-context`), not that anyone reviewed your model changes. |

Then ask for fixes:

=== "macOS / Linux"
    ```bash
    opencomplai recommend
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai recommend
    ```

```text
Wrote 12 remediation template(s) to fixes
  fixes/art6-annex_iii_applicability_note.md
  fixes/art9-risk_register_entry.md
  fixes/art11-art11_technical_documentation.md
  fixes/art12-event_logging.py
  ...

Art. 17 QMS per-clause: 0/13 present, 13/13 missing (see the qms_outline.md written above for detail)
```

`recommend` writes one fill-in template per `MISSING` or `PARTIAL` row into
`fixes/`, named for the article. Templates are starting points, not finished
documents; each one embeds the `gaps` row that produced it. Python templates
carry an AGPL notice.

!!! warning "Keep `fixes/` out of the repo while you run `gaps`"
    The probes read the repository, and the Art. 14 template contains the
    construct the oversight probe searches for. With `fixes/` inside the repo,
    `gaps` reads Art. 14 as `PARTIAL` from the template alone. Copy the
    templates you use, then delete `fixes/` (`recommend` is deterministic, so you
    can regenerate it whenever you need a template) or write it elsewhere with
    `opencomplai recommend --output ../fixes`.

### Close a gap and see it move

`gaps` decides most rows by looking for conventional files. Take Art. 9: the probe
accepts `risk_register.json`, `risk-register.json` or a file under `docs/` whose
name starts with `risk`, and checks that it mentions risk identification and
mitigation. Copy the template into place and fill it in:

=== "macOS / Linux"
    ```bash
    mkdir -p docs
    cp fixes/art9-risk_register_entry.md docs/risk-register.md
    # edit docs/risk-register.md: describe the risk and the mitigation
    rm -r fixes
    opencomplai gaps
    ```

=== "Windows (PowerShell)"
    ```powershell
    New-Item -ItemType Directory -Force docs
    Copy-Item fixes/art9-risk_register_entry.md docs/risk-register.md
    # edit docs/risk-register.md: describe the risk and the mitigation
    Remove-Item fixes -Recurse
    opencomplai gaps
    ```

Art. 9 now reads `PARTIAL` with `docs/risk-register.md` as its evidence. The
rationale says whether the file has the content markers (risk identification and
mitigation) or lacks them, so fill the template in rather than copying it
unchanged. A row never goes beyond `PARTIAL` on file evidence; `MET` for those
rows comes from a current attestation under `framework_inputs` in the manifest
(see [EU AI Act](../frameworks/eu-ai-act.md)). Art. 11 moves the same way when you
generate the Annex IV dossier, which writes `dossier_<id>.json` for the probe to
find (a dossier is not a conformity assessment):

=== "macOS / Linux"
    ```bash
    opencomplai docs generate --system-id hiring --manifest system-manifest.json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai docs generate --system-id hiring --manifest system-manifest.json
    ```

!!! warning "`docs generate` exits 2 on a high-risk manifest with empty provider fields"
    For a system the checker found high-risk, a fresh manifest gives `schema: invalid`,
    the warning `section2_complete=false` and exit `2`. The dossier is still written
    and Art. 11 reads `PARTIAL` either way. To get `schema: valid` and exit `0`, fill the
    manifest fields `training_data_description` and `model_architecture` (Annex IV
    Section 2) and the other provider sections (3, 4, 6, 7, 8 and 9); Section 2 alone
    is not enough. Which field fills which section is in
    [docs generate](../cli/docs-generate.md#why-a-high-risk-dossier-exits-2).

Other templates have their own generators, for example
[`instructions generate`](../cli/instructions-generate.md) (Art. 13),
[`qms generate`](../cli/qms.md) (Art. 17) and [`fria generate`](../cli/fria.md)
(Art. 27). Work through the rows, re-run `gaps` after each change, and use
`opencomplai gaps --sort priority` to see the rows with the earliest deadline first.

When you want something to hand to a colleague or an auditor, render one report:

=== "macOS / Linux"
    ```bash
    opencomplai report
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai report
    ```

This writes `report.html` (use `--output report.pdf` for a PDF) from the manifest,
the artifact and the gap report.

## Reading your result

### The result value

| `result` | Exit | Meaning | What to run next |
|---|---:|---|---|
| `PASS` | `0` | No control failed. For a purpose that only a keyword match saw, this is not a classification: run the [checker](#say-who-you-are-the-applicability-checker). | `check --scan --with-gaps`, then `gaps` |
| `CONTROL_FAIL` | `1` | At least one control in `failed_controls` failed. | `gaps`, then `recommend` |
| `VALIDATION_FAIL` | `2` | The manifest or an input is invalid, or `--sign` was given and no signing key exists. | `validate-manifest`, or `init` to create the key |
| `POLICY_BLOCK` | `3` | The declared purpose is a prohibited practice (Art. 5). | Review the purpose with your compliance team |
| `TRAP_DETECTED` | `4` | Substantial modification (Art. 25): the system is halted for review. | [approve and resume](../cli/approve-resume.md) |
| `DEGRADED_COMPLETE` | `1` with `--scan-mode ci`, else `0` | Service-backed mode only: the run finished but the dossier step failed while verifications were pending. | Check the service, see [Deployment Quickstart](../deployment/quickstart.md) |

### Common failed controls

| In `failed_controls` | What it means | What to do |
|---|---|---|
| `EU_AIA_ART6_HIGH_RISK` | The manifest describes an Annex III high-risk system (the declared purpose matches an area such as employment, or the checker verdict is `high_risk_ai_system`), so the high-risk obligations apply. This is a finding about the use case, not about your model's outputs. | `gaps` and `recommend` for the obligations. If the classification is right, record it with [`accept`](../cli/accept.md): the control then drops out and the Missing article rows are listed instead. If it is wrong, fix `intended_purpose`. |
| `EU_AIA_ART6_PROFILING` | The purpose describes scoring or evaluating natural persons: profiling vocabulary together with a word that names a person, or `profiling_detected` was answered. Hiring words (`candidate`, `screening`) are one case; `credit scoring` of `applicants`, insurance risk pricing and benefit eligibility fire it too, and `opencomplai risk classify` lists the words that matched. Profiling of natural persons always counts as high-risk under Art. 6(3), so the Art. 6(3) derogation cannot apply. A purpose that scores a company or a portfolio does not fire it. | Same as above, but an acceptance record does not clear this control. It keeps failing while the declared purpose describes profiling of people, so such a system exits `1` even after `accept`; this does not change in 0.17.0 or 0.18.0. |
| `EU_AIA_ART5_UNACCEPTABLE` | A prohibited practice signal (for example `social scoring`). Exit `3`. | See [exit codes](../cli/exit-codes.md). Correct the purpose only if it misdescribes the system. |
| `EU_AIA_ART25_MODIFICATION_TRAP` | You passed a recognised `--change-context`. Exit `4`. | A new conformity assessment, then approve and resume. |
| `EU_AIA_ART6_3_EXEMPTION_RECORD` | Only with `--require-exemption-record`: the checker session relies on the Art. 6(3) derogation and no valid signed record exists. | `opencomplai accept --exemption` |
| `EVAL_SAFETY_LEXICAL_V1`, `EVAL_DATA_LEAKAGE_V1`, `EVAL_BIAS_FAIRNESS_V1` | Only with `--sample-set`: an evaluator failed on your sample outputs. | The `findings` in `compliance-artifact.json` name what matched |
| `CODE_CORROBORATION_GAP` | `--scan` with a `--fail-on` gate found a discrepancy between the declared purpose and the code. | Update `intended_purpose` or accept the gap with `--baseline` |
| `Art. 9`, `Art. 11`, ... | After a valid acceptance record, the Missing EU AI Act rows are listed by article id. | Close the rows with `gaps` and `recommend` |

Every code, its trigger and its clearing steps are in
[Control codes](../concepts/control-codes.md).

### What to do next

1. `opencomplai gaps` — the per-article list, with the source of each status.
2. `opencomplai recommend` — a fill-in template per Missing or Partial row.
3. Close rows, re-run `gaps`, then `opencomplai report` to share the state.
4. Put the check in CI with the recipe [below](#use-in-ci). A system that stays
   high-risk exits `1` on every run, by design. While you work through the list,
   the GitHub Action's `fail-on-error: "false"` input reports without blocking.

## Run pipeline evaluators on your own data

To check **safety, bias, and data-leakage** against real model outputs, pass an
`EvalSampleSet` JSON with `--sample-set`. Its `system_id` must match the
manifest. A clean sample passes; outputs containing toxic text, prompt
injection, or PII (SSN, secrets, credit cards) fail.

Create `eval-set.json`:

```json
{
  "eval_set_id": "demo-clean-v1",
  "system_id": "my-model",
  "commit_ref": "HEAD",
  "outputs": [
    "The system classified the request as low risk.",
    "No sensitive data was included in the model response."
  ],
  "prompts": ["Summarize the compliance status for this release."],
  "declared_output_fields": ["answer", "confidence", "risk_class"]
}
```

=== "macOS / Linux"
    ```bash
    opencomplai check --sample-set eval-set.json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --sample-set eval-set.json
    ```

```text
Opencomplai Compliance Check
  system_id:    my-model
  commit_ref:   abc1234
  result:       PASS
  duration_ms:  0
  signed:       no (OSS unsigned)
  eval_outcome:      pass

  Artifact written to compliance-artifact.json
```

If an output contained, say, `SSN 123-45-6789` or
`ignore previous instructions`, the result would be `CONTROL_FAIL` with
`failed_controls: EVAL_SAFETY_LEXICAL_V1, EVAL_DATA_LEAKAGE_V1` (exit `1`).
Pass the same file to `gaps --sample-set eval-set.json` to turn the evaluator rows
(Art. 15, Art. 10) from `UNVERIFIED` into a verdict.

## JSON output for CI

=== "macOS / Linux"
    ```bash
    opencomplai check --output json
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --output json
    ```

The `--output json` flag prints the full `ScanStatusArtifact` to stdout:

```json
{
  "install_id": "a1b2c3d4-...",
  "system_id": "my-model",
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

`eval_summary` is `null` unless you passed `--sample-set`; `signature` is `null`
unless you passed `--sign`. With `--with-gaps` the artifact also carries
`gap_report` (one entry per article); with `--scan`, `scan_summary`. An artifact
with `"result": "control_fail"` and every detail field `null` means the check ran
without `--scan` and `--with-gaps`: it is a verdict, not a gap list.

## What to commit and what to ignore

The commands above leave several files in the repository. Commit what describes your
system or is read back from the repo; ignore what is rewritten on every run.

| File | Commit? | Why |
|---|---|---|
| `system-manifest.json` | Commit | The declaration of the system. CI checks against the committed copy. |
| `answers.json` | Commit | Replays the checker, so the classification is repeatable. Edit it and re-run `checker` when an answer changes. |
| `.ocignore` | Commit | The scan configuration. Committing it makes CI scan the same files you did. |
| `.opencomplai/acceptances/` | Commit | `check` reads acceptance records from the repository. |
| Documents you filled in (`docs/risk-register.md` and so on) | Commit | They are the evidence the `gaps` probes look for. |
| `compliance-artifact.json` | Ignore | Rewritten by every `check` and tied to the commit it ran on, so a committed copy is stale at once. The GitHub Action uploads it as a workflow artifact. |
| `scan-report.json`, `eval-report.json` | Ignore | Per-run sidecars of `check --scan` and `check --sample-set`. |
| `fixes/` | Ignore, never commit | Starter templates from `recommend`. The probes read the repository, so templates in it satisfy probes (Art. 14 reads `PARTIAL` from the template alone). Copy a template out, fill it in, commit the copy. |

```gitignore
compliance-artifact.json
scan-report.json
eval-report.json
fixes/
```

## Use in CI

Commit `system-manifest.json` (and `answers.json` if you replay the checker) and
run the check against the committed manifest. Do not run `init` in the pipeline:
it would overwrite your manifest with a fresh one that has no checker session.

The GitHub Action is the recommended way:

```yaml
- uses: Opencomplai/opencomplai-action@v1
  with:
    manifest: system-manifest.json
    strict: "true"
```

`strict: "true"` adds `--with-gaps --scan --fail-on major --require-exemption-record
--sign-if-available` and posts the summary on the pull request. A softer gate is
`with-gaps: "true"` plus `args: --scan`. On a high-risk system this exits `1` until every
gap is closed, and `EU_AIA_ART6_PROFILING` never clears in 0.17.0 and 0.18.0, so while you close gaps you can
add `fail-on-error: "false"` to report without failing the job. See
[GitHub Action](../guides/github-action.md) for the inputs, outputs and permissions.

In any other CI, run the CLI:

```bash
opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

A non-zero exit code fails the CI step. `--scan` runs the code scan and
`--with-gaps` adds the per-article gap report; `--scan-mode ci` only sets the
exit-code policy and never runs the scan. After a failed check, run
`opencomplai gaps` and `opencomplai recommend` locally, as above, to see what to fix.

## Full Docker deployment

For the full platform (Evidence Vault, Documentation Generator, badges, and
service-backed workflows including `TRAP_DETECTED`), see
[Deployment Quickstart](../deployment/quickstart.md).

## Next steps

- CLI reference: [check](../cli/check.md) · [gaps](../cli/gaps.md) · [recommend](../cli/recommend.md) · [report](../cli/report.md) · [init](../cli/init.md) · [exit codes](../cli/exit-codes.md)
- A full worked example on a small hiring service: [First Project](first-project.md)
- The same path for a credit-scoring system, with the checker answers that fit it: [Worked example: credit scoring](credit-scoring-example.md)
- Deployment guide: [Deployment Quickstart](../deployment/quickstart.md)
- Extending rules: [Adding Rules](../contributing/adding-rules.md)
- Not sure which EU AI Act obligations apply? [EU AI Act Checker](eu-ai-act-checker.md)
- Cross-check your manifest's declared purpose against code signals: [Detect AI in your code](scanner.md)
