"""US AI-law packs (beta): Colorado ADMT Act, NYC Local Law 144, CCPA ADMT regulations.

Row titles and notes are the project's own wording with section citations; the rows reuse
shared probes and evaluators, so no engine code is new. Every row waits for legal review.
"""

from __future__ import annotations

import json
import shutil
from datetime import date
from pathlib import Path

import pytest
from opencomplai_core.evaluators.registry import EVALUATOR_REGISTRY
from opencomplai_core.frameworks import FRAMEWORKS, evaluate_targets, pack_requirements
from opencomplai_core.models import (
    EvalReport,
    EvaluatorCategory,
    EvaluatorOutcome,
    EvaluatorResult,
    GapStatus,
    SystemManifest,
)
from opencomplai_core.pack_registry import load_pack_meta
from opencomplai_core.regulatory_timeline import load_pack_timeline

FIXTURES = Path(__file__).parent / "fixtures" / "packs"

# Per pack: rows an attestation alone decides, rows the evidenced fixture corroborates,
# the official host every row cites, and the date its first timeline entry carries.
SPEC = {
    "US_COLORADO_ADMT": {
        "organisational": {
            "6-1-1701",
            "6-1-1702(2)",
            "6-1-1704(3)",
            "6-1-1704(8)",
            "6-1-1707",
        },
        "hybrid": {
            "6-1-1702(1)",
            "6-1-1703",
            "6-1-1704(1)",
            "6-1-1705(1)(a)(I)",
            "6-1-1705(1)(a)(II)",
        },
        "host": "leg.colorado.gov",
        "applies_from": "2027-01-01",
        # a row whose probe checks the document's content, so an attestation can reach Met
        "attest_row": "6-1-1702(1)",
        # a row whose probe looks for a file only: Partial at most, even when attested
        "file_only_row": "6-1-1704(1)",
    },
    "US_NYC_LL144": {
        "organisational": {"5-300 scope", "5-301(a)", "5-300 auditor", "5-303"},
        "hybrid": {"5-301(b)", "5-302", "5-304(a)-(c)", "5-304(d)"},
        "host": "rules.cityofnewyork.us",
        "applies_from": "2023-01-01",
        "attest_row": "5-302",
        "file_only_row": "5-304(a)-(c)",
    },
    "US_CCPA_ADMT": {
        "organisational": {"7200", "7155", "7157"},
        "hybrid": {
            "7220",
            "7221(a)-(b)(1)",
            "7221(b)(2)-(3)",
            "7222",
            "7150(b)(3)",
            "7152(a)(3)(G)",
        },
        "host": "cppa.ca.gov",
        "applies_from": "2026-01-01",
        "attest_row": "7152(a)(3)(G)",
        "file_only_row": "7220",
    },
}
KEYS = list(SPEC)


def _rows(key: str) -> dict:
    return pack_requirements(FRAMEWORKS[key]) or {}


def _manifest(key: str, attested: dict | None = None) -> SystemManifest:
    data = {
        "system_id": "us-law-sys",
        "intended_purpose": "support chat assistant for a service desk",
        "compliance_target": "EU_AI_ACT",
        "compliance_targets": [key],
        "high_risk_presumption": False,
        "commit_ref": "HEAD",
    }
    if attested:
        data["framework_inputs"] = {key: {"attested": attested}}
    return SystemManifest.model_validate(data)


def _report(key: str, repo: Path | None, manifest=None, eval_report=None) -> dict:
    out = evaluate_targets(
        manifest or _manifest(key),
        [key],
        commit_ref="HEAD",
        repo_root=repo,
        eval_report=eval_report,
    )
    return {a.article: a for a in out[key].report.articles}


def _attest(rid: str) -> dict:
    return {
        rid: {
            "statement": "Reviewed with counsel and the product owner.",
            "attested_by": "Jane Doe",
            "attested_at": "2026-11-30",
        }
    }


@pytest.mark.parametrize("key", KEYS)
def test_pack_is_a_beta_native_pack_that_cites_its_official_source(key):
    meta = load_pack_meta(key)
    assert meta["status"] == "beta"
    assert meta["caveat"] == "not an audit, certification or legal assessment"
    assert meta["timeline"] == "file"
    rows = _rows(key)
    assert meta["row_count"] == len(rows)
    short = {rid.split(":", 1)[1] for rid in rows}
    assert short == SPEC[key]["organisational"] | SPEC[key]["hybrid"]
    for row in rows.values():
        assert row["needs_founder_review"] is True
        assert row["own_wording"] is True
        assert row["confidence"] == "low"
        assert SPEC[key]["host"] in row["source"]


