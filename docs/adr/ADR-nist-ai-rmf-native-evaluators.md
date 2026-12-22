# ADR: NIST AI RMF Native Evaluators

**Status:** Accepted (2026-12-14)  
**Date:** 2026-12-01, accepted 2026-12-14  
**Issue:** [#154](https://github.com/Opencomplai/opencomplai/issues/154)  
**Builds on:** [ADR-framework-packs.md](ADR-framework-packs.md) (decisions 4, 9 and the
2026-11 and 2026-11d amendments)

The maintainer accepted this note on 2026-12-14: all thirteen subcategories in one minor
release, with the proposals below as the answers to the open questions. The answers are
recorded under each question. Where the code had to settle something the note left open,
"Implementation notes" at the end says what it does.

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
Partial, fail is Missing, skipped is Unverified; a pass on the bundled seed corpus was
capped at Partial when this was written). The issue asks for native evaluators for the measures that no EU AI Act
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
  that hold a manifest declaration alone (items 6, 8, 9) are not decided by it.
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

## Open questions and the answers (2026-12-14)

1. **Scope.** Accept all thirteen, or ship items 1 to 5 and 7 first (the four evaluators
   plus the two checks that read files and reports) and defer the rest to a second minor?

   **Answer:** all thirteen, in one minor release.

2. **Skipped handling.** Is ignoring a skipped result with a `_not_supplied` reason, for
   the new ids only, acceptable? The alternative is Unverified, which would lower rows
   that read Met today for every user who has no field data.

   **Answer:** accepted. A skip reason that ends in `_not_supplied` adds nothing to the row.
   Only the four new evaluators use that suffix, so the rule needs no list of ids.

3. **Where declared floors and populations come from.** Fill `threshold_overrides` from
   the manifest in the CLI (no model change), or add them to `EvalSampleSet` and the
   manifest schema?

   **Answer:** no manifest schema change. The CLI fills the floor (`validity_min`) from the
   manifest `performance_metrics` accuracy. The declared population is the sample-set field
   `reference_distribution`, as section 2 proposes.

4. **Corroborating kinds.** `_CORROBORATING_KINDS` is `artifact`, `evaluator`, `scan`.
   Items 11 and 13 want `manifest`-style checks to corroborate an attestation too. Widen
   the set, or keep these two as ordinary worst-wins sources?

   **Answer:** widen the role to `manifest`, and never let a declaration raise a row to Met by
   itself. A `manifest` check that holds leaves a Met row Met and takes an undecided row to
   Partial at most. A check that does not hold takes a Met row to Partial, and otherwise the
   worst status wins. A check with nothing to read changes nothing.

   **Narrowed the same day:** Partial fails a gate set to `partial`, also for a user who changed nothing. So no
   `manifest` check on a pack takes a row to Partial: see "The rule for unchanged inputs" below.

5. **Schema and version.** Is a new `EvaluatorCategory` member per evaluator acceptable
   (the scan-status schema enumerates them), and should `EVAL_SET_VERSION` go to 1.1.0
   given that changes `eval_run_id`?

   **Answer:** one member per evaluator, and `EVAL_SET_VERSION` is 1.1.0. The generated schemas
   do not list the categories, so no schema file changed.

6. **MEASURE 4.3 semantics.** Should a decline beyond tolerance lower the row (Partial,
   as proposed) or leave it Met because the subcategory only asks for identification?

   **Answer:** Partial, as proposed.

7. **Scope filter on scan evidence.** Count `prod` and `unknown` only, as proposed, or
   also `dev`? Counting `test`, `docs`, `generated` and `vendor` would flag every
   example script.

   **Answer:** `prod` and `unknown` only, as proposed.

8. **Disengage evidence.** Should a signed oversight-log event for a recorded
   deactivation or override (a new event beside `action_reviewed`) be added so MANAGE 2.4
   can read Met, or is Partial the ceiling for now?

   **Answer:** Partial stays the ceiling. No new log event is added.

9. **Structured risk register.** Open a separate ADR for an optional machine-readable
   register to unlock the five deferred rows?

   **Answer:** a separate, later note. Nothing for it is built here.

10. **Names.** `EVAL_<NAME>_V1` ids as proposed, and the route C ref names, are open to
    change before code lands; once released they are part of signed artifacts.

    **Answer:** the names as proposed.

## Implementation notes

What the code does where this note was open or turned out not to fit. These notes win over the sections above.

