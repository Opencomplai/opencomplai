# Evidence

Every compliance check produces evidence objects that can be audited independently of the Opencomplai platform.

## What Opencomplai considers evidence

| Evidence type | Where it is stored | How it is referenced |
|---|---|---|
| The manifest, and the `scan-report.json` and `eval-report.json` sidecars | Local files, in the repository and `--output-dir` | `sha256:` digests in `evidence_hashes[]` of the `ScanStatusArtifact` (local mode) |
| The risk summary | The one-line classification string | `rationale_hash` (SHA-256) in the `ScanStatusArtifact`; the per-rule rationale is in `gaps` and the dossier |
| Ledger events and stored evidence objects | Service mode: PostgreSQL, an append-only log and content-addressed storage in evidence-vault | `event_id` UUIDs; in service mode `evidence_hashes[]` holds event ids |
| Signed local logs | `incident-log.json`, the oversight log, `agent-log.jsonl`: hash-chained, signed files | `opencomplai verify --kind incident-log\|oversight-log\|agent-log`; only counts and a chain flag reach the artifact's `summaries` |

The local logs are separate from the service-mode ledger below: they need no service, and each one is verified
with [`opencomplai verify`](../cli/verify.md).

## Content-addressed storage (CAS)

In service-backed mode (Docker Compose stack), evidence objects are stored in the `evidence-vault` service using a content-addressed model: each object's SHA-256 hash is its storage key. This means evidence objects are immutable — the same hash always refers to the same content.

## The hash-chained ledger

The evidence-vault service maintains an append-only hash-chained event ledger. Each `LedgerEvent` records:

- `event_id` — UUID
- `ts` — timestamp
- `event_type` — e.g. `compliance_check_started`, `compliance_check_completed`
- `payload_hash` — SHA-256 of the event payload
- `prev_hash` — SHA-256 of the previous event (creating the chain)

The ledger chain can be independently verified with `tools/verify-ledger/verify_ledger.py`. It uses only the
Python standard library.

## Verifying the ledger

=== "macOS / Linux"
    ```bash
    python3 tools/verify-ledger/verify_ledger.py \
      --gateway-url http://localhost:8080
    ```

=== "Windows (PowerShell)"
    ```powershell
    python tools\verify-ledger\verify_ledger.py --gateway-url http://localhost:8080
    ```

`--gateway-url` defaults to `$OPENCOMPLAI_GATEWAY_URL`, then `http://localhost:3000`. `--evidence-vault-url`
talks to the vault directly instead of the gateway.

Expected output on a valid chain:

```text
[INFO]  Check 1 — chain integrity at: http://localhost:8080/v1/evidence/verify-chain
[PASS]  Check 1 — chain integrity: valid (no tampering detected)
```

A chain check alone cannot see someone who truncated the ledger and recomputed every later hash. Add
`--dossier dossier.json` to run a second check: the `record_keeping.ledger_root_hash` that `docs generate`
recorded in the dossier must still appear in the chain's history.

| Exit | Meaning |
|---:|---|
| `0` | The chain is valid, and the dossier anchor was found if `--dossier` was given. |
| `1` | The chain is invalid: an event was modified. |
| `2` | The service could not be reached, rate-limited the request, or returned a malformed answer. |
| `3` | The dossier's anchor hash is not in the chain history. |
| `4` | The dossier's anchor is null: anchoring failed when it was generated. |

## In local (non-service) mode

When `OPENCOMPLAI_API_URL` is not set, `compliance-artifact.json` is the sole evidence output. In local mode `evidence_hashes` lists the SHA-256 digests (prefix `sha256:`) of the files the run read or wrote: the manifest, and with `--scan` or `--sample-set` the `scan-report.json` or `eval-report.json` sidecar, plus the canonical scan `report_hash`. Digests are taken over the file text with CRLF folded to LF, so one file hashes the same on Windows and Linux. Only hashes are stored, never file content. In service mode the list holds ledger event ids, as before.

## Scanner signal categories and detectors

Code-corroboration scan evidence (`opencomplai scan`) is tagged with a `SignalCategory`
and produced by a versioned `detector_id`, so evidence stays traceable to the exact
detection logic that produced it:

| Signal category | Detector(s) | Notes |
|---|---|---|
| `AGENT_FRAMEWORK` | `DET_FRAMEWORK_AST_V1` | Opt-in (`--framework-detectors`). AST-level: fires on framework object *construction + invocation* (LangChain, CrewAI, AutoGen, LangGraph), not just a lexical import. See [scan reference](../cli/scan.md#framework-object-detection-framework-detectors). |

Other signal categories (AI SDK usage, ML frameworks, vector/embedding stores, PII
dataflow, biometric, scoring/profiling) are produced by the existing lexical detectors
and are always-on (no opt-in flag).

The twelve signal categories are `ai_sdk`, `ml_framework`, `llm_orchestration`, `inference_endpoint`,
`model_artifact`, `embeddings_vector`, `prompt_agent`, `biometric`, `scoring_profiling`, `pii_dataflow`,
`agent_framework` and `mcp_server`. Each piece of evidence in `scan-report.json` also records its kind
(`dependency`, `lockfile_package`, `import`, `callsite`, `endpoint`, `config_key`, `model_artifact`,
`notebook_cell`, `prompt_template`, `dataflow_hint` or `route_reachability`), its scope (`prod`, `test`, `dev`,
`docs`, `generated`, `vendor` or `unknown`), how reachable it is (`reachable_entrypoint`, `internal_callchain`,
`import_only`, `manifest_only` or `unknown`) and the `detector_id` that produced it. Scope and reachability decide
how much a finding weighs: production code that is reachable counts most, test, docs, generated and vendor code
counts little. See [Scan workflow](scan-workflow.md#scan-corroboration).

Some signal categories are detection-only: `agent_framework`, `mcp_server` and
`pii_dataflow`. A finding in one of them never produces a `MET` gap row on its own;
it reads `UNVERIFIED` ("detected, no compliance verdict") until other evidence
resolves the article.
