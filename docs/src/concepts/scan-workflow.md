# Scan workflow

What `opencomplai check` actually does, step by step, and how to read what it writes.

A bare `opencomplai check` reads the manifest and classifies it. It does not read your code
(`--scan`) and does not build the per-article gap report (`--with-gaps`). To get both in CI:

```bash
opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

`--scan-mode` (`ci`, `local` or `airgap`) only sets the exit-code policy: in `ci`, a `degraded_complete`
result exits `1` instead of `0`. It never runs the scan and it does not change any verdict.

## Local mode (no `OPENCOMPLAI_API_URL`)

When the gateway URL is not set, the check runs entirely locally:

```text
 1. Read and validate system-manifest.json (exit 2 on an error)
 2. Resolve the commit ref; with --sign, stop with exit 2 if there is no key
 3. Run the evaluators, only with --sample-set
 4. Run the code scan, only with --scan (writes scan-report.json)
 5. Run the four risk rules on the manifest's intended_purpose (assess())
 6. Build a ScanStatusArtifact: pass, control_fail, policy_block or trap_detected
 7. With --scan and a failed gate (see below), add CODE_CORROBORATION_GAP
 8. Apply the checker verdict, a committed acceptance record and, with
    --require-exemption-record, the Art. 6(3) exemption gate
 9. Halt the system if a trap or a failed high-risk scan gate fired
10. With --with-gaps or --gate, build the per-article gap report and apply the gates
11. Stamp provenance, sign (if --sign), write compliance-artifact.json
12. Print human-readable output (or JSON with --output json) and exit
```

## Service-backed mode (with `OPENCOMPLAI_API_URL`)

When the gateway URL is set, the CLI orchestrates a 10-step workflow via the gateway API:

```text
Step 1  — emit compliance_check_started event to evidence ledger
Step 2  — POST /v1/manifests/validate validate manifest
Step 3  — POST /v1/risk/classify run risk classification
Step 4  — trap-gate check (Phase 12)
Step 5  — derive failed controls from the risk class and any evaluator failures
Step 6  — POST /v1/verify/claims verify the manifest claim
Step 7  — POST /v1/docs/generate generate Annex IV dossier
Step 8  — finalize ScanStatusArtifact
Step 9  — POST /v1/evidence/events emit compliance_check_completed
Step 10 — sign (if --sign), append the artifact to the ledger, write
          compliance-artifact.json, print output, exit
