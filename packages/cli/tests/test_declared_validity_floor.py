"""The floor the CLI fills from the manifest's accuracy. It warns and never fails."""

from __future__ import annotations

import json

import pytest
from opencomplai_cli.commands.gaps import _load_sample_set
from opencomplai_core.models import SystemManifest


def _load(tmp_path, sample: dict, metrics: dict):
    path = tmp_path / "set.json"
    path.write_text(json.dumps({"eval_set_id": "s", "system_id": "sys", **sample}))
    manifest = SystemManifest(
        system_id="sys", intended_purpose="chatbot", performance_metrics=metrics
    )
    return _load_sample_set(path, manifest).threshold_overrides


LABELLED = {"predictions": [0.9], "labels": [1.0]}


@pytest.mark.parametrize(
    ("sample", "metrics", "expected"),
    [
        (LABELLED, {"Accuracy": 0.9}, {"validity_declared": 0.9}),
        (
            {**LABELLED, "threshold_overrides": {"validity_min": 0.7}},
            {"accuracy": 0.9},
            {"validity_min": 0.7},
        ),
        (LABELLED, {"accuracy": 92.0}, {}),
        (LABELLED, {"auc": 0.9}, {}),
        ({"outputs": ["hi"]}, {"accuracy": 0.9}, {}),
        ({**LABELLED, "task_type": "generation"}, {"accuracy": 0.9}, {}),
    ],
)
def test_declared_accuracy_becomes_the_floor(tmp_path, sample, metrics, expected):
    assert _load(tmp_path, sample, metrics) == expected


@pytest.mark.parametrize("floor", [float("nan"), float("inf"), 0.0, 85.0])
def test_a_floor_that_is_not_a_rate_is_ignored_with_a_warning(tmp_path, capsys, floor):
    sample = {**LABELLED, "threshold_overrides": {"validity_min": floor}}
    assert _load(tmp_path, sample, {}) == {}
    shown = capsys.readouterr().err
    assert "Warning: sample set: ignored threshold_overrides.validity_min" in shown


def test_a_taken_name_is_ignored_with_a_warning(tmp_path, capsys):
    _load(tmp_path, {**LABELLED, "conditions": "daylight"}, {})
    assert "ignored conditions (wrong type" in capsys.readouterr().err
    _load(tmp_path, {**LABELLED, "conditions": {"light": ["day"]}}, {})
    assert capsys.readouterr().err == ""


def test_lists_of_unequal_length_exit_2(tmp_path):
    with pytest.raises(SystemExit) as exc:
        _load(tmp_path, {"predictions": [0.1, 0.2], "labels": [1.0]}, {})
    assert exc.value.code == 2
