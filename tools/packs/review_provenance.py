"""Match an external reviewer's mapping verdicts to pack rows and clear their review flag.

    python tools/packs/review_provenance.py <verdicts.json> <apply-log.json>           # dry run, prints counts
    python tools/packs/review_provenance.py <verdicts.json> <apply-log.json> --write   # writes the
        provenance file and sets needs_founder_review false on the matched rows

A verdict is one reviewer decision on one crosswalk row: a framework control id with its EU AI
Act article links. It qualifies when it is OK, or a change whose apply-log entry is "applied"; any "declined" or
"parked" entry disqualifies it, whatever the verdict (an OK may carry a declined request).
A pack row is cleared only when every verdict on it qualifies and is current (not stale, no
flags). Declined, parked, unlogged, duplicate and stale verdicts leave the row flagged.
Verdicts carry no EU AI Act article field, so rows are matched by sheet and control id only; the
article links of the applied change verdicts were checked by hand against the pack rows.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))

import packfmt

REPO = Path(__file__).resolve().parents[2]
PACKS = REPO / "packages/core/src/opencomplai_core/packs"
PROVENANCE = Path(__file__).with_name("review_provenance.json")
SOURCE = "external mapping review, workbook v4, 9 Nov 2026"
SHEET_PACK = {
    "NIST AI RMF": "NIST_AI_RMF",
    "ISO 42001": "ISO_IEC_42001",
    "ISO 27090": "ISO_IEC_27090",
}


def verdict_id(v: dict[str, Any]) -> str:
    return f"{v['sheet']}:{v['id']}"


def qualifies(v: dict[str, Any], log: dict[tuple[str, str], str]) -> bool:
    if v.get("stale") or v.get("flags"):
        return False
    status = log.get((v["sheet"], v["id"]))
    if status in (
        "declined",
        "parked",
    ):  # an OK with a declined or parked ask stays flagged
        return False
    return v.get("verdict") == "ok" or (
        v.get("verdict") == "change" and status == "applied"
    )


def match(
    verdicts: list[dict[str, Any]],
    entries: list[dict[str, Any]],
    pack_rows: dict[str, set[str]],
) -> dict[str, list[str]]:
    """Pack row id -> verdict ids that clear it. pack_rows: pack key -> its row ids."""
    log = {(e["sheet"], e["id"]): e["status"] for e in entries}
    by_row: dict[str, list[dict[str, Any]]] = {}
    for v in verdicts:
        pack = SHEET_PACK.get(v["sheet"])
        rid = f"{pack}:{v['id']}"
        if pack and rid in pack_rows.get(pack, ()):  # unknown control: no match
            by_row.setdefault(rid, []).append(v)
    out: dict[str, list[str]] = {}
    for rid, vs in by_row.items():
        keys = [verdict_id(v) for v in vs]
        if len(set(keys)) != len(keys):  # ambiguous: the same mapping judged twice
            continue
        if all(qualifies(v, log) for v in vs):
            out[rid] = keys
    return out


def load_pack_rows() -> dict[str, dict[str, Any]]:
    return {
        k: json.loads((PACKS / k / "requirements.json").read_text(encoding="utf-8"))
        for k in SHEET_PACK.values()
    }


def run(verdicts_path: Path, log_path: Path, write: bool) -> dict[str, list[str]]:
    v = json.loads(verdicts_path.read_text(encoding="utf-8"))["rows"]
    e = json.loads(log_path.read_text(encoding="utf-8"))
    entries = e["entries"] if isinstance(e, dict) else e
    packs = load_pack_rows()
    cleared = match(v, entries, {k: set(r) for k, r in packs.items()})
    if write:
        PROVENANCE.write_text(
            packfmt.dump({"source": SOURCE, "rows": dict(sorted(cleared.items()))}),
            encoding="utf-8",
            newline="\n",
        )
        for k, rows in packs.items():
            for rid in rows:
                if rid in cleared:
                    rows[rid]["needs_founder_review"] = False
            (PACKS / k / "requirements.json").write_text(
                packfmt.dump(rows), encoding="utf-8", newline="\n"
            )
    return cleared


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("verdicts", type=Path)
    ap.add_argument("log", type=Path)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    cleared = run(a.verdicts, a.log, a.write)
    for pack in SHEET_PACK.values():
        print(pack, sum(r.startswith(pack + ":") for r in cleared))
    return 0


if __name__ == "__main__":
    sys.exit(main())
