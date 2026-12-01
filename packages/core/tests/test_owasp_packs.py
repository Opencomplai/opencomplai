"""OWASP_LLM_TOP10 and OWASP_AGENTIC_TOP10: beta packs, evidence from existing probes and evaluators.

The id lists are OWASP's own (LLM Top 10 2025, Agentic Top 10 2026); titles and notes are
the project's wording. The rows reuse shared probes and evaluators; no engine code is new.
"""

from __future__ import annotations

import json
import shutil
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

FIXTURES = Path(__file__).parent / "fixtures" / "packs"

IDS = {
    "OWASP_LLM_TOP10": [f"LLM{n:02d}" for n in range(1, 11)],
    "OWASP_AGENTIC_TOP10": [f"ASI{n:02d}" for n in range(1, 11)],
}
# Rows nothing in the repository or the evaluators can evidence: attestation only.
ATTESTATION_ONLY = {
    "OWASP_LLM_TOP10": {"LLM05", "LLM07", "LLM08"},
    "OWASP_AGENTIC_TOP10": {"ASI05", "ASI06", "ASI07", "ASI08"},
}
KEYS = list(IDS)


def _rows(key: str) -> dict:
    return pack_requirements(FRAMEWORKS[key]) or {}


def _manifest(key: str, attested: dict | None = None) -> SystemManifest:
    data = {
        "system_id": "owasp-sys",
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


@pytest.mark.parametrize("key", KEYS)
def test_pack_is_a_beta_native_pack_with_the_owasp_ids(key):
    meta = load_pack_meta(key)
    assert meta["status"] == "beta"
    assert meta["caveat"] == "not an audit, certification or legal assessment"
    assert meta["row_count"] == 10
    assert list(_rows(key)) == [f"{key}:{i}" for i in IDS[key]]


@pytest.mark.parametrize("key", KEYS)
def test_rows_are_attestation_only_or_corroborated_by_a_known_source(key):
    registered = {e.evaluator_id for e in EVALUATOR_REGISTRY}
    for rid, row in _rows(key).items():
        short = rid.split(":", 1)[1]
        others = [s for s in row["sources"] if s["kind"] != "attestation"]
        assert (row["evidence_class"] == "organisational") == (
            short in ATTESTATION_ONLY[key]
        )
        assert bool(others) == (short not in ATTESTATION_ONLY[key])
        assert all(s["role"] == "corroborating" for s in others)
        assert all(s["ref"] in registered for s in others if s["kind"] == "evaluator")
        assert row["needs_founder_review"] is True
        assert "owasp.org" in row["source"]


@pytest.mark.parametrize("key", KEYS)
def test_empty_repo_reads_missing_or_unverified_never_met(key, tmp_path):
    rows = _report(key, tmp_path)
    assert set(rows) == set(_rows(key))
    for rid, status in rows.items():
        organisational = rid.split(":", 1)[1] in ATTESTATION_ONLY[key]
        want = GapStatus.UNVERIFIED if organisational else GapStatus.MISSING
        assert status.status == want, rid


@pytest.mark.parametrize("key", KEYS)
def test_an_attestation_alone_makes_an_organisational_row_met(key, tmp_path):
    rid = f"{key}:{sorted(ATTESTATION_ONLY[key])[0]}"
    attested = {
        rid: {
            "statement": "Reviewed with the platform team.",
            "attested_by": "Jane Doe",
            "attested_at": "2026-11-30",
        }
    }
    rows = _report(key, tmp_path, _manifest(key, attested))
    assert rows[rid].status == GapStatus.MET


def test_evidence_in_the_repo_is_partial_and_an_attestation_corroborated_by_it_is_met(
    tmp_path,
):
    key = "OWASP_LLM_TOP10"
    shutil.copytree(FIXTURES / key / "evidenced", tmp_path, dirs_exist_ok=True)
    rid = f"{key}:LLM10"
    assert _report(key, tmp_path)[rid].status == GapStatus.PARTIAL
    attested = {
        rid: {
            "statement": "Per-key rate limits are enforced at the gateway.",
            "attested_by": "Jane Doe",
            "attested_at": "2026-11-30",
        }
    }
    row = _report(key, tmp_path, _manifest(key, attested))[rid]
    assert row.status == GapStatus.MET
    assert row.corroborated is True
    # attested but nothing in the repository to corroborate it: Partial
    bare = _report(key, tmp_path / "nowhere", _manifest(key, attested))[rid]
    assert bare.status == GapStatus.PARTIAL


@pytest.mark.parametrize(
    ("key", "short"),
    [("OWASP_LLM_TOP10", "LLM01"), ("OWASP_AGENTIC_TOP10", "ASI01")],
)
def test_a_failed_adversarial_evaluator_lowers_an_attested_row(key, short, tmp_path):
    rid = f"{key}:{short}"
    attested = {
        rid: {
            "statement": "Injection tests run each release.",
            "attested_by": "Jane Doe",
            "attested_at": "2026-11-30",
        }
    }
    eval_report = EvalReport(
        system_id="owasp-sys",
        commit_ref="HEAD",
        eval_set_id="customer-set",
        eval_set_version="1",
        threshold_policy_hash="x",
        results=[
            EvaluatorResult(
                evaluator_id="EVAL_ADVERSARIAL_V1",
                category=EvaluatorCategory.ADVERSARIAL,
                outcome=EvaluatorOutcome.FAIL,
                score=0.5,
                threshold=0.95,
                metric_name="resistance",
                sample_count=10,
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
    row = _report(key, tmp_path, _manifest(key, attested), eval_report)[rid]
    assert row.status == GapStatus.PARTIAL
    assert row.corroborated is False


def test_the_golden_fixture_manifest_targets_the_pack():
    for key in KEYS:
        manifest = FIXTURES / key / "manifest.json"
        if manifest.is_file():
            assert json.loads(manifest.read_text("utf-8"))["compliance_targets"] == [
                key
            ]


def test_agentic_evidence_in_the_repo_reads_partial_without_an_attestation(tmp_path):
    key = "OWASP_AGENTIC_TOP10"
    shutil.copytree(FIXTURES / key / "evidenced", tmp_path, dirs_exist_ok=True)
    rows = _report(key, tmp_path)
    for short in ("ASI01", "ASI02", "ASI03", "ASI04", "ASI09", "ASI10"):
        assert rows[f"{key}:{short}"].status == GapStatus.PARTIAL, short
    for short in sorted(ATTESTATION_ONLY[key]):
        assert rows[f"{key}:{short}"].status == GapStatus.UNVERIFIED, short
