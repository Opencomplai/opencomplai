"""Cross-framework links (round FWMAP): every link resolves, and the NIST,
ISO/IEC 42001 and ISO/IEC 27090 data files agree with each other."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

from opencomplai_core.frameworks import FRAMEWORKS, load_requirements_map
from opencomplai_core.nist_ai_rmf_subcategories import get_subcategories

EU = {
    k
    for k in load_requirements_map(FRAMEWORKS["EU_AI_ACT"].requirements)
    if not k.startswith("_")
}
ISO42 = load_requirements_map(FRAMEWORKS["ISO_IEC_42001"].requirements)
ISO27 = load_requirements_map(FRAMEWORKS["ISO_IEC_27090"].requirements)
NIST = get_subcategories()


def test_counts():
    assert (len(NIST), len(ISO42), len(ISO27)) == (72, 65, 31)


def test_every_link_resolves():
    for sid, entry in NIST.items():
        assert {a for a, _ in entry.eu_ai_act} <= EU, sid
        assert set(entry.iso_42001) <= set(ISO42), sid
        assert set(entry.iso_27090) <= set(ISO27), sid
    for rows, own in ((ISO42, "iso_27090"), (ISO27, "iso_42001")):
        other = ISO27 if own == "iso_27090" else ISO42
        for rid, row in rows.items():
            assert set(row["eu_ai_act"]) <= EU, rid
            assert set(row["nist_ai_rmf"]) <= set(NIST), rid
            assert set(row[own]) <= set(other), rid


def test_links_agree_in_both_directions():
    for sid, entry in NIST.items():
        for rid in ISO42:
            assert (rid in entry.iso_42001) == (sid in ISO42[rid]["nist_ai_rmf"]), (
                sid,
                rid,
            )
        for rid in ISO27:
            assert (rid in entry.iso_27090) == (sid in ISO27[rid]["nist_ai_rmf"]), (
                sid,
                rid,
            )
    for rid42, row42 in ISO42.items():
        for rid27, row27 in ISO27.items():
            assert (rid27 in row42["iso_27090"]) == (rid42 in row27["iso_42001"]), (
                rid42,
                rid27,
            )


ISO_27001_ANNEX_A = re.compile(
    r"A\.(5\.([1-9]|[12][0-9]|3[0-7])|6\.[1-8]|7\.([1-9]|1[0-4])|8\.([1-9]|[12][0-9]|3[0-4]))"
)
SOC2 = re.compile(r"(CC[1-9]\.[1-9]|A1\.[1-3]|C1\.[12]|PI1\.[1-5]|P[1-8]\.[1-6])")


def test_iso_27090_anchors_are_well_formed_ids():
    for rid, row in ISO27.items():
        assert all(ISO_27001_ANNEX_A.fullmatch(a) for a in row["iso_27001"]), rid
        assert all(SOC2.fullmatch(c) for c in row["soc2"]), rid


def test_mappings_page_is_up_to_date():
    script = (
        Path(__file__).resolve().parents[3]
        / "scripts"
        / "generate_framework_mappings_doc.py"
    )
    result = subprocess.run(
        [sys.executable, str(script), "--check"], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stdout


def _render() -> str:
    spec = importlib.util.spec_from_file_location(
        "generate_framework_mappings_doc",
        Path(__file__).resolve().parents[3]
        / "scripts"
        / "generate_framework_mappings_doc.py",
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.render()


def test_mappings_page_has_one_section_per_registry_key_and_review_columns():
    text = _render()
    for key in FRAMEWORKS:
        assert text.count(f"Key `{key}`.") == 1, key
    headers = [
        ln for ln in text.splitlines() if ln.startswith(("| Id |", "| Subcategory |"))
    ]
    assert len(headers) == len(FRAMEWORKS)
    for header in headers:
        assert "Evidence class" in header, header
        assert "Review" in header, header


def test_every_nist_subcategory_has_a_mapping_decision():
    """Each subcategory either re-projects EU AI Act evidence or says why not."""
    for sid, entry in NIST.items():
        assert entry.mapping_note.strip(), sid
        assert len({a for a, _ in entry.eu_ai_act}) == len(entry.eu_ai_act), sid


def test_attestation_led_lead_in_matches_how_unattested_rows_read() -> None:
    """The mappings page is generated; the lead-in after each Key must not claim that
    every row reads Unverified until attested when the pack has hybrid or machine rows
    (those read Missing or Partial once a check has run). UK_AGENTIC is not attestable."""
    text = _render()
    false = "every row reads Unverified until attested"
    for key, pack in FRAMEWORKS.items():
        if not pack.requirements:
            continue
        rows = load_requirements_map(pack.requirements)
        block = text.split(f"Key `{key}`.", 1)[1].split("Key `", 1)[0]
        first = block.splitlines()[0]
        from_evidence = any(
            r.get("evidence_class") in ("hybrid", "machine") for r in rows.values()
        )
        if key == "UK_AGENTIC":
            assert "not by an attestation" in first, first
            assert false not in first
            continue
        if from_evidence:
            assert false not in first, (key, first)
            # Packs in the generated "else" section (not ISO 42001 / 27090, which have
            # no lead-in today) must spell out Missing or Partial.
            if first:
                assert "Missing or Partial" in first, (key, first)
        elif first:
            assert false in first, (key, first)
