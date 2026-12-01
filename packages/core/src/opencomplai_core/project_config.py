"""`opencomplai.yaml` — project-level tool-behavior config (scan defaults, evaluator
threshold overrides, allowlists, which frameworks gate `check`).

Governs tool *behavior* only (scan defaults, thresholds, allowlists, CI gating) —
never a source of compliance *declarations*. It must never become a second, competing
source of truth against the manifest for compliance posture; `SystemManifest` remains
the sole authority for what a system is declared to do. Gating decides which
frameworks' gaps fail CI; it declares nothing about the system. `attestations` says
only where an attestation bundle is read from, never what it contains. Additive to
(not replacing) `.ocignore` and explicit CLI flags — explicit CLI flags always override
values from this file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEFAULT_CONFIG_FILENAME = "opencomplai.yaml"
# Mirrors the CLI's FailOnLevel enum (a CLI test pins the two equal).
FAIL_ON_LEVELS = ("none", "new-major", "major", "critical")
# The levels `gate.fail_on` takes; mirrors the keys of `frameworks._FAIL_ON` (a core
# test pins the two equal). The gate values are printed by the CLI, so they are
# checked here, once, and an error never repeats what the file said.
GATE_FAIL_ON_LEVELS = ("missing", "partial", "unverified")
_GATE_FRAMEWORK = re.compile(r"[A-Za-z0-9_]{1,64}")


@dataclass
class ProjectConfig:
    """Parsed `opencomplai.yaml` contents. All fields are optional tool-behavior
    defaults — absence of a field means "use the built-in default", never "treat as
    a compliance gap"."""

    scan_fail_on: str | None = None
    scan_framework_detectors: bool | None = None
    eval_threshold_overrides: dict[str, float] = field(default_factory=dict)
    allowlisted_categories: list[str] = field(default_factory=list)
    # Opt-in unapproved-AI-endpoint check. None: off. A list (possibly empty):
    # the providers approved for public API use; every other public AI vendor
    # SDK or API host in shipping code is reported and fails `scan`.
    approved_ai_providers: list[str] | None = None
    # Non-EU frameworks whose Missing (or Partial) rows fail `check`.
    gate_frameworks: list[str] = field(default_factory=list)
    gate_fail_on: str | None = None
    # Where `check` reads an attestation bundle from: "remote", or "file" with
    # `attestations_path` (a relative path is relative to this file). None: no bundle.
    attestations_source: str | None = None
    attestations_path: Path | None = None


def find_project_config(start_dir: Path) -> Path | None:
    """Look for `opencomplai.yaml` in `start_dir`, returning its path if present."""
    candidate = start_dir / DEFAULT_CONFIG_FILENAME
    return candidate if candidate.exists() else None


def _section(raw: dict, key: str, path: Path) -> dict:
    section = raw.get(key) or {}
    if not isinstance(section, dict):
        raise ValueError(f"{path.name}: {key} must be a mapping")
    return section


