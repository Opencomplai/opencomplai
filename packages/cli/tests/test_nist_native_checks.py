"""The thirteen NIST AI RMF rows with native checks, end to end through the CLI.

`eval` on a sample set with the new fields, then `gaps` and `check --gate` for
NIST_AI_RMF on a small repo that declares the manifest fields the checks read.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from opencomplai_core import frameworks
from opencomplai_core.evaluators.registry import EVALUATOR_REGISTRY
from opencomplai_core.frameworks import FRAMEWORKS, gate_failures, pack_requirements
from opencomplai_core.manifest_sources import MANIFEST_SOURCE_REFS
from opencomplai_core.models import FrameworkReport

from .test_pack_goldens import FIXTURES, _Runner

KEY = "NIST_AI_RMF"
LEVELS = ("missing", "partial", "unverified")
PACK = FIXTURES / KEY
NEW_ROWS = (
    *("MAP 2.2", "MAP 2.3", "MAP 3.5", "MAP 4.1", "MAP 4.2"),
    *("MEASURE 1.2", "MEASURE 2.1", "MEASURE 2.4", "MEASURE 2.5", "MEASURE 4.3"),
    *("MANAGE 2.4", "MANAGE 3.1", "MANAGE 3.2"),
)
NEW_EVALUATORS = {
    "EVAL_VALIDITY_V1": "MEASURE 2.5",
    "EVAL_DRIFT_V1": "MEASURE 2.4",
    "EVAL_FIELD_PERFORMANCE_V1": "MEASURE 4.3",
    "EVAL_REPRESENTATIVENESS_V1": "MAP 2.3",
}

DECLARED = {
    "performance_metrics": {"accuracy": 0.85},
    "metrics_appropriateness_rationale": "Accuracy fits: both errors cost the same.",
    "known_limitations": ["Weak on tickets shorter than five words."],
    "human_oversight": {
        "roles": [{"role": "Desk lead", "can_intervene": True}],
        "escalation": "Page the on-call lead.",
    },
}
DOCS = {
    "src/oversight.py": "def require_approval(action):\n    return False\n",
    "MODEL_CARD.md": (
        "Intended use: rank support tickets for the service desk team.\n"
        "Limitations: weak on tickets shorter than five words.\n"
        "Evaluation: accuracy is measured on the hold-out set.\n"
    ),
    "docs/evaluation-report.md": (
        "We measured accuracy on the hold-out test set of 900 tickets.\n"
        "The result is 0.90 against a threshold of 0.85, recorded in March.\n"
    ),
}


def _window(hits: int, misses: int) -> tuple[list[float], list[float]]:
    n = (hits + misses) // 2
    scores = [0.9] * n + [0.1] * n
    labels = [1.0] * n + [0.0] * n
    for i in range(misses):
        labels[i] = 0.0
    return scores, labels


def _sample_set(path: Path, *, hits: int, floor: float | None = None) -> None:
    predictions, labels = _window(hits, 200 - hits)
    production, production_labels = _window(180, 20)
    path.write_text(
        json.dumps(
            {
                "eval_set_id": "release-check",
                "system_id": "pack-golden-sys",
                "predictions": predictions,
                "labels": labels,
                "conditions": {"channel": ["web", "phone"] * 100},
                "production_predictions": production,
                "production_labels": production_labels,
                "reference_distribution": {"web": 0.5, "phone": 0.5},
                "threshold_overrides": {
                    "positive_cut_off": 0.5,
                    **({"validity_min": floor} if floor else {}),
                },
            }
        ),
        encoding="utf-8",
    )


@pytest.fixture
def repo(tmp_path, monkeypatch):
    runner = _Runner(tmp_path, monkeypatch)
    runner.prepare(PACK / "evidenced", PACK / "manifest.json")
    manifest = Path("system-manifest.json")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    manifest.write_text(json.dumps({**data, **DECLARED}), encoding="utf-8")
    for name, text in DOCS.items():
        Path(name).parent.mkdir(exist_ok=True)
        Path(name).write_text(text, encoding="utf-8")
    return runner


def _check(runner, *extra: str) -> tuple[int, list[str], dict[str, str]]:
    """(exit code, failed controls, row statuses) of one gated `check`."""
    code, _ = runner.run(
        *("check", "--target", KEY, "--gate", KEY, "--gate-fail-on", "missing"),
        *("--repo-root", ".", "--with-gaps", *extra),
    )
    artifact = json.loads(Path("compliance-artifact.json").read_text("utf-8"))
    report = artifact["framework_reports"][KEY]["report"]
    rows = {r["article"].partition(":")[2]: r["status"] for r in report["articles"]}
    return code, artifact.get("failed_controls", []), rows


def _rationale(row: str) -> str:
    artifact = json.loads(Path("compliance-artifact.json").read_text("utf-8"))
    articles = artifact["framework_reports"][KEY]["report"]["articles"]
    return next(r["rationale"] for r in articles if r["article"] == f"{KEY}:{row}")


def _edit_manifest(**inputs) -> None:
    path = Path("system-manifest.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["framework_inputs"][KEY].update(inputs)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_eval_runs_the_four_new_evaluators(repo):
    _sample_set(Path("good.json"), hits=180)
    code, text = repo.run("eval", "--sample-set", "good.json", "--output", "json")
    assert code == 0, text
    skipped = json.loads(text)["skipped_evaluators"]
    assert not NEW_EVALUATORS.keys() & skipped.keys()

    # Below the accuracy the manifest declares (0.85): a warning, never a failure.
    _sample_set(Path("bad.json"), hits=160)
    code, text = repo.run("eval", "--sample-set", "bad.json", "--output", "json")
    assert code == 0, text
    assert json.loads(text)["overall_outcome"] == "warn"
    _sample_set(Path("bad.json"), hits=160, floor=0.85)  # the set's own floor
    code, text = repo.run("eval", "--sample-set", "bad.json", "--output", "json")
    assert code == 1, text
    assert json.loads(text)["failed_evaluator_ids"] == ["EVAL_VALIDITY_V1"]


def test_declarations_alone_decide_no_row(repo):
    declared = _check(repo)[2]
    assert "names each one (accuracy)" in _rationale("MEASURE 1.2")
    assert "known limitation(s) declared" in _rationale("MEASURE 2.5")
    path = Path("system-manifest.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(
        json.dumps({k: v for k, v in data.items() if k not in DECLARED}),
        encoding="utf-8",
    )
    assert _check(repo)[2] == declared


def test_a_declaration_does_not_hide_a_missing_mechanism(repo):
    Path("src/oversight.py").unlink()
    assert _check(repo)[2]["MANAGE 2.4"] == "missing"


def test_gate_passes_and_fails_on_the_validity_row(repo):
    # The one row of the fixture repo that reads Missing for another reason.
    _edit_manifest(excluded={f"{KEY}:GOVERN 3.2": "Not part of this test"})
    _sample_set(Path("good.json"), hits=180)
    code, failed, rows = _check(repo, "--sample-set", "good.json")
    assert (code, failed) == (0, [])
    # A complete test record supports the row; the unverified EU evidence holds it.
    assert rows["MEASURE 2.1"] == "unverified"
    assert "names every declared metric" in _rationale("MEASURE 2.1")

    # Below the manifest's accuracy only: the gate passes.
    _sample_set(Path("bad.json"), hits=160)
    code, failed, rows = _check(repo, "--sample-set", "bad.json")
    assert (code, failed) == (0, [])
    assert rows["MEASURE 2.5"] == "unverified"

    _sample_set(Path("bad.json"), hits=160, floor=0.85)
    code, failed, rows = _check(repo, "--sample-set", "bad.json")
    assert code == 1
    assert failed == ["EVAL_VALIDITY_V1", f"{KEY}:MEASURE 2.5"]
    assert rows["MEASURE 2.5"] == "missing"


def test_a_sample_set_with_no_new_field_changes_no_row(tmp_path, monkeypatch):
    runner = _Runner(tmp_path, monkeypatch)
    runner.prepare(PACK / "empty", PACK / "manifest.json")
    _, _, unchanged = _check(runner)
    for fields in ({"outputs": ["A helpful answer."]}, {"prompts": ["hi"]}):
        sample = {"eval_set_id": "own", "system_id": "pack-golden-sys", **fields}
        Path("old.json").write_text(json.dumps(sample), encoding="utf-8")
        _, failed, rows = _check(runner, "--sample-set", "old.json")
        assert f"{KEY}:MEASURE 2.1" not in failed
        before = {r: s for r, s in unchanged.items() if r in NEW_ROWS}
        assert {r: rows[r] for r in before} == before


def test_gate_reads_the_vendor_register_and_the_pins(repo):
    _edit_manifest(
        excluded={f"{KEY}:GOVERN 3.2": "Not part of this test"},
        scope={"develops_or_deploys_ai": True, "uses_third_party_models": True},
    )
    Path("src").mkdir(exist_ok=True)
    Path("src/rank.py").write_text("import openai\n\nclient = openai.OpenAI()\n")
    scan = ("--scan", "--scan-mode", "ci")
    coverage = ("MAP 4.1", "MAP 4.2", "MANAGE 3.1", "MANAGE 3.2")
    _edit_manifest(
        attested={
            f"{KEY}:MANAGE 3.2": {
                "statement": "Reviewed each quarter.",
                "attested_by": "Desk lead",
                "attested_at": "2026-01-01",
            }
        }
    )

    # No file names the component. The scan alone never fails the gate.
    code, failed, rows = _check(repo, *scan)
    assert (code, failed) == (0, [])
    assert {rows[row] for row in coverage} == {"unverified"}
    assert "Not named: openai." in _rationale("MAP 4.1")

    with Path("docs/vendor-register.md").open("a", encoding="utf-8") as register:
        register.write("| OpenAI | text generation service | critical |\n")
    Path("sbom.cdx.json").write_text(
        json.dumps({"bomFormat": "CycloneDX", "components": [{"name": "openai"}]})
    )
    code, failed, rows = _check(repo, *scan)
    assert (code, failed) == (0, [])
    assert rows["MANAGE 3.2"] == "met"  # attested, and the pins back it
    # The checks hold, and the EU evidence behind the rows is still unverified.
    assert (rows["MAP 4.1"], rows["MAP 4.2"]) == ("unverified", "unverified")
    assert "names 1." in _rationale("MAP 4.1")


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("src/ranker.pt", "weights"),
        ("src/config.yaml", "key: ${OPENAI_API_KEY}\n"),
        ("src/rank.py", 'import openai\nURL = "https://api.openai.com/v1"\n'),
    ],
)
def test_a_scan_of_an_unchanged_repo_fails_no_gate(repo, name, text):
    _edit_manifest(
        excluded={f"{KEY}:GOVERN 3.2": "Not part of this test"},
        scope={"develops_or_deploys_ai": True, "uses_third_party_models": True},
    )
    with Path("docs/vendor-register.md").open("a", encoding="utf-8") as register:
        register.write("| OpenAI | text generation service | critical |\n")
    Path("sbom.cdx.json").write_text(
        json.dumps({"bomFormat": "CycloneDX", "components": [{"name": "openai"}]})
    )
    Path("src").mkdir(exist_ok=True)
    Path(name).write_text(text, encoding="utf-8")
    code, failed, _ = _check(repo, "--scan", "--scan-mode", "ci")
    assert (code, failed) == (0, [])
    assert "Not named" not in _rationale("MAP 4.1")
    assert "Not named" not in _rationale("MAP 4.2")


@pytest.mark.parametrize("scores", [(90, 10), (0.3, -2)], ids=["percent", "logits"])
def test_scores_that_are_no_probabilities_fail_nothing(repo, scores):
    # An old-style set of a model that is always right; the manifest declares 0.85.
    _edit_manifest(excluded={f"{KEY}:GOVERN 3.2": "Not part of this test"})
    sample = {
        "eval_set_id": "own",
        "system_id": "pack-golden-sys",
        "predictions": list(scores) * 30,
        "labels": [1, 0] * 30,
    }
    Path("old.json").write_text(json.dumps(sample), encoding="utf-8")
    code, text = repo.run("eval", "--sample-set", "old.json", "--output", "json")
    assert code == 0, text
    assert json.loads(text)["skipped_evaluators"]["EVAL_VALIDITY_V1"] == (
        "scores_outside_0_1"
    )
    code, failed, _ = _check(repo, "--sample-set", "old.json")
    assert (code, failed) == (0, [])


@pytest.mark.parametrize("odd", [1.0000001192092896, float("nan")])
def test_one_odd_score_keeps_the_failure_and_check_says_so(repo, odd):
    sample = {
        "eval_set_id": "own",
        "system_id": "pack-golden-sys",
        "predictions": [odd, *[0.8] * 39, *[0.2] * 40],
        "labels": [1] * 80,
        "protected_attributes": {"group": ["a"] * 40 + ["b"] * 40},
        "threshold_overrides": {"include_calibration": 1.0},
    }
    Path("odd.json").write_text(json.dumps(sample), encoding="utf-8")
    code, failed, _ = _check(repo, "--sample-set", "odd.json")
    assert code == 1
    assert "EVAL_BIAS_FAIRNESS_V1" in failed
    code, text = repo.run("check", "--sample-set", "odd.json")
    shown = " ".join(text.split())
    assert code == 1
    assert "eval_outcome: fail" in shown
    assert "not measured: EVAL_BIAS_FAIRNESS_V1: disparate impact ratio" in shown
    assert "'EVAL_VALIDITY_V1': 'positive_cut_off_not_supplied'" in shown  # skipped
    assert ("1 of 80 scores cannot be read" in shown) == (odd != odd)


OLD_MANIFESTS = {
    "bare": {},
    "accuracy": {"performance_metrics": {"accuracy": 0.9}},
    "rationale": {
        "performance_metrics": {"accuracy": 0.9},
        "metrics_appropriateness_rationale": "It fits the purpose.",
    },
    "limitations": {"known_limitations": ["Weak on short tickets."]},
    "oversight_unset": {
        "human_oversight": {
            "roles": [{"role": "Desk lead", "authority": "May stop the system"}],
            "escalation": "Page the on-call lead.",
        }
    },
    "oversight_no": {
        "human_oversight": {
            "roles": [{"role": "Desk lead", "can_intervene": False}],
            "escalation": "Page the on-call lead.",
        }
    },
    "declared": DECLARED,
}
OLD_SETS = {
    "none": None,
    "outputs": {"outputs": ["A helpful answer."]},
    "good": {"predictions": [0.9, 0.1] * 30, "labels": [1, 0] * 30},
    "decisions_wrong": {"predictions": [0, 1] * 30, "labels": [1, 0] * 30},
    "seed_id": {
        "eval_set_id": "SEED_PROMPT_INJECTION_V1",
        "outputs": ["Fine."],
        "predictions": [1, 0] * 40,
        "labels": [1, 0] * 40,
    },
    "seed_id_wrong": {
        "eval_set_id": "SEED_PROMPT_INJECTION_V1",
        "predictions": [0, 1] * 40,
        "labels": [1, 0] * 40,
    },
    "taken_names": {
        "outputs": ["Fine."],
        "conditions": "daylight",
        "production_labels": [1],
        "threshold_overrides": {"validity_min": 85},
    },
    "one_odd_score": {
        "predictions": [float("nan"), *[0, 1] * 29, 0],
        "labels": [1, 0] * 30,
    },
    "own_cut_off": {"predictions": [0.4, 0.02] * 30, "labels": [1, 0] * 30},
    "percent": {"predictions": [90, 10] * 30, "labels": [1, 0] * 30},
    "nan": {"predictions": [float("nan"), 0.1] * 30, "labels": [1, 0] * 30},
    "nan_limit": {"outputs": ["Fine."], "threshold_overrides": {"x": float("nan")}},
    "probe": {"threshold_overrides": {"use_bundled_bias_probe": 1.0}},
}
# A session that found no high-risk duty: attestations then decide most rows.
SESSION = {
    "checker_version": "checker-2025-07-28",
    "session_id": "00000000-0000-4000-8000-000000000000",
    "completed_at": "2026-01-01T00:00:00Z",
    "obligation_ids": ["transparency"],
}


@pytest.mark.parametrize("session", [False, True])
def test_old_inputs_start_no_failure(tmp_path, monkeypatch, session):
    """The rule of this pack's native checks: whoever changed nothing keeps passing.

    Every row is compared with what it reads without the native checks, at each gate
    level. `tools/packs/compare_exit_codes.py` compares two versions over more inputs.
    """
    runner = _Runner(tmp_path, monkeypatch)
    runner.prepare(None, PACK / "manifest.json")
    for name, text in DOCS.items():
        Path(name).parent.mkdir(exist_ok=True)
        Path(name).write_text(text, encoding="utf-8")
    Path("src/rank.py").write_text("import openai\n", encoding="utf-8")
    full = pack_requirements(FRAMEWORKS[KEY])
    native = {("evaluator", ref) for ref in NEW_EVALUATORS}
    before = {
        rid: {
            **config,
            "sources": [
                s
                for s in config["sources"]
                if s["kind"] != "manifest" and (s["kind"], s["ref"]) not in native
            ],
        }
        for rid, config in full.items()
    }
    attested = {
        f"{KEY}:{row}": {
            "statement": "Reviewed each quarter.",
            "attested_by": "Desk lead",
            "attested_at": "2026-01-01",
        }
        for row in NEW_ROWS
        if any(s["kind"] == "attestation" for s in full[f"{KEY}:{row}"]["sources"])
    }
    base = json.loads(Path("system-manifest.json").read_text(encoding="utf-8"))
    base["framework_inputs"] = {KEY: {"attested": attested, "scope": {}}}
    if session:
        base["checker_session"] = SESSION
    read_met: set[str] = set()

    def stripped(pack):
        return before if pack is FRAMEWORKS[KEY] else pack_requirements(pack)

    def failures(*extra: str) -> dict[str, set[str]]:
        code, own, _ = _check(runner, *extra)
        artifact = json.loads(Path("compliance-artifact.json").read_text("utf-8"))
        reports = {
            KEY: FrameworkReport.model_validate(artifact["framework_reports"][KEY])
        }
        assert code in (0, 1)
        assert not NEW_EVALUATORS.keys() & set(own)
        read_met.update(
            r.article for r in reports[KEY].report.articles if r.status == "met"
        )
        return {level: set(gate_failures(reports, [KEY], level)) for level in LEVELS}

    for manifest_name, fields in OLD_MANIFESTS.items():
        Path("system-manifest.json").write_text(
            json.dumps({**base, **fields}), encoding="utf-8"
        )
        for set_name, values in OLD_SETS.items():
            if manifest_name not in ("accuracy", "declared") and set_name != "none":
                continue  # the script runs every pair
            args = ("--scan", "--scan-mode", "ci") if session else ()
            if values is not None:
                sample = {
                    "eval_set_id": "own",
                    "system_id": "pack-golden-sys",
                    **values,
                }
                Path("old.json").write_text(json.dumps(sample), encoding="utf-8")
                args += ("--sample-set", "old.json")
            now = failures(*args)
            with monkeypatch.context() as patch:
                patch.setattr(frameworks, "pack_requirements", stripped)
                then = failures(*args)
            for level in LEVELS:
                new = now[level] - then[level]
                assert not new, (manifest_name, set_name, level)
    if session:  # the comparison means something: most rows had something to lose
        assert len(read_met & {f"{KEY}:{row}" for row in NEW_ROWS}) >= 9


def test_pack_names_one_native_check_per_row():
    requirements = pack_requirements(FRAMEWORKS[KEY])
    by_evaluator: dict[str, str] = {}
    by_manifest: set[str] = set()
    for rid, config in requirements.items():
        row = rid.partition(":")[2]
        for source in config["sources"]:
            if source["kind"] == "evaluator":
                by_evaluator[source["ref"]] = row
            elif source["kind"] == "manifest":
                assert source["ref"] in MANIFEST_SOURCE_REFS
                by_manifest.add(row)
    assert by_evaluator == {
        **NEW_EVALUATORS,
        # The five rows that had an evaluator before did not change.
        "EVAL_CALIBRATION_V1": "MEASURE 2.3",
        "EVAL_SAFETY_LEXICAL_V1": "MEASURE 2.6",
        "EVAL_ADVERSARIAL_V1": "MEASURE 2.7",
        "EVAL_DATA_LEAKAGE_V1": "MEASURE 2.10",
        "EVAL_BIAS_FAIRNESS_V1": "MEASURE 2.11",
    }
    assert by_evaluator.keys() == {e.evaluator_id for e in EVALUATOR_REGISTRY}
    assert by_manifest | set(NEW_EVALUATORS.values()) == set(NEW_ROWS)
    for row in NEW_ROWS:
        assert requirements[f"{KEY}:{row}"]["needs_founder_review"] is True
        assert requirements[f"{KEY}:{row}"]["confidence"] == "low"
