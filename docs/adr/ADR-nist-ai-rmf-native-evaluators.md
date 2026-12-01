# ADR: NIST AI RMF Native Evaluators

**Status:** Proposed  
**Date:** 2026-12-01  
**Issue:** [#154](https://github.com/Opencomplai/opencomplai/issues/154)  
**Builds on:** [ADR-framework-packs.md](ADR-framework-packs.md) (decisions 4, 9 and the
2026-11 and 2026-11d amendments)

This is a design note. No pack code is written until a maintainer accepts it.

## Context

The `NIST_AI_RMF` pack is a hybrid pack with 72 rows (`packs/NIST_AI_RMF/requirements.json`).
Most rows are a re-projection of EU AI Act evidence through
`data/nist_ai_rmf_subcategories.json` (`crosswalk` sources), an attestation, or a keyword
probe over a document (`artifact` sources). Only five rows have an `evaluator` source, and
each reads one evaluator in `packages/core/src/opencomplai_core/evaluators`:

| Row | Evaluator | Reads |
|---|---|---|
| MEASURE 2.3 | `EVAL_CALIBRATION_V1` | `predictions`, `labels` (opt-in) |
| MEASURE 2.6 | `EVAL_SAFETY_LEXICAL_V1` | `outputs`, `prompts` |
| MEASURE 2.7 | `EVAL_ADVERSARIAL_V1` | `prompts`, `outputs` |
| MEASURE 2.10 | `EVAL_DATA_LEAKAGE_V1` | `outputs`, `declared_output_fields` |
| MEASURE 2.11 | `EVAL_BIAS_FAIRNESS_V1` | `predictions`, `labels`, `protected_attributes` |

The interface is `BaseEvaluator.evaluate(EvalSampleSet) -> EvaluatorResult`; the registry
(`evaluators/registry.py`) runs every evaluator on every `opencomplai eval`, and
`gap_report._evaluator_status` turns the outcome into a row status (pass is Met, warn is
Partial, fail is Missing, skipped is Unverified; a pass on the bundled seed corpus is
capped at Partial). The issue asks for native evaluators for the measures that no EU AI Act
evidence decides, and asks for a maintainer-accepted design before pack code.

Two facts shape the design:

- An evaluator sees only an `EvalSampleSet`. It cannot see the manifest, the scan report
  or files, which is where the evidence for most NIST rows lives. Those rows are already
  served by the other source kinds (`manifest`, `scan`, `artifact`), which gap_report
  composes with worst-status-wins.
- Artifact probes are keyword matches over free-form documents. A deterministic check of
  document structure (a field per risk, a date per entry) is only possible where the
  project defines a machine-readable shape.

## Decision

### 1. Two routes, one interface

Each candidate below takes the route that matches the evidence it reads. Neither route
adds an LLM, a network call or a clock. Output depends only on its inputs.

- **Route E, sample-set evaluators.** A new `BaseEvaluator` subclass, registered in
  `EVALUATOR_REGISTRY`, returning an `EvaluatorResult` with an `evidence_hash`, read by
  an `evaluator` source. The interface is unchanged. Used only where the evidence is
  measurements over samples.
- **Route C, context checks.** A new ref of an existing source kind (`manifest`, or
  `scan` plus `artifact` combined in one function in `manifest_sources.py` or
  `gap_probes.py`), returning an `ArticleGapStatus` like the Art. 14 oversight check.
  Used where the evidence is a manifest block, scan evidence or a file. It is not called
  an evaluator in reports, and it is never given a Met ceiling it cannot earn: a manifest
  declaration reads Partial at most (the rule in `manifest_sources.py`).

The five existing evaluators are route E already and do not change.

### 2. Candidates: thirteen subcategories

Each row below keeps its existing sources. The new source is added next to them, and the
existing worst-status-wins composition applies. Statuses: Met, Partial, Missing,
Unverified, and "no candidate" (the check adds nothing to the row, so a run without the
inputs reads exactly as before).

**Route E (four evaluators).** New optional `EvalSampleSet` fields, all defaulting empty
and omitted from serialised output when unset: `conditions` (name to one label per
sample, like `protected_attributes`), `production_predictions`, `production_labels`,
`reference_distribution` (group to declared population share).

1. **MEASURE 2.5, valid and reliable, limits documented: `EVAL_VALIDITY_V1`.**
   Reads `predictions`, `labels` (binary, 0.5 cut-off, the calibration convention),
   optional `conditions`, and a declared floor `threshold_overrides["validity_min"]`
   (the CLI fills it from the manifest `performance_metrics` accuracy when present).
   Pass: overall accuracy meets the floor and every condition slice with at least 30
   samples is within 0.05 of it. Warn: overall meets it, a slice does not. Fail: overall
   below the floor. Skipped: no labels, or no declared floor (the evaluator never invents
   one). The "limits documented" half is the check in item 7, added as a required
   corroborating source, so the row is Met only when both hold.
2. **MEASURE 2.4, production monitoring: `EVAL_DRIFT_V1`.** Reads `predictions` (the
   reference window) and `production_predictions`. Population stability index over ten
   equal-width bins with fixed smoothing. Pass below 0.10, warn 0.10 to 0.25, fail above
   0.25. Skipped when either window has fewer than 100 scores. It shows that production
   scores are being captured and compared, which is what "monitored in production"
   needs; the monitoring plan stays an `artifact` source on the row.
3. **MEASURE 4.3, performance changes from field data identified and documented:
   `EVAL_FIELD_PERFORMANCE_V1`.** Reads `production_predictions`, `production_labels`
   and the reference `predictions`, `labels`. Records the accuracy delta in `findings`.
   Pass: delta computed and a decline is within 0.02. Warn: a decline beyond 0.02. It
   never returns fail, because the subcategory asks that changes be identified, not that
   there be none (see open question 6). Skipped: no field labels, which is common, so
   the row is Unverified there rather than Missing.
4. **MAP 2.3, scientific integrity and TEVV: data collection and representativeness:
   `EVAL_REPRESENTATIVENESS_V1`.** Reads `conditions`, `protected_attributes` and
   `reference_distribution`. Pass: total variation distance to the declared distribution
   at most 0.10 and every declared group has at least 30 samples. Warn: distance up to
   0.20, or a declared group under 30. Fail: distance above 0.20 or a declared group
   absent. Skipped: no declared distribution (no population is assumed).

**Route C (nine checks).** None needs a new interface.

5. **MEASURE 2.1, test sets, metrics and tools documented: `tevv_record`.** Reads the
   `EvalReport` (set id, `eval_set_version`, `threshold_policy_hash`, which evaluators
   ran), the `evaluation_evidence` probe hit and the manifest `performance_metrics`
   names. Met: a non-seed run with at least one evaluator not skipped, the evaluation
   document found, and every declared metric name in its text. Partial: some of these.
   Missing: none.
6. **MEASURE 1.2, appropriateness of metrics assessed: `metrics_rationale`.** Reads the
   manifest `metrics_appropriateness_rationale` and `performance_metrics`. Partial at
   most: a rationale that names every declared metric. No candidate when the field is
   unset, so an attestation still decides the row.
7. **MAP 2.2, knowledge limits documented: `limits_documented`.** Reads the manifest
   `known_limitations` and the `model_card` probe. Met: both present. Partial: one. No
   candidate when neither is declared.
8. **MAP 3.5, human oversight processes defined and documented:** the existing manifest
   ref `human_oversight_declaration`, unchanged (Partial at most; Met only with complete
   review records, as for Art. 14). The only change is one line in `requirements.json`.
9. **MANAGE 2.4, mechanisms to supersede, disengage or deactivate: `deactivation_path`.**
   Reads the manifest `human_oversight` block. Partial: a role with `can_intervene` and
   a declared escalation path. Missing: a block is declared and no role can intervene.
   No candidate when there is no block. Met is out of reach until a recorded disengage
   event exists (open question 8).
10. **MAP 4.1, third-party legal and IP risk approaches: `vendor_coverage`.** Reads scan
    evidence of categories `ai_sdk`, `inference_endpoint`, `llm_orchestration` and
    `model_artifact` in `prod` or `unknown` scope (`EvidenceItem.token_label`), and the
    `vendor_register` file. Met: every distinct label appears in the register. Partial:
    some do. Missing: none do. Unverified: labels are redacted. No candidate: nothing
    detected.
11. **MANAGE 3.1, third-party risks monitored, controls applied: `vendor_coverage`.**
    The same check as item 10. "Regularly monitored" cannot be shown, so the row stays
    attestation-led and this check is `corroborating` (an attested row reads Met only if
    the register covers what the scan found, otherwise Partial).
12. **MAP 4.2, internal risk controls for third-party components: `pin_coverage`.**
    Reads scan evidence of `model_artifact` and `ai_sdk` and the files the
    `ai_supply_chain_pins` probe matches. Met: every detected label occurs in a file
    whose content passes the pin marker (hash, SBOM header or pinned hub revision).
    Partial: some do. Missing: none. No candidate: nothing detected.
13. **MANAGE 3.2, pre-trained models monitored: `pin_coverage`.** The same check as item
    12, corroborating on the attestation, for the same reason as item 11.

Items 6 to 9 read only manifest declarations and add the least evidence; if the
maintainer prefers a smaller first slice they can be deferred without affecting the rest
(open question 1). Item 7 is needed by item 1.

### 3. Rejected: only an attestation or a human can decide

These stay attested (or on their current probe) and are not given a native check:

- **GOVERN 1.1 to 1.7, 2.1 to 2.3, 3.1, 4.1, 4.2, 5.1, 5.2.** Policies, roles, training,
  leadership responsibility and a diverse team. A file proves a document exists, not
  that anyone follows it. Inferring a team's diversity from data would also be unsafe
  and is not attempted.
- **MAP 1.2 to 1.5, 3.1, 3.2, 3.4, 5.2.** Mission, business value, risk tolerance,
  benefits and costs: judgements that cannot be recomputed.
- **MEASURE 1.3, 2.2, 2.12, 2.13, 3.2, 3.3, 4.1, 4.2.** Independence of assessors,
  human-subject protection, environmental impact, whether a metric is effective, and
  consultation with domain experts are facts about people and process. MEASURE 2.2 has a
  representativeness half that `EVAL_REPRESENTATIVENESS_V1` could corroborate later.
- **MEASURE 2.8, 2.9.** Transparency risk and explanation quality. A keyword probe over
  the model card is the most a deterministic check can do, and it already exists.
- **MANAGE 1.1, 2.1, 2.2, 2.3, 4.1, 4.2.** A go or no-go decision, non-AI alternatives and
  sustaining value are decisions, not outputs.

### 4. Deferred: needs a defined structure first

- **MEASURE 3.1, MANAGE 1.2, 1.3, 1.4, MAP 5.1** (prioritised, treated, residual and
  likelihood-and-magnitude risks) could be checked field by field, but the
  `risk_register` probe is a keyword match over free text. They wait for a separate ADR
  that defines an optional machine-readable register; unstructured files would then read
  Unverified, never Missing.
- **MANAGE 4.3** (incidents tracked and communicated) could verify the signed incident
  log chain and a notified-at date per entry, and is a good fit for route C, but the
  incident log entry shape has to be settled first.
- **GOVERN 4.3** (testing practices) is covered in part by the evaluations themselves and
  by the `ci_test_workflow` probe.

### 5. Behaviour rules for every new check

- **Deterministic and inspectable.** No randomness, clock or network. Thresholds are
  constants in the module, overridable through `threshold_overrides`, and printed in
  `findings` with the measured value. `evidence_hash` follows `evaluator_evidence_hash`
  (no raw samples).
- **Nothing is invented.** A missing input is Skipped (route E) or no candidate
  (route C). A declared floor or population is never replaced by a default.
- **Seed corpus never makes a row Met.** The existing cap in `_evaluator_status` applies
  to the new evaluators unchanged.
- **No regression for existing runs.** A new evaluator skipped for an absent input must
  not add an Unverified candidate to a row that today reads Met from other evidence.
  `_evaluator_status` ignores a skipped result whose `skip_reason` ends in
  `_not_supplied` for the new ids only; existing evaluators keep their behaviour.
- **Honest labels.** Route E rows carry `ConfidenceLabel.MEASURED`, route C declaration
  rows `NOT_ASSESSED` or `HEURISTIC_ESTIMATE` as the existing manifest and scan sources do.

### 6. How results map to the pack rows

Rows keep their ids. `requirements.json` gains one source per row:
`{"kind": "evaluator", "ref": "EVAL_VALIDITY_V1"}` for route E, and
`{"kind": "manifest", "ref": "<check>"}` or the existing `scan` / `artifact` refs for
route C. Where a row already has an attestation and the evidence cannot show the
"monitored" or "regularly" half (items 11 and 13), the source takes
`"role": "corroborating"`; elsewhere it decides, like MEASURE 2.6 and 2.7. Each changed
row sets `needs_founder_review: true` and keeps `confidence: low` and
`evidence_class: machine`. `data_version` changes, so decision 9 applies: the NIST golden
snapshots regenerate once, in the same commit as the data change, with a reviewed diff.
The EU snapshots must not change.

### 7. Test plan

- **Unit, per evaluator,** in the style of `tests/test_evaluators_calibration.py`: pass,
  warn, fail, skipped, both sides of each threshold, a mismatched-length input raising
  `ValueError` through `validate_eval_sample_set`, and sample-order invariance.
- **Goldens.** A fixture of fixed sample sets with the expected outcome, score, findings
  and `evidence_hash` for each evaluator, regenerated by a script and diffed in review,
  as `tests/fixtures/checker_golden_vectors_shared.json` is. A rerun must be identical.
- **Route C,** one fixture manifest or repo per branch (the `empty`, `scaffolded` and
  `evidenced` fixtures under `tests/fixtures/packs/NIST_AI_RMF` extend naturally), plus a
  redacted-label case for `vendor_coverage` and `pin_coverage`.
- **Pack consistency.** A test that every `evaluator` ref in `requirements.json` exists
  in `EVALUATOR_REGISTRY`, that every new route C ref is known to its source module, and
  that the five existing evaluator rows are unchanged.
- **Non-regression.** A run with no new inputs must produce the same NIST report as
  before for every row (the rule in section 5), checked against the current goldens
  before they are regenerated.
- **End to end.** `opencomplai eval` on a sample set with the new fields, then
  `check --target NIST_AI_RMF`, asserting the row statuses and that `gate` fails and
  passes as decision 10 of the framework-packs ADR describes.

### 8. Rollout

One minor release, in four commits so each can be reviewed alone: (1) the additive
`EvalSampleSet` fields, `EvaluatorCategory` members and `EVAL_SET_VERSION` change, with
the schema update; (2) the four evaluators with their unit tests and goldens; (3) the
route C checks with fixtures; (4) the `requirements.json` rows, regenerated pack goldens,
and the docs (`docs/src/frameworks/index.md` row counts, the NIST concept page, the
CHANGELOG). Every new or changed row stays flagged `needs_founder_review: true` and the
docs say it is the project's own deterministic check, not a NIST method, until the
external mapping review (`tools/packs/read_verdicts.py`) returns verdicts for these rows;
only then are the flags cleared and the confidence raised, row by row.

## Consequences

- Thirteen of 72 rows gain a check that runs on evidence, not only on a statement. Rows
  decided by a manifest declaration alone (items 6, 8, 9) read Partial at most.
- The sample-set contract grows by four optional fields. Existing sample sets, CLI JSON
  and signed artifacts are byte-identical until a customer supplies them.
- More evaluators in `EVALUATOR_REGISTRY` change `evaluators_run` and
  `evaluators_skipped` counts and the `eval_set_version`, which feeds `eval_run_id`.
  That is a visible change to `eval` output and needs a changelog line.
- Thresholds (PSI 0.10 and 0.25, total variation 0.10 and 0.20, slice size 30, accuracy
  slack 0.05) are widely used conventions, not NIST text. They are overridable and
  documented as defaults.
- Nothing here changes what NIST AI RMF means; it narrows how much of the pack reads
  Unverified until a person attests.

## Open questions for the maintainer

1. **Scope.** Accept all thirteen, or ship items 1 to 5 and 7 first (the four evaluators
   plus the two checks that read files and reports) and defer the rest to a second minor?
2. **Skipped handling.** Is ignoring a skipped result with a `_not_supplied` reason, for
   the new ids only, acceptable? The alternative is Unverified, which would lower rows
   that read Met today for every user who has no field data.
3. **Where declared floors and populations come from.** Fill `threshold_overrides` from
   the manifest in the CLI (no model change), or add them to `EvalSampleSet` and the
   manifest schema?
4. **Corroborating kinds.** `_CORROBORATING_KINDS` is `artifact`, `evaluator`, `scan`.
   Items 11 and 13 want `manifest`-style checks to corroborate an attestation too. Widen
   the set, or keep these two as ordinary worst-wins sources?
5. **Schema and version.** Is a new `EvaluatorCategory` member per evaluator acceptable
   (the scan-status schema enumerates them), and should `EVAL_SET_VERSION` go to 1.1.0
   given that changes `eval_run_id`?
6. **MEASURE 4.3 semantics.** Should a decline beyond tolerance lower the row (Partial,
   as proposed) or leave it Met because the subcategory only asks for identification?
7. **Scope filter on scan evidence.** Count `prod` and `unknown` only, as proposed, or
   also `dev`? Counting `test`, `docs`, `generated` and `vendor` would flag every
   example script.
8. **Disengage evidence.** Should a signed oversight-log event for a recorded
   deactivation or override (a new event beside `action_reviewed`) be added so MANAGE 2.4
   can read Met, or is Partial the ceiling for now?
9. **Structured risk register.** Open a separate ADR for an optional machine-readable
   register to unlock the five deferred rows?
10. **Names.** `EVAL_<NAME>_V1` ids as proposed, and the route C ref names, are open to
    change before code lands; once released they are part of signed artifacts.