def load_project_config(path: Path) -> ProjectConfig:
    """Parse an `opencomplai.yaml` file. Missing/empty keys fall back to defaults.

    Raises ValueError when the file is not YAML or a section has the wrong shape.
    """
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise ValueError(f"{path.name}: not valid YAML: {e}") from e
    if not isinstance(raw, dict):
        raise ValueError(f"{path.name}: must be a mapping")

    scan_section = _section(raw, "scan", path)
    eval_section = _section(raw, "eval", path)
    gate_section = _section(raw, "gate", path)
    gate_frameworks = gate_section.get("frameworks") or []
    if not isinstance(gate_frameworks, list) or not all(
        isinstance(fw, str) for fw in gate_frameworks
    ):
        raise ValueError(f"{path.name}: gate.frameworks must be a list of frameworks")
    if not all(_GATE_FRAMEWORK.fullmatch(fw) for fw in gate_frameworks):
        raise ValueError(
            f"{path.name}: each gate.frameworks entry must be 1 to 64 letters, "
            "digits or underscores"
        )
    gate_fail_on = gate_section.get("fail_on")
    if gate_fail_on is not None and gate_fail_on not in GATE_FAIL_ON_LEVELS:
        raise ValueError(
            f"{path.name}: gate.fail_on must be missing, partial or unverified"
        )
    attestations_section = _section(raw, "attestations", path)
    attestations_source = attestations_section.get("source")
    attestations_path = attestations_section.get("path")
    if attestations_source not in (None, "remote", "file"):
        raise ValueError(f"{path.name}: attestations.source must be remote or file")
    if attestations_source == "file" and not (
        isinstance(attestations_path, str) and attestations_path
    ):
        raise ValueError(f"{path.name}: attestations.path is required for source: file")
    if attestations_source != "file" and attestations_path is not None:
        raise ValueError(f"{path.name}: attestations.path applies only to source: file")

    scan_fail_on = scan_section.get("fail_on")
    if scan_fail_on is not None and scan_fail_on not in FAIL_ON_LEVELS:
        raise ValueError(
            f"{path.name}: scan.fail_on must be one of {', '.join(FAIL_ON_LEVELS)}"
        )
    framework_detectors = scan_section.get("framework_detectors")
    if framework_detectors is not None and not isinstance(framework_detectors, bool):
        raise ValueError(f"{path.name}: scan.framework_detectors must be true or false")
    allowlisted = scan_section.get("allowlisted_categories") or []
    if not isinstance(allowlisted, list) or not all(
        isinstance(c, str) for c in allowlisted
    ):
        raise ValueError(
            f"{path.name}: scan.allowlisted_categories must be a list of strings"
        )
    approved_ai_providers = None
    if scan_section.get("ai_endpoint_policy") is not None:
        policy = _section(scan_section, "ai_endpoint_policy", path)
        approved_ai_providers = policy.get("approved_providers") or []
        if not isinstance(approved_ai_providers, list) or not all(
            isinstance(p, str) for p in approved_ai_providers
        ):
            raise ValueError(
                f"{path.name}: scan.ai_endpoint_policy.approved_providers "
                "must be a list of strings"
            )
    overrides = eval_section.get("threshold_overrides") or {}
    if not isinstance(overrides, dict) or not all(
        isinstance(k, str) and isinstance(v, (int, float)) and not isinstance(v, bool)
        for k, v in overrides.items()
    ):
        raise ValueError(
            f"{path.name}: eval.threshold_overrides must map names to numbers"
        )

    return ProjectConfig(
        scan_fail_on=scan_fail_on,
        scan_framework_detectors=framework_detectors,
        eval_threshold_overrides=dict(overrides),
        allowlisted_categories=list(allowlisted),
        approved_ai_providers=approved_ai_providers,
        gate_frameworks=gate_frameworks,
        gate_fail_on=gate_fail_on,
        attestations_source=attestations_source,
        attestations_path=path.parent / str(attestations_path)
        if attestations_source == "file"
        else None,
    )


def apply_project_config_defaults(
    config: ProjectConfig | None,
    *,
    cli_fail_on_was_explicit: bool,
    current_fail_on: str,
    cli_framework_detectors_was_explicit: bool,
    current_framework_detectors: bool,
) -> tuple[str, bool]:
    """Resolve (fail_on, framework_detectors) honoring the precedence: explicit CLI
    flag > opencomplai.yaml > built-in default.

    Callers pass whether each CLI flag was explicitly supplied (Typer's `Context` or
    a sentinel default can determine this) so an unset CLI flag can be overridden by
    the project config, while an explicitly-passed CLI flag always wins.
    """
    fail_on = current_fail_on
    framework_detectors = current_framework_detectors

    if config is not None:
        if not cli_fail_on_was_explicit and config.scan_fail_on is not None:
            fail_on = config.scan_fail_on
        if (
            not cli_framework_detectors_was_explicit
            and config.scan_framework_detectors is not None
        ):
            framework_detectors = config.scan_framework_detectors

    return fail_on, framework_detectors