```

A service that cannot be reached exits `3`. This is the only mode that can produce `degraded_complete`.

## Output: `ScanStatusArtifact`

Both modes produce a `ScanStatusArtifact` written to `compliance-artifact.json` (in `--output-dir`, default the
current directory). The first fields are the verdict:

```json
{
  "install_id": "a1b2c3d4-...",
  "system_id": "my-model",
  "commit_ref": "abc1234",
  "result": "pass",
  "failed_controls": [],
  "evidence_hashes": ["sha256:..."],
  "rationale_hash": "sha256:...",
  "duration_ms": 42,
  "pending_verifications_count": 0,
  "signature": null
}
```

Every field the artifact can carry:

| Field | What it holds |
|---|---|
| `install_id` | A UUID for this installation, from the config `opencomplai init` wrote. |
| `system_id`, `commit_ref` | The system and the resolved commit the verdict is for. |
| `result` | `pass`, `control_fail`, `validation_fail`, `policy_block`, `trap_detected` or `degraded_complete`. See [Exit code mapping](#exit-code-mapping). |
| `failed_controls` | The control codes that failed. See [Control codes](control-codes.md). Empty on `pass`. |
| `evidence_hashes` | `sha256:` digests of the files the run read or wrote (manifest, `scan-report.json`, `eval-report.json`), with CRLF folded to LF. In service mode, ledger event ids. Hashes only, never content. |
| `rationale_hash` | SHA-256 of the one-line risk summary, for example `Risk classification: HIGH. 2 rules passed, 2 rules failed.` |
| `duration_ms`, `pending_verifications_count` | How long the run took; how many service verifications were still pending (`0` locally). |
| `signature` | Base64 Ed25519 signature, or `null` when the artifact is unsigned. See [Signing](#signing-and-verifying). |
| `eval_summary` | With `--sample-set`: the evaluator outcomes (`overall_outcome`, `failed_evaluator_ids`, `skipped_evaluators`). Otherwise `null`. See [Evaluators](evaluators.md). |
| `scan_summary` | With `--scan`: scan id, `severity`, `detected_categories`, `discrepancies`, `report_hash`, `detector_errors`. Otherwise `null`. See [Scan corroboration](#scan-corroboration). |
| `gap_report` | With `--with-gaps`: one row per EU AI Act article. See [Gap statuses](#gap-statuses). Otherwise `null`. |
| `nist_rmf_report` | With `--with-gaps` and `NIST_AI_RMF` among the targets: one row per subcategory. Otherwise `null`. See [NIST AI RMF](nist-ai-rmf.md). |
| `framework_reports` | With `--with-gaps` and targets other than exactly the EU AI Act or exactly NIST AI RMF: one report per framework. Left out otherwise. |
| `gates` | One entry per framework gated with `--gate`, with its own `failed_controls` and `waived_controls`. Left out when nothing is gated. |
| `controls` | A control-register summary, written when `check --with-gaps` runs (with or without an evidence vault; left out when a configured vault sync fails). See [Controls lifecycle](controls.md). |
| `rule_set_version`, `cli_version`, `schema_version` | Which rules, which CLI and which schema produced the file. See [Rule-set versioning](rule-set-versioning.md). |
| `manifest_sha256` | SHA-256 of the manifest, CRLF folded to LF. |
| `timestamp`, `policy_bundle_version` | When the run happened (UTC) and `cli-<version>`. |
| `tree_sha256`, `tree_dirty` | A digest of the tracked and untracked non-ignored files when `check` ran, and whether the tree had uncommitted changes. Left out outside a git repository. |
| `summaries` | Leaf-only counts for the oversight log, agents, QMS, incidents and deployer packs. No free text. See [Published schemas](published-schemas.md). |
| `attestation_bundle` | The attestation bundle's hash and signature, or why none could be used. Left out when none was configured. |

Fields that do not apply to a run are left out or `null`, so an artifact from an older version of the CLI
stays valid.

## Exit code mapping

| `ScanResult` | Exit code |
|---|---|
| `pass` | `0` |
| `control_fail` | `1` |
| `validation_fail` | `2` |
| `policy_block` | `3` |
| `trap_detected` | `4` |
| `degraded_complete` | `0`, or `1` with `--scan-mode ci` (service-backed runs only) |

See [Exit codes](../cli/exit-codes.md) for the contract and what to do on each.

## Scan corroboration

`--scan` compares what your code does with what the manifest declares.

1. The **declared** categories come from `intended_purpose`, using the same matcher as the risk rules.
2. The scan reads source, dependency files, config and notebooks and records **evidence** (an import, a call site,
   a model file, an endpoint) tagged with a signal category, for example `ai_sdk`, `biometric`,
   `scoring_profiling`, `pii_dataflow` or `agent_framework`, and the detector that produced it.
3. Evidence that maps to an Annex III area, or to `unacceptable`, that the purpose does not declare is a
   **discrepancy**. The report's `severity` is `none` with no discrepancy; otherwise `info`, `minor`, `major`
   or `critical`, rising with how much of the evidence is reachable production code.
4. `--fail-on none|new-major|major|critical` turns a severity into a failed check
   (`CODE_CORROBORATION_GAP`). A detector error or an incomplete scan fails the check whatever `--fail-on` says.

A quiet scan is not evidence that no area applies: the signal dictionary of the default scan reaches Annex III
areas 1 and 2 only, and `check --scan` prints a notice saying so. Areas 3 to 8 need `opencomplai scan --ai-intent`
or `scan --propose`. See [Annex III detection benchmark](annex-iii-benchmark.md) and
[Evidence](evidence.md#scanner-signal-categories-and-detectors). Findings in test, docs, generated and vendor code
weigh much less than findings in production code. The full scan output is written to `scan-report.json`; the
artifact carries only the summary.

## Gap statuses

With `--with-gaps` (and always with `opencomplai gaps`) each EU AI Act article gets one row with a status,
a source and a rationale.

| Status | Meaning |
|---|---|
| `met` | The evidence for the article was found: a passing rule, a probe that found the expected file or construct, a passing evaluator, or a recorded attestation. |
| `partial` | Something was found but it does not settle the article: a declaration in the manifest, a heuristic probe, evidence imported from another tool. |
| `missing` | A rule failed, a scan found an undeclared area, or no evidence was found. Missing rows are what an accepted high-risk system still fails on. |
| `unverified` | The obligation applies but nothing could decide it: no check ran, no attestation is recorded, or the evidence is detection-only. |

When an article draws on several sources the worst status wins, in the order `missing`, `partial`, `unverified`,
`met`. A row's `source` is one of `rule`, `obligation`, `scan`, `evaluator`, `artifact`, `attestation`,
`crosswalk` (re-projected from another framework) or `manifest`. `confidence_label` is `measured`, `attested`,
`heuristic_estimate` or `not_assessed`. A scan detection alone never reads `met`. Articles that do not apply to
the recorded checker session are left out of `articles` and listed under `not_applicable`.

The gap report does not change the exit code by itself. See [`gaps`](../cli/gaps.md).

## Signing and verifying

`check --sign` signs the finished artifact with the Ed25519 key `opencomplai init` wrote to
`~/.opencomplai/signing.key`, or the base64 PEM in `SIGNING_KEY_PRIVATE`. Without a key it exits `2`;
`--sign-if-available` writes an unsigned artifact with a warning instead. The default is unsigned.

The signature covers every other field, so the artifact is signed last: provenance stamps, scan override,
checker verdict, gates and the gap report are all in place first. It is domain-separated: a signature made for
an artifact does not verify as a signature for a dossier, a badge or any other signed file.

```bash
opencomplai verify compliance-artifact.json
```

prints `verified: signature matches` and exits `0`. It exits `1` for an unsigned or invalid file and `2` for bad
input. `--pub-key` points at another public key (the default is `~/.opencomplai/signing.pub`). A signature
proves the file was not altered after signing by the holder of that key; it does not say who the holder is. See
[`verify`](../cli/verify.md).

## Gateway API endpoints (service-backed mode)

| Endpoint | Purpose |
|---|---|
| `POST /v1/manifests/validate` | Validate system manifest |
| `POST /v1/risk/classify` | Run risk classification |
| `POST /v1/verify/claims` | Run control checks |
| `POST /v1/docs/generate` | Generate Annex IV dossier |
| `POST /v1/evidence/events` | Append event to ledger |
| `GET  /v1/sync/metadata` | Sync metadata with upstream |
| `GET  /health` | Health check |
