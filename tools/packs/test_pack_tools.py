"""Tests for the pack tools: canonical pack writer against the tracked pack data."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import packfmt

PACK_DIR = (
    Path(__file__).resolve().parents[2] / "packages/core/src/opencomplai_core/packs"
)

PACKS = [
    "iso_27001",
    "soc_2",
    "nis2",
    "dora",
    "eba",
    "eiopa_ai",
    "gdpr",
    "cra",
    "etsi_en_304_223",
    "iso_42005",
    "iso_23894",
    "uk_agentic",
    "owasp_llm_top10",
    "owasp_agentic_top10",
    "us_colorado_admt",
    "us_nyc_ll144",
    "us_ccpa_admt",
    "iso_27701",
    "us_ccpa",
    "uk_fca_ai_controls",
]
KEYS = {
    "iso_27001": "ISO_IEC_27001",
    "soc_2": "SOC_2",
    "nis2": "NIS2",
    "dora": "DORA",
    "eba": "EBA",
    "eiopa_ai": "EIOPA_AI",
    "gdpr": "GDPR",
    "cra": "CRA",
    "etsi_en_304_223": "ETSI_EN_304_223",
    "iso_42005": "ISO_IEC_42005",
    "iso_23894": "ISO_IEC_23894",
    "iso_42001": "ISO_IEC_42001",
    "uk_agentic": "UK_AGENTIC",
    "owasp_llm_top10": "OWASP_LLM_TOP10",
    "owasp_agentic_top10": "OWASP_AGENTIC_TOP10",
    "us_colorado_admt": "US_COLORADO_ADMT",
    "us_nyc_ll144": "US_NYC_LL144",
    "us_ccpa_admt": "US_CCPA_ADMT",
    "iso_27701": "ISO_27701",
    "us_ccpa": "US_CCPA",
    "uk_fca_ai_controls": "UK_FCA_AI_CONTROLS",
}


@pytest.mark.parametrize("name", [*PACKS, "iso_42001"])
def test_dump_round_trips(name):
    text = (PACK_DIR / KEYS[name] / "requirements.json").read_text(encoding="utf-8")
    assert packfmt.dump(json.loads(text)) == text


def test_uk_agentic_requirements_match_the_mappings_yaml():
    import gen_uk_agentic

    assert gen_uk_agentic.main(["--check"]) == 0


def test_uk_warning_codes_match_the_frozen_mappings_list():
    """The engine's enum order is the Compliance Expert's frozen list
    (framework-mappings.yaml warning_codes.beta_0_17_0, spec section 0.6)."""
    import yaml
    from opencomplai_core.uk_agentic import FAIL_CODES, WARNING_CODES

    src = Path(__file__).resolve().parent / "uk_agentic" / "framework-mappings.yaml"
    frozen = yaml.safe_load(src.read_text(encoding="utf-8"))["warning_codes"]
    assert list(WARNING_CODES) == list(frozen["beta_0_17_0"])
    assert "mechanism_not_allowed" in FAIL_CODES
    assert "mechanism_not_allowed" not in WARNING_CODES


def test_uk_warning_codes_match_the_design_copy_table():
    """warning-codes.json (Designer copy table, a copy of
    uk-agentic-design/warning-codes.json) lists the same 30 codes in the same
    order, and the same GA-only codes, as the mappings YAML and the engine."""
    import yaml
    from opencomplai_core.uk_agentic import WARNING_CODES

    here = Path(__file__).resolve().parent / "uk_agentic"
    design = json.loads((here / "warning-codes.json").read_text(encoding="utf-8"))
    frozen = yaml.safe_load(
        (here / "framework-mappings.yaml").read_text(encoding="utf-8")
    )["warning_codes"]
    beta = sorted(design["beta_0_17_0"], key=lambda c: c["order"])
    assert [c["code"] for c in beta] == list(WARNING_CODES)
    assert [c["code"] for c in beta] == list(frozen["beta_0_17_0"])
    assert sorted(c["code"] for c in design["ga_only"]) == sorted(frozen["ga_only"])
    assert not {c["code"] for c in design["ga_only"]} & set(WARNING_CODES)


def test_uk_fail_codes_match_the_design_copy_table():
    """fail-codes.json (Designer copy table, a copy of
    uk-agentic-design/fail-codes.json) lists the same 19 codes in the same
    order as the engine's FAIL_CODES, numbered 1..n."""
    from opencomplai_core.uk_agentic import FAIL_CODES

    here = Path(__file__).resolve().parent / "uk_agentic"
    design = json.loads((here / "fail-codes.json").read_text(encoding="utf-8"))
    rows = design["beta_0_17_0"]
    assert [c["code"] for c in rows] == list(FAIL_CODES)
    assert [c["order"] for c in rows] == list(range(1, len(FAIL_CODES) + 1))
    assert len({c["code"] for c in rows}) == len(rows)


def test_uk_show_when_constant_matches_the_mappings_yaml():
    import gen_uk_agentic
    from opencomplai_core.uk_agentic import UK_SHOW_WHEN

    yaml_rules = {
        ref: frozenset(rule["action_class"])
        for ref, rule in gen_uk_agentic.show_when().items()
    }
    assert UK_SHOW_WHEN == yaml_rules


def test_uk_limit_copy_and_messages_name_no_currency():
    """Compliance (27 Nov): limit_* copy and any engine text about a limit must not
    imply GBP or any currency (limits are unit-free numbers)."""
    import re

    here = Path(__file__).resolve().parent / "uk_agentic"
    design = json.loads((here / "warning-codes.json").read_text(encoding="utf-8"))
    currency = re.compile(
        r"(?i)\b(gbp|usd|eur|pounds?|sterling|dollars?|euros?)\b|[£$€]"
    )
    limit_rows = [c for c in design["beta_0_17_0"] if "limit" in c["code"]]
    assert {c["code"] for c in limit_rows} >= {
        "limit_implausible",
        "limit_unresolved",
        "limit_key_nonstandard",
        "limit_zero",
        "count_limit_only",
        "no_gate_no_limit",
    }
    for c in limit_rows:
        for key in ("label", "detail"):
            text = re.sub(r"`[^`]*`", "", c.get(key, ""))  # `${...}` is code
            assert not currency.search(text), (c["code"], key, c[key])
    src = (
        Path(__file__).resolve().parents[2]
        / "packages/core/src/opencomplai_core/uk_agentic.py"
    ).read_text(encoding="utf-8")
    prose = [t for t in re.findall(r'"([^"\n]*limit[^"\n]*)"', src) if " " in t]
    assert prose  # the scan is live
    for literal in prose:
        assert not currency.search(literal), literal