- **The rule for unchanged inputs.** A user who changes nothing (same manifest, sample set, repository and
  command) must never go from exit 0 to a failure, at any gate level. Every `manifest` source of a pack therefore
  supports a row and never decides it (`_apply_manifest_check`), whatever status the sections above give it. An undecided
  row stays Unverified and its rationale says what was found. A Met row stays Met with a declaration, and reads
  Unverified when a check cannot confirm it. Partial and Missing rows do not move. An Unverified NIST AI RMF row
  fails no gate level. `tools/packs/compare_exit_codes.py` runs the CLI of two versions over old-style inputs and
  lists every new failure; `test_old_inputs_start_no_failure` keeps a small form of it.
- **No exception for item 9.** A manifest in which every role says `"can_intervene": false` reads Unverified on
  MANAGE 2.4, not Missing, and the rationale says what is declared. Old manifests may hold that value, and
  `validate-manifest -o json` writes it for a role that left the field out. A role that leaves it out is unknown:
  the model's default of false is not an answer. No context check reads Missing.
- **Where the floor comes from (item 1, question 3).** The manifest accuracy is what the provider states about the
  system, not a limit for a run, and a small sample can fall below it by chance. The CLI passes it on as
  `validity_declared`, not `validity_min`. Below it the evaluator warns and the row reads Unverified. Only a
  `validity_min` in the sample set fails.
- **One statement of what was measured.** Each evaluator result lists its `metrics`, and for each one either nothing or
  the reason why it was not measured on the user's own data under a stated rule: the cut-off was assumed, the values
  cannot be read, fewer than two groups can be compared, or the data ships with the tool. The score, the dossier, the
  overall outcome, `tevv_record` and the gap row read that statement and derive nothing again. A result with an
  unmeasured metric gives no score and no Met, and the rationale repeats the reason. A failure or a warning on the
  user's data stays. A report of an older version has no statement: its bias and calibration results count as not measured.
- **One guarantee for unchanged inputs.** Each new evaluator names the input that asks for it (`_opt_in`:
  `validity_min`, `production_predictions`, `production_labels`, `reference_distribution`). Without that input its result
  is `advisory`: the base class turns a fail into a warn, and the gap report reads Unverified at worst. So no list of
  exceptions is needed.
- **Names that were taken.** A sample set may have held one of the new names before it meant anything. A value that cannot
  be used is ignored with a warning. A well-formed one counts as opting in.
- **The cut-off (items 1 and 3, and bias).** The 0.5 cut-off is the override `positive_cut_off`. With the fixed value a
  perfect model that decides at a lower score measured 50% accuracy, and a collapsed or unfair one measured as perfect. So
  0.5 is an assumption unless the set states it or the predictions are decisions: 0 and 1, -1 and 1, or two
  values with one at or below 0 and the other at or above 1. The manifest accuracy alone is not compared at an assumed cut-off.
- **The dossier.** A skipped evaluator carries a score of 1.0, and the Annex IV dossier printed it. It now lists a score
  only for a measured result. A failure on the seed prompts stays, because the outputs that failed are the system's
  own. A failure on the bundled probe is left out.
- **The overall outcome.** `run_evals` said pass when every evaluator was skipped, or when only the bundled probe
  passed. It now says skipped. Only fail sets an exit code, so none changes.
- **The kind of data decides, not one value.** `read_scores` and `read_labels` say what a set holds. When more than a
  quarter of the numbers do not fit, the set is of another kind (percentages, logits, class ids). With fewer, the odd values
  are named, a failure stays a failure, and a pass does not count. One missing number used to hide a bias failure.
  A quarter is below the third that class ids 0, 1 and 2 reach. Values are compared at three decimals, so a 32-bit
  1.0000001 is 1. Missing numbers alone never make a set another kind, unless there is no number at all. Decisions of -1 and 1 are measured.
  Only calibration cannot use labels of -1 and 1: read as 0 and 1 they would fail runs that passed before.
- **Bias and calibration on another kind of data.** Their 0.5 cut-off put every percentage in the positive class. A
  failure there comes from the kind of numbers, so it becomes a skip with `scores_outside_0_1`. A pass stays a pass
  that does not count. It is not a skip, because older versions read Met there and a skip leaves an attested row at Partial.
- **The only softening of an attested row.** In `_compose_corroboration` a pass that does not count stands where a Met stood
  in older versions, so the row reads Unverified with `corroborated` unset, and no gate fails on it. Its rationale names the
  other checks that are not met. A skip, a warning or a result under the seed corpus id never read Met, so
  nothing changes there: an empty `SECURITY.md` keeps the row at Partial with or without such a set.
- **Where the checks live.** `context_checks.py`, dispatched by `manifest_gap_status`. All of
  them use the source kind `manifest`, also the two that read scan evidence.
