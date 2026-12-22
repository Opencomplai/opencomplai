# FAQ

## General

### What is Opencomplai?

Opencomplai is an open-source AI compliance toolkit for AI engineering teams, built around the EU AI Act. It classifies risk, generates evidence, and gates CI/CD pipelines — not a document processing or upload platform.

### Which version of the EU AI Act does Opencomplai implement?

The rule engine implements the EU AI Act as published in the Official Journal of the EU (2024). The compliance target is `EU_AI_ACT` (default), producing a computed pass/gap verdict per article. `NIST_AI_RMF` is a hybrid pack, evaluated with its mapping pending external review — `opencomplai gaps --target NIST_AI_RMF` re-projects that same EU AI Act evidence into a per-subcategory NIST AI RMF 1.0 verdict via the EU AI Act articles each subcategory lists in `data/nist_ai_rmf_subcategories.json`, and some rows add a source of their own (attestations cover the subcategories that evidence does not reach: 19 from 0.16.0, 15 until then), citing the EU AI Act article each subcategory verdict was re-projected from (thirteen also have a native check; see [NIST AI RMF](../concepts/nist-ai-rmf.md)). ISO/IEC 42001:2023 is a native pack, attestation-led, with its mapping pending external review: `opencomplai gaps --target ISO_IEC_42001` (or `ISO_IEC_42001` in `compliance_targets`) reports one row per clause and Annex A control, and every row reads Unverified until you record a provider attestation under `framework_inputs` (47 of 65 also look for a matching document or evaluator output). Nothing here certifies ISO/IEC 42001 conformity. ISO/IEC 27090:2026, guidance on security threats to AI systems, is a native attestation-led pack too (`--target ISO_IEC_27090`, see [ISO/IEC 27090](../concepts/iso-27090.md)). So are eleven more: ISO/IEC 27001, SOC 2, NIS2, DORA, EBA, EIOPA, GDPR, the Cyber Resilience Act, ETSI EN 304 223, ISO/IEC 42005 and ISO/IEC 23894 (see [More framework packs](../frameworks/more-packs.md)); none of them is an audit, a certification or a legal assessment. From 0.18.0 there are also eight beta packs, all pending legal review: the OWASP Top 10 for LLM Applications and for Agentic Applications, Colorado ADMT, NYC Local Law 144, the California ADMT regulations, ISO/IEC 27701, California CCPA and the UK FCA AI control library (see [Frameworks](../frameworks/index.md)). The same crosswalk still cites an ISO/IEC 42001 clause per EU AI Act article in the "Mapped" column of `opencomplai gaps`; that citation is a reference, not a verdict. To assess several frameworks side by side, see [Frameworks](../frameworks/index.md).

### Is Opencomplai a legal compliance guarantee?

No. Opencomplai automates the technical checks in the EU AI Act obligations but does not constitute legal advice or a formal conformity assessment. Engage a qualified Notified Body for formal certification of high-risk systems.

---

## Installation

### Can I install without Docker?

Yes. The CLI and SDK work in fully local mode:

=== "macOS / Linux"
    ```bash
    pip install opencomplai
    opencomplai init --system-id my-system --intended-purpose "..."
    opencomplai check  # uses local rule engine, no Docker needed
    ```

=== "Windows (PowerShell)"
    ```powershell
    pip install opencomplai
    opencomplai init --system-id my-system --intended-purpose "..."
    opencomplai check  # uses local rule engine, no Docker needed
    ```

Docker is only required to run the full service stack (gateway API, evidence vault, doc generator).

### Is the package published to PyPI?

Yes. All packages are published on PyPI. The current version is on each package's PyPI page and in the [changelog](https://github.com/Opencomplai/opencomplai/blob/main/CHANGELOG.md):

