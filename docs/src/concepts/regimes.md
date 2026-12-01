# Regimes

Opencomplai treats the regimes it knows about in three different ways, and the difference matters more than
the name. A regime can be evaluated natively, evaluated in part from evidence gathered for another regime (hybrid), or only
cited. None of these is a legal determination or a certification.

## The table

| Regime | Key | Status | How it is produced | Confidence |
|---|---|---|---|---|
| EU AI Act | `EU_AI_ACT` | Evaluated | Natively, per article, from rules, obligations, the code scan, evaluators and documentation probes. Always gates [`check`](../cli/check.md). | Per row, as the row states it. |
| NIST AI RMF 1.0 | `NIST_AI_RMF` | Evaluated, mapping pending external review; hybrid, per subcategory | Mostly re-projected from the EU AI Act articles each subcategory lists, plus rows with their own sources: an attestation, a supporting file probe, or an existing evaluator; 56 of the 72 rows are checked from evidence. No NIST scanner exists; from 0.16.0 the 19 subcategories (15 until then) with no EU AI Act evidence behind them stay Unverified until attested. | `low` or `medium` per mapped article, never raised when re-projected. Rows not yet confirmed by the external reviewer are flagged for review. |
| ISO/IEC 42001:2023 | `ISO_IEC_42001` | Evaluated, mapping pending external review; native pack | Native rows per clause and Annex A control. Every row takes a provider attestation that reads Unverified until one is recorded under `framework_inputs`; 47 of the 65 (39 in 0.17.0) also look for a matching document or evaluator output, and the worse of the two wins, so an attested row with none reads Partial. | `low`, rows not yet confirmed by the external reviewer are flagged for review. |
| ISO/IEC 27090:2026 | `ISO_IEC_27090` | Native pack, attestation-led guidance | Native rows per guidance clause on AI security threats. Every row is a provider attestation; seven rows also take an output evaluator (three of their own, four as corroboration), which can overrule the attestation when an eval is supplied, and twenty look for supporting evidence in the repository, which never lowers a row, never makes one Met and leaves an unattested row Unverified while naming the file. Guidance, not a certification. | `low`, rows not yet confirmed by the external reviewer are flagged for review. |
| ISO/IEC 27001, SOC 2, NIS2, DORA, EBA, EIOPA, GDPR, CRA, ETSI EN 304 223, ISO/IEC 42005, ISO/IEC 23894 | see [More framework packs](../frameworks/more-packs.md) | Native packs, evaluated, mapping pending external review | Native rows per requirement, each a provider attestation that reads Unverified until recorded; many also look for evidence in the repository (the share is on each pack page). No audit, certification or legal assessment. | `low`, every row flagged for review. |
| UK agentic (beta) | `UK_AGENTIC` | Native pack, beta | Eight checks (UKA-01 to UKA-08) on the agents declared in the manifest's `agent_inventory`, from what the manifest and repository declare. It can gate `check` (`--gate UK_AGENTIC`), and gating adds it as a target. Declared, not verified. See [UK agentic](../frameworks/uk-agentic.md). | Wording is draft and pending legal review. |
| OWASP Top 10 for LLM Applications, OWASP Top 10 for Agentic Applications, Colorado ADMT, NYC Local Law 144, California ADMT regulations, ISO/IEC 27701, California CCPA, UK FCA AI controls (new in 0.18.0) | `OWASP_LLM_TOP10`, `OWASP_AGENTIC_TOP10`, `US_COLORADO_ADMT`, `US_NYC_LL144`, `US_CCPA_ADMT`, `ISO_27701`, `US_CCPA`, `UK_FCA_AI_CONTROLS`; see [Frameworks](../frameworks/index.md) | Native packs, beta | Native rows per requirement; each reads Unverified until you attest it, and many also look for evidence in the repository (the share is in the [Frameworks](../frameworks/index.md) table). Wording is draft and pending legal review. | `low`, every row flagged for review. |
| DORA and EBA citations | via `--map-to` | Mapped only | A citation per EU AI Act article, added by `gaps --map-to DORA` or `--map-to EBA`. No status is computed. | `low`, flagged for review. |

The wording is shared with [Frameworks](../frameworks/index.md), which is the page to read for targeting,
exclusions, attestations and gating. The keys in the table are the only ones `--target` and
`compliance_targets` accept; any other key exits `2`. The `ComplianceTarget` value that the dossier schema
embeds is unchanged by any of the attestation-led packs or the mapped-only citations.

## Evaluated

The EU AI Act is the one regime with a deterministic verdict per article. Its report is always computed,
because the hybrid regime is built largely from its evidence. See [Rules](rules.md),
[Evidence](evidence.md) and [Evaluators](evaluators.md).

## Hybrid

NIST AI RMF is a hybrid pack (`pack.json` kind `hybrid`, status evaluated, mapping pending external review): most rows re-state what the EU AI Act
evidence already shows, and some add their own source (an attestation, a supporting file probe such as the
AI RMF profile, or an existing evaluator). It adds no scanner of its own, and a gate on it fails on the same
underlying gaps. See [NIST AI RMF](nist-ai-rmf.md).

## Native, attestation-led

ISO/IEC 42001 rows, and the rows of every other native pack after the EU AI Act, are mostly statements by
you that a requirement is met. The tool records an attestation verbatim and does not check it; the row then
reads Met with the source `attestation` and the confidence label `attested`. Nothing here certifies
conformity with any standard or regulation. Titles of copyrighted standards are headings only, never their
text.

## Mapped only

A mapped-only regime is a pointer from an EU AI Act article to the part of another text that covers similar
subject matter. It has no verdict, no probe, no control and no exit code, and the output without
`--map-to` is byte-identical to before. The identifiers were written from general knowledge and are not
checked against the primary texts. The rows and the exact review flags are on
[Mapped-only regimes](mapped-regimes.md); they are not repeated here.

## Where the data lives

Each regime keeps its data in its own file, with `source`, `confidence` and `needs_founder_review` on every
entry. The mapped-only citations are kept apart from the NIST and ISO crosswalk, so adding a citation never
changes the data version of a framework that produces verdicts. See
[Rule-set versioning](rule-set-versioning.md) for what a data version is.
