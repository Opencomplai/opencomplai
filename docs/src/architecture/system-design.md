# System Design

## Local scan flow

When `OPENCOMPLAI_API_URL` is not set, the entire check runs in-process:

```text
opencomplai check
    │
    1. Read + validate system-manifest.json            SystemManifest
    2. Run the pipeline evaluators                     only with --sample-set
    3. Run the code scan                               only with --scan
    4. assess(input): the four rules against the        RiskResult
       manifest's intended purpose and --change-context
    5. Build the ScanStatusArtifact from the result, then apply, in order: the
       scan gate (--fail-on), the checker verdict, committed acceptance records,
       the exemption gate (--require-exemption-record)
    6. Evaluate the target frameworks                  only with --with-gaps or --gate
       and add gap_report / framework_reports / controls to the artifact
    7. Stamp provenance, then sign                     only with --sign / --sign-if-available
    8. Write compliance-artifact.json (+ scan-report.json, eval-report.json)
    9. Print human or JSON output
   10. sys.exit(exit_code)
```

No database, no Docker, no network. Steps 3 and 6 are opt-in: without `--scan` the code is not
read, and without `--with-gaps` the artifact has no per-article rows. `--scan-mode` (`ci`, `local`,
`airgap`) changes only the exit code: a `degraded_complete` result exits `1` in `ci` and `0` otherwise.

## Service-backed scan flow (10 steps)

When `OPENCOMPLAI_API_URL=http://localhost:8080` is set, the CLI orchestrates services:

```text
Step  1 — emit compliance_check_started event POST /v1/evidence/events
Step  2 — validate manifest               POST /v1/manifests/validate
Step  3 — risk classify                   POST /v1/risk/classify
Step  4 — trap-gate check (substantial modification / profiling)
Step  5 — run controls                    POST /v1/verify/claims
Step  6 — read the verification outcome   returned by step 5 (pending is counted, not polled)
Step  7 — generate Annex IV dossier       POST /v1/docs/generate
Step  8 — finalise ScanStatusArtifact
Step  9 — emit compliance_check_completed POST /v1/evidence/events
Step 10 — sign (if --sign), append artifact to ledger, write compliance-artifact.json, exit
```

The code scan, evaluators and `--with-gaps` rows run in the CLI process in this mode too, then
join the artifact. The CLI does not send an API key, so every call above needs a gateway with
authentication switched off; against a gateway that requires `x-api-key` step 2 gets `401` and the
check ends `validation_fail` with `MANIFEST_INVALID`. See
[Deployment Quickstart](../deployment/quickstart.md#run-a-compliance-check).

## Network topology (Docker Compose)

```text
Host
  │  :8080
  │
  ▼
gateway-api (frontend + internal networks)
  │
  ├── /v1/manifests/*, /v1/risk/*, /v1/verify/*, /v1/hitl/*
  │                   risk-engine    :8001 (internal)
  ├── /v1/evidence/*, /v1/portfolio, /v1/pro/badges/*
  │                   evidence-vault :8002 (internal)
  ├── /v1/docs/*      doc-generator  :8003 (internal)
  ├── /v1/sync/*, /v1/pro/ingest/*
  │                   egress-proxy   :8004 (internal + external)
  │                   (the only application service on the external
  │                    network; /v1/pro/ingest/* is forwarded on to evidence-vault)
  └── /v1/status      probes all four services

postgres :5432  (internal — evidence-vault + risk-engine)
redis    :6379  (internal — risk-engine verification task queue)
```

- **`internal` network**: fully isolated, no outbound internet access.
- **`external` network**: only `egress-proxy` is attached among the application services, so the backend services reach the internet only through it.
- **`frontend` network**: an ordinary bridge that `gateway-api` (whose port is published to the host) shares with Prometheus and Grafana, which publish on loopback by default. These three have outbound access of their own.

## Security properties

| Property | Implementation |
|---|---|
| Egress allowlisting | `EGRESS_ALLOWED_DESTINATIONS` in `.env`; empty = fully air-gapped |
| Signed artifacts | Ed25519 keypair in `~/.opencomplai/`; `--sign` flag on `check` |
| Immutable evidence | Content-addressed storage (SHA-256 keyed) in evidence-vault |
| Tamper detection | hash-chained `LedgerEvent` chain; verifiable with `tools/verify-ledger/` |
| Read-only containers | `gateway-api`, `risk-engine`, `doc-generator` and `egress-proxy` run `read_only: true` with `tmpfs: /tmp`; `evidence-vault` writes the evidence volume and does not |
| Non-root | The five application containers run as UID 1001 |

## CI/CD integration

Commit `system-manifest.json` (created once with `opencomplai init`) and run the check on every
pull request. With the GitHub Action:

```yaml
- uses: Opencomplai/opencomplai-action@v1
  with:
    manifest: system-manifest.json
    strict: "true"
```

`strict: "true"` adds `--with-gaps --scan --fail-on major --require-exemption-record
--sign-if-available` and posts the summary on the pull request. On a high-risk system this
exits `1` until every gap is closed, and `EU_AIA_ART6_PROFILING` never clears in 0.17.0 and 0.18.0, so while
you close gaps you can add `fail-on-error: "false"` to report without failing the job.

In any other CI, run the CLI:

```bash
pip install opencomplai
opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
```

`--scan` runs the code scan and `--with-gaps` adds the per-article gap report; `--scan-mode ci` only
sets the exit-code policy. After a failed check, `opencomplai gaps` lists each article as Met,
Partial or Missing and `opencomplai recommend` gives next steps.

- Exit `0` = pass (merge proceeds).
- Exit `1` = control failure (merge blocked).
- Exit `2` = validation failure (manifest missing or invalid).
- Exit `3` = prohibited practice (Art. 5) found, or the service could not be reached.
- Exit `4` = substantial-modification trap.

See [Exit codes](../cli/exit-codes.md) for the complete table and [GitHub Action](../guides/github-action.md)
for the Action's inputs.

## Observability

In the Docker Compose stack:

- **Prometheus** scrapes `/metrics` from all services.
- **Grafana** provides operator dashboards (default port 3001, loopback only).
- **OpenTelemetry** traces go to the collector once `OTEL_EXPORTER_OTLP_ENDPOINT` is added to a
  service's `environment:` in the compose file. Setting it in `.env` alone does nothing.

See [Observability](../deployment/observability.md).
