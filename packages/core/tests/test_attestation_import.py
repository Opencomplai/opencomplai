"""CSV tracker import onto attestation records (T052)."""

from __future__ import annotations

import pytest
from opencomplai_core.attestation_import import parse_csv, resolve_key

HEAD = "requirement,framework,statement,attested_by,attested_at,valid_until,evidence\n"


def test_framework_mapping_prefix_column_and_default():
    assert resolve_key("Art. 4", None) == ("EU_AI_ACT", "Art. 4")
    assert resolve_key("art. 4", "") == ("EU_AI_ACT", "Art. 4")
    assert resolve_key("NIS2:Art. 20(1)", None) == ("NIS2", "NIS2:Art. 20(1)")
    assert resolve_key("Art. 20(1)", "NIS2") == ("NIS2", "NIS2:Art. 20(1)")
    assert resolve_key("EU_AI_ACT:Art. 4", None) == ("EU_AI_ACT", "Art. 4")


@pytest.mark.parametrize(
    ("req", "fw"), [("Art. 99", None), ("Art. 4", "NOPE"), ("Art. 4", "NIS2")]
)
def test_unplaceable_requirements_are_refused(req, fw):
    with pytest.raises(ValueError, match=r"."):
        resolve_key(req, fw)


def test_good_rows_become_attestations_with_evidence_and_expiry():
    text = (
        HEAD
        + 'Art. 4,,Training given,a@x.eu,2026-01-02,2027-01-01,"https://x.eu/p; docs/t.pdf"\n'
        + "Art. 20(1),NIS2,Governance approved,b@x.eu,2026-01-03T10:00:00Z,,\n"
    )
    res = parse_csv(text)
    assert res.errors == []
    first, second = res.rows
    assert (first.framework, first.key) == ("EU_AI_ACT", "Art. 4")
    assert str(first.attestation.valid_until) == "2027-01-01"
    assert [(e.kind, e.ref) for e in first.attestation.evidence] == [
        ("link", "https://x.eu/p"),
        ("file", "docs/t.pdf"),
    ]
    assert second.key == "NIS2:Art. 20(1)"
    assert second.attestation.valid_until is None


@pytest.mark.parametrize(
    ("row", "needle"),
    [
        ("Art. 4,,,a@x.eu,2026-01-02,,", "statement is empty"),
        ("Art. 4,,s,,2026-01-02,,", "attested_by is empty"),
        ("Art. 4,,s,a,yesterday,,", "attested_at"),
        ("Art. 4,,s,a,2026-01-02,soon,", "valid_until"),
        ("Art. 77,,s,a,2026-01-02,,", "takes an attestation"),
    ],
)
def test_bad_rows_name_their_line(row, needle):
    res = parse_csv(HEAD + row + "\n")
    assert res.rows == []
    assert res.errors[0].startswith("line 2:")
    assert needle in res.errors[0]


def test_header_problems_are_reported_once():
    assert "missing column" in parse_csv("requirement,statement\nArt. 4,x\n").errors[0]
    assert "unknown column" in parse_csv(HEAD.strip() + ",notes\n").errors[0]
    assert parse_csv("").errors == ["file is empty"]


def test_duplicate_policies_inside_the_file():
    rows = "Art. 4,,first,a@x.eu,2026-01-01,,\nArt. 4,,second,a@x.eu,2026-02-01,,\n"
    assert "repeats line 2" in parse_csv(HEAD + rows).errors[0]
    skip = parse_csv(HEAD + rows, on_duplicate="skip")
    assert [r.attestation.statement for r in skip.rows] == ["first"]
    assert skip.skipped == 1
    rep = parse_csv(HEAD + rows, on_duplicate="replace")
    assert [r.attestation.statement for r in rep.rows] == ["second"]


def test_duplicate_policies_against_the_manifest():
    row = HEAD + "Art. 4,,new,a@x.eu,2026-01-01,,\n"
    assert "already attested" in parse_csv(row, existing={"Art. 4"}).errors[0]
    skip = parse_csv(row, existing={"Art. 4"}, on_duplicate="skip")
    assert (skip.rows, skip.skipped) == ([], 1)
    rep = parse_csv(row, existing={"Art. 4"}, on_duplicate="replace")
    assert [r.attestation.statement for r in rep.rows] == ["new"]


def test_bom_blank_lines_and_limits():
    assert len(parse_csv("﻿" + HEAD + "\nArt. 4,,s,a,2026-01-01,,\n,,,,,,\n").rows) == 1
    long = HEAD + "Art. 4,,%s,a,2026-01-01,,\n" % ("x" * 2001)
    assert "longer than" in parse_csv(long).errors[0]
    with pytest.raises(ValueError, match="on_duplicate"):
        parse_csv(HEAD, on_duplicate="merge")