- **Items 11 and 13.** MANAGE 3.1 has no attestation source, because Art. 25 always applies and
  the row refuses one. There the check corroborates the re-projected EU AI Act evidence.
  MANAGE 3.2 has an attestation. Without one the row stays Unverified.
  MANAGE 3.2 keeps its evidence class `hybrid`.
- **Items 10 to 13 read Met or Unverified only.** The note said Partial when some components are named and
  Missing when none are. The scan is a heuristic, and that reading failed the gate for users who changed
  nothing. Now a component that is not named takes a Met row to Unverified, an undecided row stays
  Unverified, and Partial and Missing rows do not move. The rationale names the components. An
  Unverified NIST row fails no gate level.
- **Items 10 to 13 compare components, not labels.** The label of a `model_artifact` is a file extension, which
  cannot show who made the model, so that category is left out of both checks. The label of an
  `inference_endpoint` is a host or a variable name. It counts as its provider (the tables in
  `scanner/ai_endpoint_policy.py`), and gives no candidate when the provider is not known. Cloud hosts
  are not mapped, because they may be a private deployment. For the register, an SDK may be named by its package
  or by its provider.
- **Scores and labels (items 1 and 3).** A cut-off cannot read class ids, percentages or logits: a model that is always
  wrong passed, and a good one failed. Validity and field performance are skipped with `scores_outside_0_1` or
  `labels_not_two_valued`, as drift already was, and the row reads Unverified.
- **Item 1.** The limits check is `required` on MEASURE 2.5 only once `EVAL_VALIDITY_V1` gave the
  row a result. Without that, a run with no sample set would have lowered the row.
- **Minimum sample count.** The note set none for the whole set, so one sample was enough for a
  pass. Validity (item 1) and field performance (item 3) now need 30 samples, the minimum already used
  for slices and groups. Field performance needs 30 in each window. Below that the evaluator is skipped
  with `fewer_than_30_samples`, and the row reads Unverified at best. The override keys are
  `validity_min_samples` and `field_performance_min_samples`.
- **Finite numbers.** Every comparison with NaN is false, so a NaN limit gives a pass. Such a value of the new fields and
  override keys is ignored with a warning, and so is a floor or cut-off that is not above 0 and at most 1. A NaN in
  `predictions` or `labels` is an odd value: see "The kind of data decides" above.
- **Item 5.** `tevv_record` is `corroborating` on MEASURE 2.1, and it reads Met or gives no candidate.
  Every run that passes a sample set reaches it, also sets with none of the new fields, so a Partial or
  Missing reading lowered attested rows and could fail the gate. A complete record corroborates a Met row, and an
  undecided one stays Unverified and names the record. It gives no candidate when no evaluator measured the system.
- **Bundled data.** The cap that keeps the seed corpus from making a row Met compared the set id only, so the user's own
  predictions under that id were capped too, and a pass on the bundled bias probe read Met. Now each result says it, and
  `tevv_record` does not count it as a run. A pass on the probe reads Unverified in every framework: it read Met, and a
  gate can fail on Partial. A pass on the seed prompts stays Partial, as it was. Unverified there would have
  ended a failure with a set that measures nothing.
- **The evaluation document.** The evaluation report the tool writes is never counted as the evaluation document.
  Otherwise a second run would read the first run's output as evidence.
- **Item 7.** A model card with no declared limitations is no candidate. The card is already the
  supporting source of MAP 2.2, and Partial there would lower rows that read Met or were attested
  with no new input.
- **Item 6.** A rationale that does not name every declared metric reads Unverified.
- **Item 9.** A role that can intervene with no escalation path reads Unverified.
- **No declaration replaces another source.** The older rule, where a manifest declaration
  fills an Unverified row and replaces an artifact that was not found, stays for the EU AI Act only. On
  MANAGE 2.4 a declared path leaves a missing oversight mechanism Missing.
- **Manifest fields that already exist are read.** A manifest that declares
  `human_oversight`, `known_limitations` or `metrics_appropriateness_rationale` today gets the
  new rationale on MAP 3.5, MANAGE 2.4, MAP 2.2, MEASURE 2.5 or MEASURE 1.2, under the rule above.
- **Text match.** The two scan checks match names as whole words, ignoring case and separators. A
  file of more than 1 MB is not read.
- **Composition.** The worst status still wins, so a pass on one of the new evaluators does not lift
  a row whose re-projected EU AI Act evidence reads Unverified. MEASURE 2.6 and 2.7 already work
  this way.
