"""Privacy packs (beta): ISO/IEC 27701:2025 controls and the California CCPA as amended by the CPRA, plus the UK FCA AI control library.

Row titles and notes are the project's own wording with control or section citations; the rows reuse shared
probes (the ones the GDPR pack reads), so no engine code is new. Every row waits for review.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
from opencomplai_core.evaluators.registry import EVALUATOR_REGISTRY
from opencomplai_core.frameworks import FRAMEWORKS, evaluate_targets, pack_requirements
from opencomplai_core.models import GapStatus, SystemManifest
from opencomplai_core.pack_registry import load_pack_meta
from opencomplai_core.regulatory_timeline import load_pack_timeline

FIXTURES = Path(__file__).parent / "fixtures" / "packs"

# Per pack: rows an attestation alone decides, rows the evidenced fixture corroborates,
# the official host every row cites, a row whose probe checks a document's content (an
# attestation can reach Met) and a row whose probe looks for a file only (Partial at most).
SPEC = {
    "ISO_27701": {
        "organisational": {
            "A.1.2.3",
            "A.1.2.4",
            "A.1.2.5",
            "A.1.2.8",
            "A.1.3.5",
            "A.1.3.8",
            "A.1.4.3",
            "A.1.4.6",
            "A.1.4.8",
            "A.1.5.5",
            "A.2.2.2",
            "A.2.2.3",
            "A.2.2.5",
            "A.2.4.3",
            "A.2.5.8",
            "A.3.31",
        },
        "hybrid": {
            "A.1.2.2",
            "A.1.2.6",
            "A.1.2.7",
            "A.1.2.9",
            "A.1.3.2",
            "A.1.3.3",
            "A.1.3.4",
            "A.1.3.6",
            "A.1.3.7",
            "A.1.3.9",
            "A.1.3.10",
            "A.1.3.11",
            "A.1.4.2",
            "A.1.4.4",
            "A.1.4.5",
            "A.1.4.10",
            "A.1.5.2",
            "A.1.5.4",
            "A.2.2.7",
            "A.2.3.2",
            "A.2.5.7",
            "A.3.9",
            "A.3.10",
            "A.3.12",
            "A.3.17",
            "A.3.25",
            "A.3.26",
            "A.3.27",
        },
        "host": "iso.org",
        "attest_row": "A.1.2.9",
        "file_only_row": "A.3.25",
        "applies_from": None,
    },
    "US_CCPA": {
        "organisational": {
            "1798.100(a)(3)",
            "1798.121, 7027",
            "1798.120, 7013, 7026",
            "7025",
            "1798.120(c), 7070-7072",
            "7060-7063",
            "7101",
            "1798.100(d), 7053",
            "7120-7121",
            "1798.125, 7080",
            "7004",
        },
        "hybrid": {
            "1798.100(a), 7012",
            "7011",
            "1798.100(c), 7002",
            "1798.105, 7022",
            "1798.106, 7023",
            "1798.110, 1798.115, 7024",
            "1798.130, 7020, 7021",
            "7100",
            "1798.100(d), 7051",
            "1798.100(e)",
            "1798.150",
        },
        "host": "cppa.ca.gov",
        "attest_row": "1798.105, 7022",
        # every hybrid row reads a probe that checks a document's content
        "file_only_row": None,
        "applies_from": "2023-01-01",
    },
    "UK_FCA_AI_CONTROLS": {
        "organisational": {
            "CON-01",
            "PAY-01",
            "PRM-01",
            "INC-02",
            "GOV-01",
            # Consumer Duty agent assurance rows: attestation only
            "PRM-02",
            "OVR-03",
            "INC-03",
            "GOV-02",
        },
        "hybrid": {
            "DIS-01",
            "OVR-01",
            "OVR-02",
            "CHG-01",
            "INC-01",
            "RES-01",
            "RES-02",
            "TPR-01",
            "DAT-01",
            "AUD-01",
            "AUD-02",
        },
        "host": "handbook.fca.org.uk",
        "attest_row": "INC-01",
        # the disclosure probe looks for a file only
        "file_only_row": "DIS-01",
        "applies_from": None,
    },
}
KEYS = list(SPEC)


def _rows(key: str) -> dict:
    return pack_requirements(FRAMEWORKS[key]) or {}


def _manifest(key: str, attested: dict | None = None) -> SystemManifest:
    data = {
        "system_id": "privacy-sys",
        "intended_purpose": "support chat assistant for a service desk",
        "compliance_target": "EU_AI_ACT",
        "compliance_targets": [key],
        "high_risk_presumption": False,
        "commit_ref": "HEAD",
    }
    if attested:
        data["framework_inputs"] = {key: {"attested": attested}}
    return SystemManifest.model_validate(data)


def _report(key: str, repo: Path | None, manifest=None) -> dict:
    out = evaluate_targets(
        manifest or _manifest(key), [key], commit_ref="HEAD", repo_root=repo
    )
    return {a.article: a for a in out[key].report.articles}


def _attest(rid: str) -> dict:
    return {
        rid: {
            "statement": "Reviewed with the privacy lead and the product owner.",
            "attested_by": "Jane Doe",
            "attested_at": "2026-11-30",
        }
    }


@pytest.mark.parametrize("key", KEYS)
def test_pack_is_a_beta_native_pack_that_cites_its_official_source(key):
    meta = load_pack_meta(key)
    assert meta["status"] == "beta"
    assert meta["caveat"] == "not an audit, certification or legal assessment"
    rows = _rows(key)
    assert meta["row_count"] == len(rows)
    short = {rid.split(":", 1)[1] for rid in rows}
    assert short == SPEC[key]["organisational"] | SPEC[key]["hybrid"]
    assert not SPEC[key]["organisational"] & SPEC[key]["hybrid"]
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
    if SPEC[key]["file_only_row"]:
        file_only = f"{key}:{SPEC[key]['file_only_row']}"
        capped = _report(key, tmp_path, _manifest(key, _attest(file_only)))[file_only]
        assert capped.status == GapStatus.PARTIAL


@pytest.mark.parametrize("key", KEYS)
def test_the_timeline_matches_the_pack_declaration(key):
    if SPEC[key]["applies_from"] is None:
        assert load_pack_meta(key)["timeline"] == "none"
        return
    assert load_pack_meta(key)["timeline"] == "file"
    entries = load_pack_timeline(key)
    assert entries[0].applies_from == SPEC[key]["applies_from"]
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


# ---- ISO_27701


def test_iso_27701_rows_are_annex_a_numbers_of_the_2025_edition():
    meta = load_pack_meta("ISO_27701")
    assert meta["copyright"] == "restricted"
    ids = [rid.split(":", 1)[1] for rid in _rows("ISO_27701")]
    for short in ids:
        # Table A.1 controllers, A.2 processors, A.3 both roles
        assert re.fullmatch(r"A\.[12]\.[2-5]\.\d{1,2}|A\.3\.\d{1,2}", short), short
    assert len(ids) == len(set(ids))
    for row in _rows("ISO_27701").values():
        assert "ISO/IEC 27701:2025" in row["source"]
        assert "https://www.iso.org/standard/27701" in row["source"]
        assert len(row["title"]) <= 80
        # restricted: short own-wording notes, never the standard's text
        assert row["note"].startswith("Evidence that")
        assert len(row["note"]) < 300


def test_iso_27701_reuses_the_gdpr_probes_for_the_same_duties():
    gdpr = {
        s["ref"]
        for row in _rows("GDPR").values()
        for s in row["sources"]
        if s["kind"] == "artifact"
    }
    iso = {
        s["ref"]
        for row in _rows("ISO_27701").values()
        for s in row["sources"]
        if s["kind"] == "artifact"
    }
    for ref in (
        "record_of_processing",
        "privacy_notice",
        "data_subject_request_procedure",
        "processor_register",
        "transfer_record",
        "breach_register",
        "gdpr.dpia#risks",
    ):
        assert ref in gdpr, ref
        assert ref in iso, ref


# ---- US_CCPA


def test_us_ccpa_cites_the_statute_or_the_regulations_and_leaves_admt_to_its_own_pack():
    rows = _rows("US_CCPA")
    for rid, row in rows.items():
        short = rid.split(":", 1)[1]
        assert "1798." in row["source"] or "11 CCR" in row["source"], short
        # Articles 10 and 11 (risk assessments, ADMT) belong to US_CCPA_ADMT
        assert not re.search(r"\b7(15\d|2[0-2]\d)\b", short), short
    admt = {rid.split(":", 1)[1] for rid in _rows("US_CCPA_ADMT")}
    assert not admt & {rid.split(":", 1)[1] for rid in rows}


def test_us_ccpa_cyber_audit_entries_follow_the_regulation_dates():
    entries = {e.id: e for e in load_pack_timeline("US_CCPA")}
    assert entries["us_ccpa.cyber_audit_2028"].applies_from == "2028-04-01"
    assert entries["us_ccpa.cyber_audit_2029"].applies_from == "2029-04-01"
    assert entries["us_ccpa.cyber_audit_2030"].applies_from == "2030-04-01"


# ---- UK_FCA_AI_CONTROLS

FCA = "UK_FCA_AI_CONTROLS"
FCA_DOMAINS = {
    "DIS": "disclosure",
    "CON": "consent",
    "PAY": "payments",
    "PRM": "promotions",
    "OVR": "oversight",
    "CHG": "change management",
    "INC": "incidents",
    "RES": "resilience",
    "TPR": "third-party",
    "DAT": "data",
    "AUD": "audit evidence",
    "GOV": "governance and accountability",
}
FCA_MODULES = re.compile(
    r"\b(PRIN|SYSC|COBS|DISP|COCON)\b|Payment Services Regulations 2017"
)


def test_fca_controls_cover_the_twelve_domains_with_one_to_three_controls_each():
    prefixes = [rid.split(":", 1)[1].split("-")[0] for rid in _rows(FCA)]
    assert set(prefixes) == set(FCA_DOMAINS)
    assert all(1 <= prefixes.count(p) <= 3 for p in FCA_DOMAINS)
    assert len(prefixes) == 20  # 16 original controls plus the four Consumer Duty rows


def test_fca_controls_cite_the_handbook_and_never_read_uk_agentic_rows():
    for rid, row in _rows(FCA).items():
        assert FCA_MODULES.search(row["source"]), rid
        assert "https://handbook.fca.org.uk/handbook/" in row["source"], rid
        assert row["note"].startswith("Evidence that"), rid
        # UK_AGENTIC rows are keyed by their own ids; these rows must stand alone
        assert all(s["kind"] != "manifest" for s in row["sources"]), rid


def test_fca_controls_reuse_the_probes_uk_agentic_reads():
    refs = {
        s["ref"]
        for row in _rows(FCA).values()
        for s in row["sources"]
        if s["kind"] == "artifact"
    }
    # decision log, stop control and approval records, AI disclosure, fallback
    assert {
        "event_log_evidence",
        "human_oversight_construct",
        "transparency_notice_evidence",
        "exit_plan",
    } <= refs


def test_fca_scope_questions_take_out_only_the_rows_they_name(tmp_path):
    scope = {
        "customer_facing": False,
        "moves_money": False,
        "financial_promotions": False,
        "outsourced_ai": False,
        "important_business_service": False,
        "holds_customer_data": False,
    }

    def scoped(attested: dict | None = None) -> SystemManifest:
        data = _manifest(FCA, attested).model_dump(mode="json")
        data.setdefault("framework_inputs", {}).setdefault(FCA, {})["scope"] = scope
        return SystemManifest.model_validate(data)

    rows = _report(FCA, tmp_path, scoped())
    always = {"OVR-01", "OVR-02", "CHG-01", "INC-01", "AUD-01", "AUD-02", "GOV-01"}
    assert {rid.split(":", 1)[1] for rid in rows} == always
    # a row with an attestation stays in the report even when scoped out
    attested = scoped(_attest(f"{FCA}:PAY-01"))
    assert f"{FCA}:PAY-01" in _report(FCA, tmp_path, attested)
