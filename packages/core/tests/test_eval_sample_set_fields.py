"""The optional EvalSampleSet fields of the validity, drift, field-performance and
representativeness evaluators: unset fields leave no trace, an unusable value is ignored."""

from __future__ import annotations

import pytest
from opencomplai_core.eval_engine import run_evals, validate_eval_sample_set
from opencomplai_core.models import EvalSampleSet

NEW_FIELDS = {
    "conditions",
    "production_predictions",
    "production_labels",
    "reference_distribution",
}


def _set(**fields) -> EvalSampleSet:
    return EvalSampleSet(eval_set_id="s", system_id="sys", **fields)


def test_unset_fields_are_not_serialised():
    assert not NEW_FIELDS & set(_set(predictions=[0.1]).model_dump())
    full = _set(
        conditions={"light": ["day"]},
        production_predictions=[0.2],
        production_labels=[0.0],
        reference_distribution={"a": 0.4, "b": 0.6},
    )
    assert set(full.model_dump()) >= NEW_FIELDS
    assert EvalSampleSet.model_validate(full.model_dump()) == full


@pytest.mark.parametrize(
    "fields",
    [
        {"predictions": [0.1, 0.2], "labels": [1.0]},
        {"predictions": [0.1]},
    ],
)
def test_mismatched_lengths_are_refused(fields):
    with pytest.raises(ValueError, match="must have"):
        validate_eval_sample_set(_set(**fields))


NAN, INF = float("nan"), float("inf")
SCORES = {"predictions": [0.1, 0.2], "labels": [0.0, 1.0]}


@pytest.mark.parametrize(
    ("fields", "kept"),
    [
        ({"conditions": "daylight"}, {}),
        ({"conditions": None}, {}),
        ({"conditions": {"light": ["day"]}, **SCORES}, SCORES),
        (
            {"conditions": {"light": ["day"], "site": ["a", "b"]}},
            {"conditions": {"site": ["a", "b"]}},
        ),
        ({"production_predictions": [NAN]}, {}),
        ({"production_labels": [1.0]}, {}),
        (
            {"production_predictions": [0.1, 0.2], "production_labels": [1.0]},
            {"production_predictions": [0.1, 0.2]},
        ),
        ({"production_predictions": {"mean": 0.4}, "production_labels": [1]}, {}),
        ({"reference_distribution": {"a": 0.5}}, {}),
        ({"reference_distribution": {"a": 1.0, "b": 0.0}}, {}),
        ({"reference_distribution": "census"}, {}),
        *(
            (
                {"threshold_overrides": {key: bad, "bias": 0.7}},
                {"threshold_overrides": {"bias": 0.7}},
            )
            for key in ("validity_min", "positive_cut_off", "drift_max")
            for bad in (NAN, INF)
        ),
        ({"threshold_overrides": {"validity_min": 85.0}}, {}),
        ({"threshold_overrides": {"positive_cut_off": 0.0}}, {}),
    ],
)
def test_an_optional_input_that_cannot_be_used_is_ignored(fields, kept):
    # The key may have been in the set, unread, for years: it must not stop the run.
    sample = _set(**fields)
    assert sample.model_dump_json() == _set(**kept).model_dump_json()
    assert sample.ignored_inputs
    assert not _set(**kept).ignored_inputs
    assert sample.model_copy().ignored_inputs == sample.ignored_inputs
    run_evals("sys", "HEAD", sample)


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_a_set_that_ran_before_still_runs(bad):
    # Scores, labels and other overrides were never checked: the new evaluators skip
    # what they cannot read instead of refusing the whole set.
    good = {"predictions": [0.9] * 30, "labels": [1.0] * 30}
    floor = {"validity_declared": 0.8}
    for fields in (
        {**good, "predictions": [bad] * 30, "threshold_overrides": floor},
        {**good, "labels": [bad] * 30, "threshold_overrides": floor},
    ):
        results = run_evals("sys", "HEAD", _set(**fields)).results
        validity = next(r for r in results if r.evaluator_id == "EVAL_VALIDITY_V1")
        assert validity.outcome.value == "skipped"
    run_evals("sys", "HEAD", _set(**good, threshold_overrides={"bias": bad}))


def test_a_drift_set_needs_no_labels():
    validate_eval_sample_set(_set(predictions=[0.1], production_predictions=[0.2, 0.3]))


def test_the_eval_set_version_moved():
    assert run_evals("sys", "HEAD", _set()).eval_set_version == "1.1.0"