- [opencomplai](https://pypi.org/project/opencomplai/) — `pip install opencomplai` (recommended)
- [opencomplai-core](https://pypi.org/project/opencomplai-core/)
- [opencomplai-cli](https://pypi.org/project/opencomplai-cli/)
- [opencomplai-ai](https://pypi.org/project/opencomplai-ai/)

See the [installation guide](../getting-started/installation.md#published-packages) for details.

If `pip install opencomplai` fails (network, air-gapped environment, or development), install from source:

=== "macOS / Linux"
    ```bash
    git clone https://github.com/Opencomplai/opencomplai
    cd opencomplai
    pip install -e packages/core -e packages/cli -e packages/sdk-python
    ```

=== "Windows (PowerShell)"
    ```powershell
    git clone https://github.com/Opencomplai/opencomplai
    cd opencomplai
    pip install -e packages/core -e packages/cli -e packages/sdk-python
    ```

### What Python version is required?

Python 3.11 or newer.

---

## CLI

### What does `opencomplai init` actually create?

Two things:

1. **`~/.opencomplai/`** — created on first run, contains an Ed25519 signing keypair (`signing.key`, `signing.pub`) and `config.yaml` (install_id, gateway_url).
2. **`system-manifest.json`** (or the path from `--output`) — a `SystemManifest` JSON describing your AI system.

### Do I need to run `init` every time?

No. Run `init` once per system. Subsequent `check` runs read the existing manifest. If the manifest already exists and you run `init` again, it overwrites the manifest but does not regenerate the signing keypair.

### How do I check without Docker Compose?

Don't set `OPENCOMPLAI_API_URL`. The CLI falls back to the local rule engine automatically:

=== "macOS / Linux"
    ```bash
    opencomplai check   # local mode, no network needed
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check   # local mode, no network needed
    ```

### What is `compliance-artifact.json`?

The `ScanStatusArtifact` written to the current directory after every `check` run. This is the machine-readable CI gate artifact. It contains `install_id`, `system_id`, `commit_ref`, `result`, `failed_controls`, `evidence_hashes`, `rationale_hash`, `duration_ms`, and a signature only when it was signed. With `--with-gaps` it also carries the per-article `gap_report`, and with `--scan` the `scan_summary`; both are `null` otherwise. Consume it in CI to gate on `result`.

### How do I sign in CI without a key file?

Set `SIGNING_KEY_PRIVATE` to the base64-encoded PEM from your CI secret store and run `opencomplai check --sign`. For runs with no key, use `--sign-if-available`: it warns and writes an unsigned artifact, where `--sign` would exit 2.

### How do I gate a CI pipeline on the result?

The recommended way is the [GitHub Action](../guides/github-action.md):

```yaml
- uses: Opencomplai/opencomplai-action@v1
  with:
    manifest: system-manifest.json
    strict: "true"
```

`strict: "true"` adds `--with-gaps --scan --fail-on major --require-exemption-record --sign-if-available`
and posts the summary on the pull request. For a softer gate use `with-gaps: "true"` and `args: --scan`.
On a high-risk system this exits `1` until every gap is closed, and `EU_AIA_ART6_PROFILING` never
clears in 0.17.0 and 0.18.0, so while you close gaps you can add `fail-on-error: "false"` to report without
failing the job.

In any other CI, run the CLI and let the exit code be the gate:

=== "macOS / Linux"
    ```bash
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    # 0 = pass, 1 = control_fail, 2 = validation_fail, 3 = policy_block, 4 = trap_detected
    ```

=== "Windows (PowerShell)"
    ```powershell
    opencomplai check --manifest system-manifest.json --scan --with-gaps --scan-mode ci
    # 0 = pass, 1 = control_fail, 2 = validation_fail, 3 = policy_block, 4 = trap_detected
    ```

Any non-zero exit code will fail the CI step. `--scan` runs the code scan, `--with-gaps` adds the
per-article gap report to `compliance-artifact.json`, and `--scan-mode ci` only sets the exit-code
policy (in `ci`, a degraded result exits `1`); it never runs the scan. See
[CI integration](../guides/ci-integration.md).

### Why does my failed check show only two control IDs and no details?

Because it ran without `--scan` and `--with-gaps`, so `gap_report` and `scan_summary` are `null`.
Add both flags and run `opencomplai gaps` and `opencomplai recommend`. See
[My check failed but shows no details](common-issues.md#my-check-failed-but-shows-no-details-gap_report-is-null).

---

## Risk classification

### My system shows `control_fail` but I think it should pass. What do I do?

1. Run `opencomplai check --scan --with-gaps --output json` and inspect `failed_controls` and `gap_report`.
2. Read the reason for each failed rule: `opencomplai risk classify --system-id <id> --intended-purpose "<purpose>" -o json` prints each rule result with its `rationale` (including the words that matched), and `opencomplai gaps` gives one row per article with its `rationale`.
3. If the declared `intended_purpose` is wrong, fix it in `system-manifest.json`. If it is right, the failure is a true finding: close the gaps (see [Fix a failed check](../guides/fix-a-failed-check.md)). `EU_AIA_ART6_HIGH_RISK` means the manifest describes an Annex III high-risk system, so the high-risk obligations apply. `EU_AIA_ART6_PROFILING` means profiling of people, so the Art. 6(3) derogation cannot apply.

### What is `high_risk_presumption`?

`--high-risk-presumption` in `opencomplai init` records in the manifest that you presume the system is high risk while you await a formal Annex III determination. It makes `opencomplai docs generate` hold the dossier to the high-risk completeness gate (Annex IV Section 2 and 3 content), and `init` warns if that content is missing. `check` still classifies from `intended_purpose`, so the flag alone does not make `check` fail.

### What triggers `TRAP_DETECTED`?

`check --change-context` with `model_retrain`, `purpose_change` or `capability_extension` trips the Article 25 rule (`EU_AIA_ART25_MODIFICATION_TRAP`), exits `4` and halts the system for review. Without the flag the trap does not fire in a local check. See [Handle a modification halt](../guides/handle-a-modification-halt.md).

---

## Docker Compose stack

### Which services are included in the stack?

| Service | Port | Purpose |
|---|---|---|
| `gateway-api` | 8080 (default) | Main API entry point |
| `risk-engine` | internal | Risk classification and rule evaluation |
| `evidence-vault` | internal | Append-only hash-chained ledger + CAS |
| `doc-generator` | internal | Annex IV dossier generation |
| `egress-proxy` | internal | Outbound allowlist enforcement |
| `postgres` | internal | Persistent store |
| `redis` | internal | Task queues |
| `prometheus` | 9090 | Metrics scraping |
| `grafana` | 3000/3001 | Dashboards |

### How do I reset the database?

=== "macOS / Linux"
    ```bash
    docker compose -f infra/compose/docker-compose.yml down -v
    # -v removes named volumes including the PostgreSQL data volume
    docker compose -f infra/compose/docker-compose.yml up -d
    ```

=== "Windows (PowerShell)"
    ```powershell
    docker compose -f infra/compose/docker-compose.yml down -v
    # -v removes named volumes including the PostgreSQL data volume
    docker compose -f infra/compose/docker-compose.yml up -d
    ```

---

## Security

### Does Opencomplai send any data externally?

In local mode (no `OPENCOMPLAI_API_URL`): no network calls are made, unless you opt in to fetching an attestation bundle with `--attestations-remote` or `attestations: {source: remote}` in `opencomplai.yaml`, or run `opencomplai attestations pull`. In Docker Compose mode with `EGRESS_ALLOWED_DESTINATIONS=` (the default): all outbound egress is blocked by the egress-proxy. Data only leaves the Docker network if you explicitly set `EGRESS_ALLOWED_DESTINATIONS` to a dashboard endpoint. The CLI itself uploads only when you run `opencomplai push`.

### What data does the dashboard sync?

Only fields on the `ALLOWED_FIELDS` allowlist: metadata identifiers, result codes, control counts, timing, and hashes. No model weights, training data, raw evidence, or PII ever leave the egress proxy.