@pytest.mark.parametrize("key", KEYS)
def test_rows_are_attestation_only_or_corroborated_by_a_known_source(key):
    registered = {e.evaluator_id for e in EVALUATOR_REGISTRY}
    for rid, row in _rows(key).items():
        short = rid.split(":", 1)[1]
        others = [s for s in row["sources"] if s["kind"] != "attestation"]
        assert (row["evidence_class"] == "organisational") == (
            short in SPEC[key]["organisational"]
        )
        assert bool(others) == (short in SPEC[key]["hybrid"])
        assert all(s["role"] == "corroborating" for s in others)
        assert all(s["ref"] in registered for s in others if s["kind"] == "evaluator")


@pytest.mark.parametrize("key", KEYS)
def test_empty_repo_reads_missing_or_unverified_never_met(key, tmp_path):
    rows = _report(key, tmp_path)
    assert set(rows) == set(_rows(key))
    for rid, status in rows.items():
        organisational = rid.split(":", 1)[1] in SPEC[key]["organisational"]
        want = GapStatus.UNVERIFIED if organisational else GapStatus.MISSING
        assert status.status == want, rid


@pytest.mark.parametrize("key", KEYS)
def test_an_attestation_alone_makes_an_organisational_row_met(key, tmp_path):
    rid = f"{key}:{sorted(SPEC[key]['organisational'])[0]}"
    rows = _report(key, tmp_path, _manifest(key, _attest(rid)))
    assert rows[rid].status == GapStatus.MET


@pytest.mark.parametrize("key", KEYS)
def test_evidence_in_the_repo_is_partial_until_an_attestation_corroborates_it(
    key, tmp_path
):
    shutil.copytree(FIXTURES / key / "evidenced", tmp_path, dirs_exist_ok=True)
    rows = _report(key, tmp_path)
    for short in SPEC[key]["hybrid"]:
        assert rows[f"{key}:{short}"].status == GapStatus.PARTIAL, short
    for short in SPEC[key]["organisational"]:
        assert rows[f"{key}:{short}"].status == GapStatus.UNVERIFIED, short
    rid = f"{key}:{SPEC[key]['attest_row']}"
    row = _report(key, tmp_path, _manifest(key, _attest(rid)))[rid]
    assert row.status == GapStatus.MET
    assert row.corroborated is True
    # attested but nothing in the repository to corroborate it: Partial
    bare = _report(key, tmp_path / "nowhere", _manifest(key, _attest(rid)))[rid]
    assert bare.status == GapStatus.PARTIAL
    file_only = f"{key}:{SPEC[key]['file_only_row']}"
    capped = _report(key, tmp_path, _manifest(key, _attest(file_only)))[file_only]
    assert capped.status == GapStatus.PARTIAL


@pytest.mark.parametrize("key", KEYS)
def test_the_timeline_loads_with_the_recorded_application_date(key):
    entries = load_pack_timeline(key)
    assert entries[0].applies_from == SPEC[key]["applies_from"]
    date.fromisoformat(entries[0].applies_from)
    ids = set(_rows(key))
    for entry in entries:
        assert entry.requirements
        assert set(entry.requirements) <= ids
        assert entry.needs_founder_review is True
        assert entry.source.strip()


def test_the_golden_fixture_manifest_targets_the_pack():
    for key in KEYS:
        manifest = FIXTURES / key / "manifest.json"
        assert json.loads(manifest.read_text("utf-8"))["compliance_targets"] == [key]


def _failed_bias_report() -> EvalReport:
    return EvalReport(
        system_id="us-law-sys",
        commit_ref="HEAD",
        eval_set_id="customer-set",
        eval_set_version="1",
        threshold_policy_hash="x",
        results=[
            EvaluatorResult(
                evaluator_id="EVAL_BIAS_FAIRNESS_V1",
                category=EvaluatorCategory.BIAS,
                outcome=EvaluatorOutcome.FAIL,
                score=0.5,
                threshold=0.8,
                metric_name="impact_ratio",
                sample_count=100,
                reference="test",
                evidence_hash="abc",
            )
        ],
        evaluators_run=1,
        evaluators_failed=1,
        evaluators_skipped=0,
        overall_outcome=EvaluatorOutcome.FAIL,
        generated_at="2026-11-30T00:00:00Z",
    )


BIAS_ROWS = {"US_NYC_LL144": "5-301(b)", "US_CCPA_ADMT": "7221(b)(2)-(3)"}


@pytest.mark.parametrize(("key", "short"), sorted(BIAS_ROWS.items()))
def test_a_failed_bias_evaluator_lowers_an_attested_row(key, short, tmp_path):
    rid = f"{key}:{short}"
    row = _report(key, tmp_path, _manifest(key, _attest(rid)), _failed_bias_report())[
        rid
    ]
    assert row.status == GapStatus.PARTIAL
    assert row.corroborated is False
