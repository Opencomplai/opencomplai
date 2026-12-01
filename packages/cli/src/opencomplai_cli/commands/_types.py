"""Shared enums for the CLI commands."""

from __future__ import annotations

from enum import StrEnum


class OutputFormat(StrEnum):
    """CLI output format."""

    human = "human"
    json = "json"


class FailOnLevel(StrEnum):
    """Opt-in CI gating for code corroboration scans."""

    none = "none"
    new_major = "new-major"
    major = "major"
    critical = "critical"


class PushKind(StrEnum):
    """``opencomplai push --kind`` -- which artifact shape to publish (DG-10)."""

    scan_status = "scan-status"
    dossier_envelope = "dossier-envelope"
