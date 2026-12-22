"""Golden vectors for the four measurement evaluators (NIST AI RMF pack).

`outcome` and `skip_reason` in the fixture are written by hand. `recorded` (score,
threshold, findings, evidence hash) is generated; rewrite it on purpose with
    OPENCOMPLAI_UPDATE_GOLDEN=1 pytest packages/core/tests/test_evaluators_measurements.py
and review the diff. A list in the fixture is run-length encoded: [[value, count], ...].
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path

import pytest
from opencomplai_core.eval_engine import run_evals
from opencomplai_core.evaluators.measurements import DEFAULT_LIMITS
from opencomplai_core.evaluators.registry import EVALUATOR_REGISTRY
from opencomplai_core.gap_report import _evaluator_status
from opencomplai_core.models import EvalSampleSet, GapStatus

FIXTURE = Path(__file__).parent / "fixtures" / "evaluator_golden_vectors.json"
UPDATE = os.environ.get("OPENCOMPLAI_UPDATE_GOLDEN") == "1"
VECTORS = json.loads(FIXTURE.read_text(encoding="utf-8"))["vectors"]
EVALUATORS = {e.evaluator_id: e for e in EVALUATOR_REGISTRY}
NEW_IDS = {
    "EVAL_VALIDITY_V1",
    "EVAL_DRIFT_V1",
    "EVAL_FIELD_PERFORMANCE_V1",
    "EVAL_REPRESENTATIVENESS_V1",
}
_LISTS = {"predictions", "labels", "production_predictions", "production_labels"}
_MAPS = {"conditions", "protected_attributes"}

by_name = pytest.mark.parametrize("vector", VECTORS, ids=lambda v: v["name"])


def _expand(runs: list) -> list:
    return [value for value, count in runs for _ in range(count)]


def _fields(vector: dict) -> dict:
    out = {}
    for key, value in vector["sample"].items():
        if key in _LISTS:
            out[key] = _expand(value)
        elif key in _MAPS:
            out[key] = {name: _expand(runs) for name, runs in value.items()}
        else:
            out[key] = value
    return out


def _sample(fields: dict) -> EvalSampleSet:
    return EvalSampleSet(eval_set_id="vectors", system_id="sys", **fields)


def _recorded(result) -> dict:
    return {
        "score": result.score,
        "threshold": result.threshold,
        "sample_count": result.sample_count,
        "findings": result.findings,
        "evidence_hash": result.evidence_hash,
    }


@by_name
def test_golden_vector(vector):
    result = EVALUATORS[vector["evaluator"]].evaluate(_sample(_fields(vector)))
    assert result.outcome.value == vector["outcome"]
    assert result.skip_reason == vector.get("skip_reason")
    if UPDATE:
        vector["recorded"] = _recorded(result)
        FIXTURE.write_text(
            json.dumps({"vectors": VECTORS}, indent=1) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    assert _recorded(result) == vector["recorded"]


def _shuffled(fields: dict) -> dict:
    """The same samples in another order; each window is shuffled as one unit."""
    out = dict(fields)
    for window in (
        ["predictions", "labels", "conditions", "protected_attributes"],
        ["production_predictions", "production_labels"],
    ):
        columns = []
        for key in window:
            value = fields.get(key)
            if isinstance(value, dict):
                columns += [(key, name, items) for name, items in value.items()]
            elif value:
                columns.append((key, None, value))
        if not columns:
            continue
        order = list(range(len(columns[0][2])))
        random.Random(7).shuffle(order)
        for key, name, items in columns:
            moved = [items[i] for i in order]
            if name is None:
                out[key] = moved
            else:
                out[key] = {**out[key], name: moved}
    return out


@by_name
def test_sample_order_does_not_matter(vector):
    evaluator, fields = EVALUATORS[vector["evaluator"]], _fields(vector)
    assert evaluator.evaluate(_sample(_shuffled(fields))) == evaluator.evaluate(
        _sample(fields)
    )


def test_every_evaluator_has_a_vector_per_outcome():
    seen: dict[str, set[str]] = {}
    for vector in VECTORS:
        seen.setdefault(vector["evaluator"], set()).add(vector["outcome"])
    every = {"pass", "warn", "fail", "skipped"}
    assert set(seen) == NEW_IDS
    # Field performance never fails: a decline is reported, not judged.
    assert seen.pop("EVAL_FIELD_PERFORMANCE_V1") == every - {"fail"}
    assert all(outcomes == every for outcomes in seen.values())


@pytest.mark.parametrize(
    ("key", "value", "vector", "outcome"),
    [
        ("positive_cut_off", 0.95, "validity_at_floor", "fail"),
        ("validity_min_samples", 29, "validity_too_few", "pass"),
        ("validity_slack", 0.2, "validity_slice_below", "pass"),
        ("validity_min_slice", 50, "validity_slice_below", "pass"),
        ("drift_warn", 0.2, "drift_warn_low", "pass"),
        ("drift_max", 0.1, "drift_warn_high", "fail"),
        ("drift_min_scores", 5000, "drift_pass_edge", "skipped"),
        ("field_performance_min_samples", 29, "field_too_few_production", "pass"),
        ("field_performance_slack", 0.5, "field_decline_beyond", "pass"),
        ("representativeness_warn", 0.15, "population_warn_low", "pass"),
        ("representativeness_max", 0.15, "population_warn_high", "fail"),
        ("representativeness_min_group", 10, "population_small_group", "pass"),
    ],
)
def test_each_limit_can_be_overridden(key, value, vector, outcome):
    chosen = next(v for v in VECTORS if v["name"] == vector)
    assert chosen["outcome"] != outcome
    fields = _fields(chosen)
    fields["threshold_overrides"] = {
        **fields.get("threshold_overrides", {}),
        key: value,
    }
    result = EVALUATORS[chosen["evaluator"]].evaluate(_sample(fields))
    assert result.outcome.value == outcome
    assert key in DEFAULT_LIMITS


def _validity(**fields):
    report = run_evals("sys", "HEAD", _sample(fields))
    result = next(r for r in report.results if r.evaluator_id == "EVAL_VALIDITY_V1")
    return result, _evaluator_status("EVAL_VALIDITY_V1", report)


def test_only_the_callers_own_floor_can_fail():
    # A perfect model with its own, lower cut-off, and the accuracy of the manifest.
    good = {"predictions": [0.4, 0.02] * 30, "labels": [1, 0] * 30}

    def run(**limits):
        result, row = _validity(**good, threshold_overrides=limits)
        return result.outcome.value, result.measured, row and row.status

    # Nobody stated 0.5 for this model. The manifest alone asks for no comparison there.
    assert run(validity_declared=0.9) == ("skipped", False, None)
    # The user's own floor fails, and the row says what was assumed. A pass is none.
    assert run(validity_min=0.9) == ("fail", False, GapStatus.MISSING)
    assert run(validity_min=0.4) == ("pass", False, GapStatus.UNVERIFIED)
    assert run(validity_min=0.4, validity_declared=0.9)[0] == "pass"
    for floor in ("validity_declared", "validity_min"):
        met = run(**{floor: 0.9, "positive_cut_off": 0.3})
        assert met == ("pass", True, GapStatus.MET)
        low = run(**{floor: 0.9, "positive_cut_off": 0.5})
        assert low == (
            ("warn", True, GapStatus.UNVERIFIED)
            if floor == "validity_declared"
            else ("fail", True, GapStatus.MISSING)
        )


@pytest.mark.parametrize("yes_no", [(1, 0), (1, -1), (100, 0)])
def test_decisions_need_no_cut_off(yes_no):
    labels = [yes_no[i % 2] for i in range(60)]
    for misses, outcome in ((0, "pass"), (10, "fail")):
        decisions = [yes_no[1]] * misses + labels[misses:]
        result, row = _validity(
            predictions=decisions,
            labels=labels,
            threshold_overrides={"validity_min": 1},
        )
        assert (result.outcome.value, result.measured) == (outcome, True)
        assert row.status is (GapStatus.MISSING if misses else GapStatus.MET)


def test_the_seed_id_says_nothing_about_own_predictions():
    # Review finding: the new evaluator read Partial here, which a gate can fail on.
    sample = EvalSampleSet(
        eval_set_id="SEED_PROMPT_INJECTION_V1",
        system_id="sys",
        outputs=["Fine."],
        predictions=[1, 0] * 40,
        labels=[1, 0] * 40,
        threshold_overrides={"validity_declared": 0.9},
    )
    report = run_evals("sys", "HEAD", sample)
    row = _evaluator_status("EVAL_VALIDITY_V1", report)
    assert row.status is GapStatus.MET
    assert "seed corpus" not in row.rationale
    # Nobody asked for validity here, so a pass that does not count is not Partial.
    odd = sample.model_copy(update={"predictions": [float("nan")] + [1, 0] * 39 + [0]})
    own = run_evals("sys", "HEAD", odd)
    row = _evaluator_status("EVAL_VALIDITY_V1", own)
    assert row.status is GapStatus.UNVERIFIED
    row = _evaluator_status("EVAL_SAFETY_LEXICAL_V1", report)
    assert row.status is GapStatus.PARTIAL  # as before: never Met
    assert (row.confidence, "bundled seed corpus" in row.rationale) == (None, True)


def test_a_collapse_below_an_assumed_cut_off_is_no_pass():
    # At the model's own cut-off of 0.3 the accuracy falls from 100% to 0%.
    fields = {
        "predictions": [0.4, 0.02] * 40,
        "labels": [1, 0] * 40,
        "production_predictions": [0.02, 0.4] * 40,
        "production_labels": [1, 0] * 40,
    }

    def run(**limits):
        sample = _sample({**fields, "threshold_overrides": limits})
        report = run_evals("sys", "HEAD", sample)
        result = next(r for r in report.results if "FIELD" in r.evaluator_id)
        return result, _evaluator_status(result.evaluator_id, report)

    result, row = run()
    assert (result.measured, row.status) == (False, GapStatus.UNVERIFIED)
    assert "0.5 was assumed" in row.rationale
    result, row = run(positive_cut_off=0.3)
    assert (result.outcome.value, result.measured) == ("warn", True)
    assert row.status is GapStatus.PARTIAL


def test_calibration_needs_confidences():
    def run(predictions, labels):
        sample = {"predictions": predictions, "labels": labels}
        switch = {"threshold_overrides": {"include_calibration": 1.0}}
        return EVALUATORS["EVAL_CALIBRATION_V1"].evaluate(_sample({**sample, **switch}))

    assert run([1.0, 0.0] * 40, [1, 0] * 40).measured
    for predictions, labels, outcome, reason in (
        # A pass on them does not count, and anything worse says nothing.
        ([3, -3] * 40, [1, 0] * 40, "pass", None),
        ([3, -3] * 40, [0, 1] * 40, "skipped", "scores_outside_0_1"),
        ([1.0, 0.0] * 40, [1, -1] * 40, "skipped", "labels_outside_0_1"),
        ([0.0] * 80, [1, -1] * 40, "pass", None),  # it passed before
        ([1, -1] * 39 + [7, 7], [0, 1] * 40, "fail", None),
        # A missing score stopped the run before, and a missing label passed with no
        # score: neither is measured, and neither can fail.
        ([float("nan")] * 80, [1] * 80, "skipped", "values_not_finite"),
        ([float("nan")] + [0.9] * 79, [0] * 80, "skipped", "values_not_finite"),
        ([0.8] * 40, [1, 0] * 19 + [1, float("nan")], "skipped", "values_not_finite"),
        ([0.9] * 80, [float("inf")] + [0] * 79, "skipped", "values_not_finite"),
        # An infinite score is read as 1, as before: a warning stays a warning, and a
        # failure stays a failure.
        ([float("inf")] + [0.9] * 79, [1] * 80, "warn", None),
        ([float("inf")] + [0.9] * 79, [0] * 80, "fail", None),
        # One odd number: a failure stays one.
        ([7] + [0.9] * 79, [0] * 80, "fail", None),
        ([0.9] * 80, [-1] + [0] * 79, "fail", None),
    ):
        result = run(predictions, labels)
        assert (result.outcome.value, result.skip_reason) == (outcome, reason)
        assert result.not_measured
        assert not result.measured
    rounding = run([1.0000001192092896] + [0.9] * 79, [0] * 80)
    assert (rounding.outcome.value, rounding.measured) == ("fail", True)
    for yes_no in ((1, -1), (1, 0)):
        for labels, outcome in (([1, 0] * 40, "pass"), ([0, 1] * 40, "fail")):
            result = run([float(v) for v in yes_no] * 40, labels)
            assert (result.outcome.value, result.measured) == (outcome, True)


def test_one_odd_value_hides_no_failure_the_user_asked_for():
    good, bad = [1, 0] * 60, [0, 1] * 60
    low, high = [0.1, 0.2] * 60, [0.8, 0.9] * 60
    limits = {"threshold_overrides": {"validity_min": 0.9, "positive_cut_off": 0.5}}

    def run(evaluator_id, **fields):
        report = run_evals("sys", "HEAD", _sample({**fields, **limits}))
        result = next(r for r in report.results if r.evaluator_id == evaluator_id)
        return result.outcome.value, result.measured

    for odd in (float("nan"), 7):
        for predictions, outcome in ((good, "pass"), (bad, "fail")):
            run_one = run(
                "EVAL_VALIDITY_V1", predictions=[odd, *predictions[1:]], labels=good
            )
            assert run_one == (outcome, False)
        for window, outcome in ((low, "pass"), (high, "fail")):
            run_one = run(
                "EVAL_DRIFT_V1",
                predictions=[odd, *low[1:]],
                labels=good,
                production_predictions=window,
            )
            assert run_one == (outcome, False)
        run_one = run(
            "EVAL_FIELD_PERFORMANCE_V1",
            predictions=[odd, *good[1:]],
            labels=good,
            production_predictions=bad,
            production_labels=good,
        )
        assert run_one == ("warn", False)


def test_an_input_nobody_gave_leaves_the_row_alone():
    report = run_evals("sys", "HEAD", _sample({"outputs": ["fine"]}))
    for evaluator_id in EVALUATORS:
        status = _evaluator_status(evaluator_id, report)
        if evaluator_id in NEW_IDS:
            assert status is None, evaluator_id
        else:
            assert status is not None, evaluator_id


NOT_BINARY = {
    # Every prediction is wrong, yet all of them fall above the cut-off.
    "class_ids": ([1, 2, 3] * 20, [2, 3, 1] * 20, "scores_outside_0_1"),
    "class_id_labels": ([0.9] * 60, [2, 3, 1] * 20, "labels_not_two_valued"),
    "soft_labels": ([0.9] * 60, [0.7] * 60, "labels_not_two_valued"),
    # Good models whose scores are not between 0 and 1.
    "percent": ([90, 10] * 30, [1, 0] * 30, "scores_outside_0_1"),
    "logits": ([0.3, -2] * 30, [1, 0] * 30, "scores_outside_0_1"),
}


@pytest.mark.parametrize("window", ["", "production_", "both"])
@pytest.mark.parametrize("case", NOT_BINARY)
def test_numbers_the_cut_off_cannot_read_are_skipped(case, window):
    predictions, labels, reason = NOT_BINARY[case]
    fields = {
        "predictions": [0.9, 0.1] * 30,
        "labels": [1, 0] * 30,
        "production_predictions": [0.9, 0.1] * 30,
        "production_labels": [1, 0] * 30,
        "threshold_overrides": {"validity_min": 0.9},
    }
    for prefix in ["", "production_"] if window == "both" else [window]:
        fields |= {f"{prefix}predictions": predictions, f"{prefix}labels": labels}
    report = run_evals("sys", "HEAD", _sample(fields))
    results = {r.evaluator_id: r for r in report.results}
    field = results["EVAL_FIELD_PERFORMANCE_V1"]
    assert (field.outcome.value, field.skip_reason) == ("skipped", reason)
    validity = results["EVAL_VALIDITY_V1"]
    if window == "production_":  # the reference window is readable
        assert validity.outcome.value == "pass"
    else:
        assert (validity.outcome.value, validity.skip_reason) == ("skipped", reason)
        status = _evaluator_status("EVAL_VALIDITY_V1", report)
        assert status is not None
        assert status.status is GapStatus.UNVERIFIED


def test_too_few_samples_read_unverified():
    few = {"predictions": [0.9] * 5, "labels": [1.0] * 5}
    production = {f"production_{name}": values for name, values in few.items()}
    limits = {"threshold_overrides": {"validity_min": 0.8}}
    report = run_evals("sys", "HEAD", _sample({**few, **production, **limits}))
    for evaluator_id in NEW_IDS - {"EVAL_REPRESENTATIVENESS_V1"}:
        status = _evaluator_status(evaluator_id, report)
        assert status is not None
        assert status.status is GapStatus.UNVERIFIED, evaluator_id


def _run(evaluator_id, **fields):
    report = run_evals("sys", "HEAD", _sample(fields))
    result = next(r for r in report.results if r.evaluator_id == evaluator_id)
    return result, _evaluator_status(evaluator_id, report)


def test_scores_near_0_are_no_decisions():
    # Review finding: rounding read 0.0004 and 0.0001 as the decision 0.
    field, row = _run(
        "EVAL_FIELD_PERFORMANCE_V1",
        predictions=[4e-4, 1e-4] * 40,
        labels=[1, 0] * 40,
        production_predictions=[1e-4, 4e-4] * 40,
        production_labels=[1, 0] * 40,
    )
    assert (field.measured, row.status) == (False, GapStatus.UNVERIFIED)
    assert "0.5 was assumed" in row.rationale
    validity, row = _run(
        "EVAL_VALIDITY_V1",
        predictions=[1e-4] * 4 + [4e-4] * 76,
        labels=[1] * 4 + [0] * 76,
        threshold_overrides={"validity_min": 0.9},
    )
    assert (validity.measured, row.status) == (False, GapStatus.UNVERIFIED)
    # A 32-bit 1 is still a decision.
    validity, row = _run(
        "EVAL_VALIDITY_V1",
        predictions=[1.0000001192092896, 0.0] * 40,
        labels=[1, 0] * 40,
        threshold_overrides={"validity_min": 0.9},
    )
    assert (validity.measured, row.status) == (True, GapStatus.MET)


def test_a_slice_that_is_not_checked_is_named():
    labels = [1, 0] * 40
    predictions = labels[:60] + [1, 1] * 10  # right by day, half right by night
    fields = {"predictions": predictions, "labels": labels}
    limits = {"threshold_overrides": {"validity_min": 0.85}}
    small, row = _run(
        "EVAL_VALIDITY_V1",
        **fields,
        **limits,
        conditions={"light": ["day"] * 60 + ["night"] * 20},
    )
    assert (small.outcome.value, small.measured) == ("pass", False)
    assert row.status is GapStatus.UNVERIFIED
    assert "light=night" in row.rationale
    dropped, row = _run(
        "EVAL_VALIDITY_V1", **fields, **limits, conditions={"light": ["day"]}
    )
    assert (dropped.measured, row.status) == (False, GapStatus.UNVERIFIED)
    assert "conditions.light" in row.rationale


def test_drift_inside_one_bin_is_not_measured():
    drift, row = _run(
        "EVAL_DRIFT_V1",
        predictions=[0.02] * 120,
        production_predictions=[0.09] * 120,
        threshold_overrides={"positive_cut_off": 0.05},
    )
    assert (drift.skip_reason, drift.measured) == ("scores_in_one_drift_bin", False)
    assert row.status is GapStatus.UNVERIFIED
