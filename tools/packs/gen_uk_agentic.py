"""Generate packs/UK_AGENTIC/requirements.json from the Compliance mappings YAML.

Usage (from the repo root):
  uv run python tools/packs/gen_uk_agentic.py          # write
  uv run python tools/packs/gen_uk_agentic.py --check  # exit 1 when stale

Source: tools/packs/uk_agentic/framework-mappings.yaml (the Compliance Expert's
file, copied at the freeze). Rows are copied in YAML order with the keys
`validate_pack.FIELDS` allows; the top-level keys (schema_version, gate_default,
pack_json, eu_ai_act_detail) are read here but never copied (engineering review
D-34/D-35). `uk_mappings` entries become `{label, title, ref, condition?}` (spec
amendment 11:34): an entry with `verified: false` is dropped (never displayed
anywhere), and a `strength: contextual` entry carries its scope as the optional
`condition` display string. The other YAML metadata (applies_to, strength,
verified, legal_review, show_when, display) is not copied. Output is the canonical pack text (`packfmt.dump`), so `--check` is a byte comparison.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packfmt

REPO = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).resolve().parent / "uk_agentic" / "framework-mappings.yaml"
TARGET = REPO / "packages/core/src/opencomplai_core/packs/UK_AGENTIC/requirements.json"

ROW_KEYS = (
    "title",
    "note",
    "default_ttl_days",
    "sources",
    "eu_ai_act",
    "source",
    "confidence",
    "needs_founder_review",
    "evidence_class",
    "own_wording",
    "fail_capable",
    "severity",
    "gate_questions",
    "uk_mappings",
)


def _mapping(entry: dict) -> dict | None:
    """One pack entry, or None for an unverified reference."""
    if entry.get("verified") is not True:
        return None
    out = {
        "label": entry["label"],
        "title": entry.get("title", entry.get("text")),
        "ref": entry["ref"],
    }
    condition = entry.get("condition")
    if entry.get("strength") == "contextual" or condition:
        if not condition:
            raise ValueError(f"contextual mapping without a condition: {entry['ref']}")
        out["condition"] = condition
    return out


def show_when(source: Path = SOURCE) -> dict[str, dict]:
    """ref -> show_when for the verified entries that carry one (the CLI report's
    UK_SHOW_WHEN constant must equal this; test_pack_tools checks it)."""
    doc = yaml.safe_load(source.read_text(encoding="utf-8"))
    out: dict[str, dict] = {}
    for row in doc["rows"].values():
        for m in row.get("uk_mappings", []):
            if m.get("verified") is True and m.get("show_when"):
                out[m["ref"]] = m["show_when"]
    return out


def build(source: Path = SOURCE) -> dict:
    doc = yaml.safe_load(source.read_text(encoding="utf-8"))
    rows: dict[str, dict] = {}
    for rid, row in doc["rows"].items():
        kept = {k: row[k] for k in ROW_KEYS if k in row}
        if "uk_mappings" in kept:
            kept["uk_mappings"] = [
                m for m in map(_mapping, kept["uk_mappings"]) if m is not None
            ]
        rows[rid] = kept
    return rows


def render(rows: dict) -> str:
    return packfmt.dump(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--check", action="store_true", help="exit 1 when stale")
    args = ap.parse_args(argv)
    text = render(build())
    if args.check:
        current = TARGET.read_text(encoding="utf-8") if TARGET.is_file() else ""
        if current != text:
            print(f"{TARGET} is stale; run tools/packs/gen_uk_agentic.py")
            return 1
        print(f"OK {TARGET.name}")
        return 0
    TARGET.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
