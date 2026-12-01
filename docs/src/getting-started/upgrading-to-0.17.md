<!--
DRAFT 0.1 · 27 Nov 2026 · Docs & DevRel
Target path in the enterprise repo: docs/src/getting-started/upgrading-to-0.17.md (mirrors getting-started/upgrading-to-0.9.md).
Deliverable 3 ("migration/schema-bump-0.17.md").
Based on working default D8 (additive change, new fields optional, older manifests stay valid). D8 is not decided yet.
Facts from feat/uk-agentic-pack a62571af: artifacts at schema_version 1.1; 0.16.x exits 2 with "Extra inputs are not permitted".
Every TBD marker is in OPEN-QUESTIONS.md.
-->

# Upgrading to 0.17

Release 0.17.0 adds the beta [UK agentic pack](../frameworks/uk-agentic.md) and new optional fields in the
manifest's agent inventory. Nothing changes for a project that does not use them. Each row below names who is
affected and what to do.

!!! note "Working default, not final"
    This page assumes the manifest change is additive: new fields are optional and every 0.16 manifest stays
    valid in 0.17.0 (provisional: BRIEF working default D8, pending Haytham's decision).

| Change | Who is affected | What to do |
|---|---|---|
| New optional agent fields: `tools[].action_class`, and on each agent `consumer_facing`, `autonomy`, `stop_control`, `disclosures`, `accountability`; `models[].fallback` | Anyone who wants UKA results | Nothing, unless you adopt `UK_AGENTIC`. See [UK agentic manifest fields](../reference/uk-agentic-manifest-fields.md). |
| **A 0.16.x CLI rejects a manifest that uses any of the new UK fields**: it exits 2 with `Extra inputs are not permitted` (the agent models reject unknown keys) | Teams where some machines, CI images or pinned GitHub Action versions still run 0.16 or older, and the manifest is shared | Upgrade every CLI that reads the manifest to 0.17.0 **before** you add the new fields: `pip install --upgrade opencomplai==0.17.0`. Pin the same version in CI. |
| **An attested requirement that names a corroborating check reads Unverified, not Met, when no check ran** (no repository root, no scan report, no evaluation samples). The CLI prints `N attested row(s) read Unverified because no corroborating check ran` when it happens | Anyone who attests requirements next to a check: scores can drop from Met to Unverified on the first 0.17.0 scan, and `check --gate-fail-on unverified` fails those rows. The hosted dashboard shows a one-time notice about it | Run `opencomplai check --scan --with-gaps` from the repository root (or pass `--repo-root`) so the checks can run: the row then reads Met when the check finds the evidence, and Partial when it does not. Nothing to change in the manifest or the attestation. |
| A 0.16 manifest (no new fields) | Everyone | Still valid in 0.17.0. No change. |
| Artifact schema: `schema_version` moves to `1.1` (additive) in the signed `check` artifact and the pushed scan JSON. The manifest has no version key, and none is added | Anyone who validates artifacts or pushed scans with their own tooling | Accept `schema_version` `1.1`. Nothing to change in the manifest. |
| `UK_AGENTIC` registered as a framework (status `beta`) | Anyone listing frameworks or gating on them | Opt in with `--gate UK_AGENTIC` or `gate.frameworks: [UK_AGENTIC]`. The gate adds `UK_AGENTIC` as a target by itself; gates on other frameworks are unchanged. Keep the default `--gate-fail-on missing`. Without a gate, UKA rows never change the exit code. (Provisional until the code lands.) |
| UKA rows in `framework_reports` (shape unchanged); the agents summary gains additive count and boolean fields (for example UKA failure counts, agents with a stop control), no free text (provisional until the code lands) | Self-hosted dashboards and anyone pinning the vendored ingest schema | The dashboard ingest schema is closed. Deploy the dashboard ingest change before pushing scans from a 0.17.0 CLI, as for earlier additive re-pins. <!-- TBD: exact summary field names and deploy order; Python Engineer --> |
| `opencomplai agents report --profile uk` adds a UK section; formats stay `markdown` and `json` (no PDF in 0.17.0). Provisional until the code lands. | Anyone producing the agent one-pager | Optional. |

## Rolling out safely

1. Upgrade the CLI everywhere it runs (developer machines, CI images, the GitHub Action pin) to 0.17.0.
2. Run `opencomplai check` on the unchanged manifest and confirm the result is the same as on 0.16.
3. Add the new fields, agent by agent.
4. Run `opencomplai check --scan --with-gaps --target EU_AI_ACT --target UK_AGENTIC` without a gate and read the UKA rows.
5. When the Missing rows are fixed, turn on the gate (`--gate UK_AGENTIC`).

## Rolling back

Remove the new fields from the manifest (and `UK_AGENTIC` from `gate` and, if you added it, `compliance_targets`), then 0.16.0
reads it again. <!-- TBD: confirm no other 0.17.0 change prevents rollback -->

The full list of changes is in the
[changelog](https://github.com/Opencomplai/opencomplai/blob/main/CHANGELOG.md).
