"""Read an SBOM or a vulnerability-scan report from the repository and say whether
it is evidence: a known format, something actually listed or scanned, recent
enough, and (for a scan) within the rule the probe declares.

Standard library only. The reports are the ones CI tools already write: CycloneDX
and SPDX JSON for the SBOM; pip-audit, osv-scanner, Trivy and Grype JSON for the
scan. A file that is none of these is skipped, never guessed at. The result is
corroboration for a row that someone attests to; it never decides a row alone.

Ceilings: JSON only (no XML or tag-value); severity comes from the report (pip-audit
has none, so every pip-audit finding counts as high); with several recent scan
reports every one must pass, and a stale report is ignored once a recent one exists.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

MAX_REPORT_BYTES = 32 * 1024 * 1024
# Severities that count against a scan; "unknown" does too, so a report that does
# not say how bad a finding is never reads cleaner than it is.
_SEVERE = frozenset({"critical", "high", "unknown"})
# One day of slack for a report written in another time zone.
_FUTURE_SLACK_DAYS = 1

RULE_FIXABLE = "no_fixable_high_critical"
RULE_CLEAN = "no_high_critical"
RULES = (RULE_FIXABLE, RULE_CLEAN)
KINDS = ("sbom", "vuln_scan")


@dataclass(frozen=True)
class Assessment:
    """What the files found for one probe say. `paths` is every file that was a
    recognised report (or, when none was, the candidates); `evidenced` is true only
    when a recent, recognised report meets the rule."""

    paths: list[str]
    evidenced: bool
    detail: str


@dataclass(frozen=True)
class _Parsed:
    """One recognised report. `findings` is (severity, has_fix) per finding; None
    for an SBOM. `count` is the components listed or the targets scanned."""

    tool: str
    stamp: str | None
    count: int
    findings: list[tuple[str, bool]] | None


def today_from_env(today: date | None = None) -> date:
    """`today`, else the date in OPENCOMPLAI_NOW (tests pin it), else UTC today."""
    if today is not None:
        return today
    fixed = os.environ.get("OPENCOMPLAI_NOW")
    if fixed:
        try:
            return date.fromisoformat(fixed[:10])
        except ValueError:
            pass
    return datetime.now(UTC).date()


def _load(path: Path) -> Any:
    try:
        if path.stat().st_size > MAX_REPORT_BYTES:
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _dicts(value: Any) -> list[dict[str, Any]]:
    return [v for v in _as_list(value) if isinstance(v, dict)]


def _norm_severity(value: Any) -> str:
    text = str(value or "").strip().lower()
    if text == "moderate":
        return "medium"
    return (
        text
        if text in {"critical", "high", "medium", "low", "negligible"}
        else "unknown"
    )


def _sbom(data: Any) -> _Parsed | None:
    """CycloneDX or SPDX JSON; None when it is neither. `count` is the components
    (CycloneDX) or the packages other than the one the document describes (SPDX)."""
    if not isinstance(data, dict):
        return None
    if data.get("bomFormat") == "CycloneDX":
        meta = data.get("metadata")
        stamp = meta.get("timestamp") if isinstance(meta, dict) else None
        return _Parsed("CycloneDX", stamp, len(_dicts(data.get("components"))), None)
    version = data.get("spdxVersion")
    if isinstance(version, str) and version.startswith("SPDX-"):
        described = set(_as_list(data.get("documentDescribes")))
        for rel in _dicts(data.get("relationships")):
            if rel.get("relationshipType") == "DESCRIBES":
                described.add(rel.get("relatedSpdxElement"))
        packages = [
            p for p in _dicts(data.get("packages")) if p.get("SPDXID") not in described
        ]
        info = data.get("creationInfo")
        stamp = info.get("created") if isinstance(info, dict) else None
        return _Parsed("SPDX", stamp, len(packages), None)
    return None


def _trivy(data: dict[str, Any]) -> _Parsed | None:
    if "Results" not in data and "SchemaVersion" not in data:
        return None
    results = _dicts(data.get("Results"))
    findings = [
        (_norm_severity(v.get("Severity")), bool(v.get("FixedVersion")))
        for r in results
        for v in _dicts(r.get("Vulnerabilities"))
    ]
    return _Parsed("Trivy", _str(data.get("CreatedAt")), len(results), findings)


def _grype(data: dict[str, Any]) -> _Parsed | None:
    if "matches" not in data or not isinstance(data.get("descriptor"), dict):
        return None
    findings = []
    for match in _dicts(data["matches"]):
        vuln = match.get("vulnerability")
        vuln = vuln if isinstance(vuln, dict) else {}
        fix = vuln.get("fix")
        fix = fix if isinstance(fix, dict) else {}
        fixed = fix.get("state") == "fixed" or bool(_as_list(fix.get("versions")))
        findings.append((_norm_severity(vuln.get("severity")), fixed))
    scanned = 1 if isinstance(data.get("source"), dict) else 0
    return _Parsed(
        "Grype", _str(data["descriptor"].get("timestamp")), scanned, findings
    )


def _osv_fixed(vuln: dict[str, Any]) -> bool:
    return any(
        isinstance(event, dict) and event.get("fixed")
        for affected in _dicts(vuln.get("affected"))
        for rng in _dicts(affected.get("ranges"))
        for event in _as_list(rng.get("events"))
    )


def _osv_score_severity(score: Any) -> str:
    """CVSS base score (osv-scanner's group max_severity) as a severity word."""
    try:
        value = float(score)
    except (TypeError, ValueError):
        return "unknown"
    if value >= 9.0:
        return "critical"
    if value >= 7.0:
        return "high"
    return "medium" if value >= 4.0 else "low"


def _osv(data: dict[str, Any]) -> _Parsed | None:
    if not isinstance(data.get("results"), list):
        return None
    results = _dicts(data["results"])
    if not any("packages" in r or "source" in r for r in results) and results:
        return None
    findings = []
    packages = 0
    for result in results:
        for pkg in _dicts(result.get("packages")):
            packages += 1
            by_id: dict[str, str] = {}
            for group in _dicts(pkg.get("groups")):
                sev = _osv_score_severity(group.get("max_severity"))
                for vid in _as_list(group.get("ids")):
                    by_id[str(vid)] = sev
            for vuln in _dicts(pkg.get("vulnerabilities")):
                db = vuln.get("database_specific")
                label = _norm_severity(
                    db.get("severity") if isinstance(db, dict) else None
                )
                if label == "unknown":
                    label = by_id.get(str(vuln.get("id")), "unknown")
                findings.append((label, _osv_fixed(vuln)))
    return _Parsed("osv-scanner", None, packages, findings)


def _pip_audit(data: Any) -> _Parsed | None:
    if isinstance(data, dict) and ("bomFormat" in data or "spdxVersion" in data):
        return None  # an SBOM has a "dependencies" graph of its own
    deps = data if isinstance(data, list) else (data or {}).get("dependencies")
    if not isinstance(deps, list) or not all(
        isinstance(d, dict) and "name" in d for d in deps
    ):
        return None
    findings = [
        ("unknown", bool(_as_list(v.get("fix_versions"))))  # pip-audit has no severity
        for d in _dicts(deps)
        for v in _dicts(d.get("vulns"))
    ]
    return _Parsed("pip-audit", None, len(deps), findings)


def _str(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _vuln_scan(data: Any) -> _Parsed | None:
    if isinstance(data, list):
        return _pip_audit(data)
    if not isinstance(data, dict):
        return None
    for parser in (_grype, _trivy, _osv, _pip_audit):
        parsed = parser(data)
        if parsed is not None:
            return parsed
    return None


def _age_days(stamp: str | None, path: Path, today: date) -> tuple[int, str]:
    """(age in days, where the date came from): the report's own timestamp, else
    the file's modification date."""
    if stamp:
        try:
            return (today - date.fromisoformat(stamp[:10])).days, "dated"
        except ValueError:
            pass
    modified = datetime.fromtimestamp(path.stat().st_mtime, UTC).date()
    return (today - modified).days, "file date"


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def assess(
    kind: str,
    rule: str | None,
    max_age_days: int,
    files: list[tuple[str, Path]],
    today: date | None = None,
) -> Assessment:
    """Judge the candidate files `(repo-relative path, path)` of one probe.

    kind `sbom`: evidenced when a recent CycloneDX or SPDX file lists at least one
    component. kind `vuln_scan`: evidenced when at least one recent, recognised
    report scanned something and every recent report meets `rule`
    (`no_fixable_high_critical`: no critical, high or unrated finding that has a fix;
    `no_high_critical`: no such finding at all).
    """
    if kind not in KINDS or (kind == "vuln_scan" and rule not in RULES):
        raise ValueError(f"unknown report check {kind!r} / {rule!r}")
    now = today_from_env(today)
    parse = _sbom if kind == "sbom" else _vuln_scan
    noun = "SBOM" if kind == "sbom" else "vulnerability-scan report"
    recognised: list[tuple[str, _Parsed, int, str]] = []
    for rel, path in files:
        parsed = parse(_load(path))
        if parsed is not None:
            age, source = _age_days(parsed.stamp, path, now)
            recognised.append((rel, parsed, age, source))
    if not recognised:
        return Assessment(
            [rel for rel, _ in files],
            False,
            f"none of {_plural(len(files), 'candidate file')} is a recognised {noun} "
            + (
                "(CycloneDX or SPDX JSON)"
                if kind == "sbom"
                else "(pip-audit, osv-scanner, Trivy or Grype JSON)"
            ),
        )
    paths = [rel for rel, *_ in recognised]
    fresh = [r for r in recognised if -_FUTURE_SLACK_DAYS <= r[2] <= max_age_days]
    if not fresh:
        rel, parsed, age, source = min(recognised, key=lambda r: abs(r[2]))
        why = (
            f"dated {-age} day(s) in the future"
            if age < 0
            else f"{age} days old by its {source}, limit {max_age_days}"
        )
        return Assessment(paths, False, f"{rel} ({parsed.tool}) is not recent: {why}")
    parts: list[str] = []
    goods: list[bool] = []
    for rel, parsed, age, source in fresh:
        if kind == "sbom":
            good = parsed.count > 0
            parts.append(
                f"{rel} ({parsed.tool}, {age} days old by its {source}) lists "
                + _plural(parsed.count, "component")
            )
        else:
            assert parsed.findings is not None
            severe = [f for f in parsed.findings if f[0] in _SEVERE]
            fixable = [f for f in severe if f[1]]
            counted = fixable if rule == RULE_FIXABLE else severe
            good = parsed.count > 0 and not counted
            what = (
                f"{_plural(len(severe), 'high, critical or unrated finding')}, "
                f"{len(fixable)} with a fix"
            )
            if parsed.count == 0:
                what = "nothing scanned"
            parts.append(
                f"{rel} ({parsed.tool}, {age} days old by its {source}): {what}"
            )
        goods.append(good)
    stale = len(recognised) - len(fresh)
    if stale:
        parts.append(f"{_plural(stale, 'older report')} ignored")
    # One good SBOM is enough; every recent scan report has to pass.
    ok = any(goods) if kind == "sbom" else all(goods)
    return Assessment(paths, ok, "; ".join(parts))
