"""Read a CSV tracker into attestation records (T052, first cut).

Pure: text in, rows and errors out; the caller decides what to write. Columns,
framework id mapping and duplicate handling are specified in
``docs/src/reference/evidence-import-format.md``. CSV only: spreadsheet files
(.xlsx) are a later step and would need a safe reader (defusedxml).

Nothing here invents a statement: every record carries the text, person and date
from the file, and the existing ``Attestation`` model validates it.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

from pydantic import ValidationError

from opencomplai_core.frameworks import EU_AI_ACT, FRAMEWORKS, attestable_ids
from opencomplai_core.models import Attestation, AttestationEvidence

MAX_ROWS = 5000
MAX_BYTES = 2 * 1024 * 1024
MAX_STATEMENT = 2000
REQUIRED = ("requirement", "statement", "attested_by", "attested_at")
OPTIONAL = ("framework", "valid_until", "evidence")
DUPLICATE_POLICIES = ("error", "skip", "replace")


@dataclass(frozen=True)
class ImportRow:
    line: int
    framework: str
    key: str  # the key framework_inputs.<framework>.attested takes
    attestation: Attestation


@dataclass
class ImportResult:
    rows: list[ImportRow] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    skipped: int = 0  # duplicates dropped by the policy


def resolve_key(requirement: str, framework: str | None) -> tuple[str, str]:
    """``(framework, key)`` for a requirement cell; ValueError when it cannot be placed.

    A ``FW:`` prefix in the cell wins; else the ``framework`` column; else EU_AI_ACT.
    The key must be one the framework takes an attestation for (case-insensitive,
    the canonical spelling is returned)."""
    requirement = requirement.strip()
    head, sep, _ = requirement.partition(":")
    if sep and head in FRAMEWORKS:
        fw = head
        key = requirement.partition(":")[2].strip() if fw == EU_AI_ACT else requirement
    else:
        fw = (framework or "").strip() or EU_AI_ACT
        if fw not in FRAMEWORKS:
            raise ValueError(f"unknown framework {fw!r}")
        key = requirement if fw == EU_AI_ACT else f"{fw}:{requirement}"
    known = {k.casefold(): k for k in attestable_ids(fw)}
    if key.casefold() not in known:
        raise ValueError(f"{key!r} is not a {fw} requirement that takes an attestation")
    return fw, known[key.casefold()]


def _evidence(cell: str) -> list[AttestationEvidence]:
    out = []
    for ref in (r.strip() for r in cell.split(";")):
        if ref:
            kind: Literal["link", "file"] = (
                "link" if ref.lower().startswith(("http://", "https://")) else "file"
            )
            out.append(AttestationEvidence(kind=kind, ref=ref))  # type: ignore[call-arg]
    return out


def _row(line: int, cells: dict[str, str]) -> ImportRow:
    fw, key = resolve_key(cells["requirement"], cells.get("framework"))
    for col in ("statement", "attested_by", "attested_at"):
        if not cells[col].strip():
            raise ValueError(f"{col} is empty")
    if len(cells["statement"]) > MAX_STATEMENT:
        raise ValueError(f"statement is longer than {MAX_STATEMENT} characters")
    at = cells["attested_at"].strip()
    try:
        datetime.fromisoformat(at)
    except ValueError:
        raise ValueError(f"attested_at {at!r} is not an ISO 8601 date") from None
    until = (cells.get("valid_until") or "").strip()
    try:
        valid_until = date.fromisoformat(until) if until else None
    except ValueError:
        raise ValueError(f"valid_until {until!r} is not a YYYY-MM-DD date") from None
    att = Attestation(  # type: ignore[call-arg]
        statement=cells["statement"].strip(),
        attested_by=cells["attested_by"].strip(),
        attested_at=at,
        valid_until=valid_until,
        evidence=_evidence(cells.get("evidence") or ""),
    )
    return ImportRow(line, fw, key, att)


def parse_csv(
    text: str,
    *,
    existing: set[str] | None = None,
    on_duplicate: str = "error",
) -> ImportResult:
    """Parse CSV text. ``existing`` holds the keys already attested in the manifest.

    A duplicate is a key seen earlier in the file or already in ``existing``:
    ``error`` reports it, ``skip`` keeps the earlier record (the manifest's, or the
    file's first), ``replace`` keeps the later one (the file's last)."""
    if on_duplicate not in DUPLICATE_POLICIES:
        raise ValueError(f"on_duplicate must be one of {', '.join(DUPLICATE_POLICIES)}")
    existing = existing or set()
    res = ImportResult()
    if len(text.encode("utf-8")) > MAX_BYTES:
        res.errors.append(f"file is larger than {MAX_BYTES} bytes")
        return res
    reader = csv.reader(io.StringIO(text.lstrip("﻿")))
    header = next(reader, None)
    if header is None:
        res.errors.append("file is empty")
        return res
    names = [h.strip().lower() for h in header]
    missing = [c for c in REQUIRED if c not in names]
    unknown = [n for n in names if n and n not in (*REQUIRED, *OPTIONAL)]
    if missing:
        res.errors.append(f"missing column(s): {', '.join(missing)}")
    if unknown:
        res.errors.append(f"unknown column(s): {', '.join(unknown)}")
    if res.errors:
        return res

    seen: dict[str, int] = {}  # key -> index in res.rows
    for n, record in enumerate(reader, start=2):
        if not any(c.strip() for c in record):
            continue
        if n - 1 > MAX_ROWS:
            res.errors.append(f"more than {MAX_ROWS} rows")
            break
        cells = dict(zip(names, record, strict=False))
        for col in (*REQUIRED, *OPTIONAL):
            cells.setdefault(col, "")
        try:
            row = _row(n, cells)
        except (ValueError, ValidationError) as exc:
            res.errors.append(f"line {n}: {str(exc).splitlines()[0]}")
            continue
        if row.key in existing and row.key not in seen:
            if on_duplicate == "error":
                res.errors.append(
                    f"line {n}: {row.key!r} is already attested in the manifest"
                )
            elif on_duplicate == "skip":
                res.skipped += 1
            else:
                seen[row.key] = len(res.rows)
                res.rows.append(row)
        elif row.key in seen:
            if on_duplicate == "error":
                res.errors.append(
                    f"line {n}: {row.key!r} repeats line {res.rows[seen[row.key]].line}"
                )
            elif on_duplicate == "skip":
                res.skipped += 1
            else:
                res.rows[seen[row.key]] = row
                res.skipped += 1
        else:
            seen[row.key] = len(res.rows)
            res.rows.append(row)
    return res
