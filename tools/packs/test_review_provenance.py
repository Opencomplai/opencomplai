"""The provenance matcher clears only rows the reviewer confirmed."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import review_provenance as rp

ROWS = {"NIST_AI_RMF": {f"NIST_AI_RMF:{i}" for i in ("A", "B", "C", "D", "E")}}


def v(i, verdict="ok", **kw):
    return {
        "sheet": "NIST AI RMF",
        "id": i,
        "verdict": verdict,
        "stale": False,
        "flags": [],
        **kw,
    }


def log(i, status):
    return {"sheet": "NIST AI RMF", "id": i, "status": status}


def test_ok_and_applied_clear_declined_parked_and_unlogged_do_not():
    verdicts = [
        v("A"),
        v("B", "change"),
        v("C", "change"),
        v("D", "change"),
        v("E", "change"),
    ]
    entries = [log("B", "applied"), log("C", "declined"), log("D", "parked")]
    out = rp.match(verdicts, entries, ROWS)
    assert out == {
        "NIST_AI_RMF:A": ["NIST AI RMF:A"],
        "NIST_AI_RMF:B": ["NIST AI RMF:B"],
    }


def test_ok_with_declined_or_parked_request_stays_flagged():
    out = rp.match(
        [v("A"), v("B"), v("C")],
        [log("A", "declined"), log("B", "parked"), log("C", "applied")],
        ROWS,
    )
    assert list(out) == ["NIST_AI_RMF:C"]


def test_stale_duplicate_and_unknown_stay_flagged():
    verdicts = [v("A", stale=True), v("B"), v("B"), v("ZZ")]
    assert rp.match(verdicts, [], ROWS) == {}


def test_committed_provenance_matches_the_packs():
    prov = json.loads(rp.PROVENANCE.read_text(encoding="utf-8"))
    assert prov["source"].startswith("external mapping review")
    for rid, vids in prov["rows"].items():
        key = rid.split(":", 1)[0]
        row = json.loads(
            (rp.PACKS / key / "requirements.json").read_text(encoding="utf-8")
        )[rid]
        assert row["needs_founder_review"] is False
        assert vids
    for key in rp.SHEET_PACK.values():
        rows = json.loads(
            (rp.PACKS / key / "requirements.json").read_text(encoding="utf-8")
        )
        for rid, row in rows.items():
            assert (row["needs_founder_review"] is False) == (rid in prov["rows"])
