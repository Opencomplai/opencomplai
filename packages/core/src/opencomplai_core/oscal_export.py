"""OSCAL 1.1.2 assessment-results export of a compliance artifact.

A pure function of the artifact (no clock, no I/O): one ``results`` entry per
framework, one finding per requirement row. Rows that do not apply or are
excluded sit under ``exclude-controls`` and get no finding. OSCAL refuses empty
arrays and empty or padded strings, so those fields are left out. The tests
validate the output against the official NIST JSON schema; this module does not.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

OSCAL_VERSION = "1.1.2"
PROP_NS = "https://opencomplai.com/ns/oscal"
EU_KEY = "EU_AI_ACT"
_NO_RATIONALE = "No rationale recorded."
_SATISFIED = "satisfied"
_NOT_SATISFIED = "not-satisfied"
_NON_TOKEN = re.compile(r"[^a-z0-9]+")


def control_token(requirement_id: str) -> str:
    """Lower-case, runs of characters outside a-z and 0-9 become one '-'."""
    return _NON_TOKEN.sub("-", requirement_id.lower()).strip("-")


def _state(status: str) -> str:
    return _SATISFIED if status == "met" else _NOT_SATISFIED


def _props(values: dict[str, Any]) -> list[dict[str, str]]:
    """One prop per non-blank value, on one line (OSCAL's string type)."""
    lines = {name: " ".join(str(value).split()) for name, value in values.items()}
    return [
        {"name": name, "ns": PROP_NS, "value": line}
        for name, line in lines.items()
        if line
    ]


def _timestamp(*candidates: Any) -> str:
    """The first candidate with a date, a time and a UTC offset, in UTC."""
    for value in candidates:
        try:
            parsed = datetime.fromisoformat(value)
        except (TypeError, ValueError):
            continue
        if parsed.tzinfo is not None:
            return parsed.astimezone(UTC).isoformat().replace("+00:00", "Z")
    raise ValueError("artifact has no timestamp with a UTC offset; run check again")


def _text(value: Any, default: str = "") -> str:
    return value if isinstance(value, str) and value else default


def _enum_value(value: Any) -> str:
    return str(getattr(value, "value", value))


def _finding(
    row: dict[str, Any], make_uuid: Callable[[str], str], path: str
) -> dict[str, Any]:
    req = _text(row.get("article"))
    status = _enum_value(row.get("status", "unverified"))
    return {
        "uuid": make_uuid(path),
        "title": req,
        "description": _text(row.get("rationale"), _NO_RATIONALE),
        "target": {
            "type": "objective-id",
            "target-id": control_token(req),
            "status": {"state": _state(status)},
        },
        "props": _props(
            {
                "opencomplai-status": status,
                "requirement-id": req,
                "source": _enum_value(row.get("source", "")),
                "confidence-label": _enum_value(row.get("confidence_label", "")),
                "evidence-ref": row.get("evidence_ref", ""),
            }
        ),
    }


def _selection(tokens: list[str], skipped: dict[str, str]) -> dict[str, Any]:
    """The assessed and left-out controls. OSCAL has no reason field on a single
    control, so the reasons go in the selection's remarks."""
    selection: dict[str, Any] = {}
    if tokens:
        selection["include-controls"] = [{"control-id": t} for t in tokens]
    if skipped:
        rows = sorted(skipped.items())
        selection["exclude-controls"] = [
            {"control-id": control_token(rid)} for rid, _ in rows
        ]
        selection["remarks"] = "Not applicable or excluded:\n\n" + "\n".join(
            f"- {rid}: {reason}" for rid, reason in rows
        )
    return selection


def build_assessment_results(artifact: dict[str, Any]) -> dict[str, Any]:
    """Build the OSCAL document; raises ValueError when there is no gap report."""
    gap = artifact.get("gap_report")
    reports = artifact.get("framework_reports") or {}
    # `check` leaves gap_report out when the run does not target the EU AI Act.
    has_eu = isinstance(gap, dict)
    if not has_eu and not reports:
        raise ValueError("artifact has no gap report; run check --with-gaps")
    if not isinstance(gap, dict):
        gap = {}
    system_id = str(artifact.get("system_id") or gap.get("system_id") or "")
    commit_ref = str(artifact.get("commit_ref") or gap.get("commit_ref") or "")
    stamp = _timestamp(artifact.get("timestamp"), gap.get("generated_at"))
    version = _text(artifact.get("rule_set_version")).strip() or "unknown"

    def make_uuid(path: str) -> str:
        name = f"opencomplai:{system_id}:{commit_ref}:{path}"
        return str(uuid.uuid5(uuid.NAMESPACE_URL, name))

    frameworks: list[tuple[str, str, dict[str, Any], dict[str, str]]] = (
        [(EU_KEY, "EU AI Act", gap, {})] if has_eu else []
    )
    for key in sorted(reports):
        if key == EU_KEY and has_eu:
            continue  # the same rows as gap_report
        fr = reports[key]
        report = fr.get("report") if isinstance(fr, dict) else None
        if not isinstance(report, dict):
            continue
        frameworks.append(
            (key, _text(fr.get("label"), key), report, dict(fr.get("excluded") or {}))
        )
    if not frameworks:  # OSCAL refuses an empty results list
        raise ValueError("artifact has no gap report; run check --with-gaps")

    results: list[dict[str, Any]] = []
    for key, label, report, excluded in frameworks:
        rpath = f"results/{key}"
        rows = [r for r in report.get("articles") or [] if isinstance(r, dict)]
        skipped = dict(report.get("not_applicable") or {})
        skipped.update(excluded)
        tokens = [control_token(_text(r.get("article"))) for r in rows]
        result: dict[str, Any] = {
            "uuid": make_uuid(rpath),
            "title": f"{label} assessment",
            "description": (
                f"{label}: {len(rows)} requirement rows assessed, "
                f"{len(skipped)} not applicable or excluded."
            ),
            "start": stamp,
            "reviewed-controls": {"control-selections": [_selection(tokens, skipped)]},
        }
        if rows:
            result["findings"] = [
                _finding(r, make_uuid, f"{rpath}/findings/{i}")
                for i, r in enumerate(rows)
            ]
        results.append(result)

    # OSCAL requires a plan reference; a "#uuid" must point into back-matter.
    no_plan = make_uuid("no-assessment-plan")
    return {
        "assessment-results": {
            "uuid": make_uuid("assessment-results"),
            "metadata": {
                "title": f"OpenComplAI assessment results for {system_id}",
                "last-modified": stamp,
                "version": version,
                "oscal-version": OSCAL_VERSION,
            },
            "import-ap": {"href": f"#{no_plan}"},
            "results": results,
            "back-matter": {
                "resources": [
                    {
                        "uuid": no_plan,
                        "title": "No assessment plan",
                        "description": "No OSCAL assessment plan exists for this run.",
                    }
                ]
            },
        }
    }


def to_json(document: dict[str, Any]) -> str:
    return json.dumps(document, indent=2, sort_keys=True) + "\n"
