"""
Opencomplai CLI entrypoint.

Exit codes (contractual — never deviate):
  0  PASS            — all critical controls passed
  1  CONTROL_FAIL    — one or more critical controls failed
  2  VALIDATION_FAIL — manifest or input validation error
  3  POLICY_BLOCK    — egress or policy enforcement blocked the operation
  4  TRAP_DETECTED   — substantial modification or profiling trap triggered
"""

from __future__ import annotations

import importlib.metadata
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import typer
from opencomplai_core.control_assessment import derive_controls
from opencomplai_core.control_catalog import get_catalog
from opencomplai_core.control_identity import fingerprint_manifest
from opencomplai_core.models import (
    ControlInstance,
    ControlState,
    FrameworkReport,
    GapReport,
    SystemManifest,
)
from opencomplai_core.service_auth import load_shared_secret, mint_service_token
from rich.console import Console

from opencomplai_cli import (
    __version__,
)

if TYPE_CHECKING:
    pass

app = typer.Typer(
    name="opencomplai",
    help=(
        "Opencomplai — Open-source AI compliance for a trustworthy future.\n\n"
        "Automated risk assessment, evidence generation, and CI/CD-native "
        "compliance checks for AI engineering teams."
    ),
    add_completion=False,
)
risk_app = typer.Typer(help="Risk classification commands.")
docs_app = typer.Typer(help="Documentation generation commands.")
fria_app = typer.Typer(help="Fundamental rights impact assessment (Art. 27) commands.")
sync_app = typer.Typer(help="Metadata sync commands.")
keys_app = typer.Typer(
    help="Signing key management (ISO 27001 A.8.24 / FedRAMP SC-12)."
)

from opencomplai_cli._encoding import install_ascii_fallback  # noqa: E402
from opencomplai_cli.acceptance_gate import apply_acceptance_gate  # noqa: E402, F401
from opencomplai_cli.commands import (  # noqa: E402
    agents_attest,  # noqa: F401
    agents_runtime,  # noqa: F401
    agents_verify_log,  # noqa: F401
    oversight_log,  # noqa: F401
    verify_dossier,  # noqa: F401
    verify_resilience,  # noqa: F401
)
from opencomplai_cli.commands._types import (  # noqa: E402, F401
    FailOnLevel,
    OutputFormat,
)
from opencomplai_cli.commands.accept import accept_cmd  # noqa: E402
from opencomplai_cli.commands.agents import app as agents_app  # noqa: E402
from opencomplai_cli.commands.ai_cmds import (  # noqa: E402, F401
    _preload_ai_model,
    _require_ai_plugin,
    ai_configure_cmd,
    ai_status_cmd,
)
from opencomplai_cli.commands.attestations import (  # noqa: E402
    app as attestations_app,
)
from opencomplai_cli.commands.check import (  # noqa: E402, F401
    _answers_from_change_context,
    _exit_code,
    _print_artifact_human,
    _run_service_check,
    check_cmd,
)
from opencomplai_cli.commands.checker_run import (  # noqa: E402
    checker_cmd,
)
from opencomplai_cli.commands.controls import app as controls_app  # noqa: E402
from opencomplai_cli.commands.dashboard import app as dashboard_app  # noqa: E402
from opencomplai_cli.commands.deployer_pack import (  # noqa: E402
    app as deployer_pack_app,
)
from opencomplai_cli.commands.diff import diff_cmd  # noqa: E402
from opencomplai_cli.commands.docs_gen import (  # noqa: E402
    docs_generate_cmd,
)
from opencomplai_cli.commands.evals import (  # noqa: E402, F401
    _run_pipeline_evals,
    eval_cmd,
)
from opencomplai_cli.commands.export import export_cmd  # noqa: E402
from opencomplai_cli.commands.fria import (  # noqa: E402
    fria_generate_cmd,
)
from opencomplai_cli.commands.gaps import (  # noqa: E402, F401
    _CUSTOM_PACKS_LOADED,
    _evaluate_targets_or_exit,
    _load_custom_pack_or_exit,
    _load_sample_set,
    _nist_attested,
    _project_config,
    _read_gap_report,
    _read_scan_report,
    _resolve_gate,
    _resolve_targets_or_exit,
    _warn_attestations_unused,
    _with_attestations,
    gaps_cmd,
)
from opencomplai_cli.commands.generate import app as generate_app  # noqa: E402
from opencomplai_cli.commands.halt import approve_cmd, resume_cmd  # noqa: E402
from opencomplai_cli.commands.incident import app as incident_app  # noqa: E402
from opencomplai_cli.commands.info import (  # noqa: E402, F401
    _distribution_info,
    info_cmd,
    version_cmd,
)
from opencomplai_cli.commands.init import (  # noqa: E402
    init_cmd,
)
from opencomplai_cli.commands.instructions import app as instructions_app  # noqa: E402
from opencomplai_cli.commands.keys_register import keys_register_cmd  # noqa: E402
from opencomplai_cli.commands.qms import app as qms_app  # noqa: E402
from opencomplai_cli.commands.recommend import (  # noqa: E402
    recommend_cmd,
)
from opencomplai_cli.commands.report import (  # noqa: E402
    report_cmd,
)
from opencomplai_cli.commands.risk_verify import (  # noqa: E402
    risk_classify_cmd,
    verify_output_cmd,
)
from opencomplai_cli.commands.rules import app as rules_app  # noqa: E402
from opencomplai_cli.commands.scaffold import scaffold_cmd  # noqa: E402
from opencomplai_cli.commands.scan import (  # noqa: E402, F401
    _INTENT_AREA_LABELS,
    _bootstrap_ocignore,
    _intent_risk_tier,
    _intent_sort_key,
    _print_scan_human,
    _redacted_report_payload,
    _render_eu_ai_scan,
    _render_intent_analysis,
    _run_scan_corroboration,
    _scan_should_fail,
    _write_sidecar_reports,
    scan_cmd,
)
from opencomplai_cli.commands.scope import scope_cmd  # noqa: E402
from opencomplai_cli.commands.serve_push import (  # noqa: E402
    push_cmd,
    serve_cmd,
)
from opencomplai_cli.commands.sync_keys import (  # noqa: E402
    keys_rotate_cmd,
    sync_metadata_cmd,
)
from opencomplai_cli.commands.validate_manifest import (  # noqa: E402, F401
    _exit_on_inventory_errors,
    validate_manifest_cmd,
)
from opencomplai_cli.commands.verify import verify_cmd  # noqa: E402
from opencomplai_cli.commands.webhook import app as webhook_app  # noqa: E402
from opencomplai_cli.summaries_emit import with_summaries  # noqa: E402, F401

ai_app = typer.Typer(help="AI intent analysis commands.")

# Must run before the first byte is written: on a Windows console left on its
# default OEM code page, the em dash in the --help banner is unencodable and
# aborts the command mid-render. See opencomplai_cli._encoding.
install_ascii_fallback(sys.stdout, sys.stderr)

app.add_typer(risk_app, name="risk")
app.add_typer(docs_app, name="docs")
app.add_typer(fria_app, name="fria")
app.add_typer(sync_app, name="sync")
app.add_typer(dashboard_app, name="dashboard")
app.add_typer(keys_app, name="keys")
app.add_typer(ai_app, name="ai")
app.add_typer(controls_app, name="controls")
app.add_typer(qms_app, name="qms")
app.add_typer(rules_app, name="rules")
app.add_typer(incident_app, name="incident")
app.add_typer(agents_app, name="agents")
app.add_typer(instructions_app, name="instructions")
app.add_typer(deployer_pack_app, name="deployer-pack")
app.add_typer(attestations_app, name="attestations")
app.add_typer(generate_app, name="generate")
app.add_typer(webhook_app, name="webhook")
# HALT-WIRE: `approve`/`resume` are top-level commands (not a sub-typer),
# implemented in commands/halt.py and registered here to avoid a circular
# import (halt.py needs `console`/`_emit_event` from this module, lazily).
app.command("approve")(approve_cmd)
app.command("resume")(resume_cmd)
app.command("accept")(accept_cmd)
app.command("diff")(diff_cmd)
app.command("scope")(scope_cmd)
app.command("scaffold")(scaffold_cmd)
app.command("verify")(verify_cmd)
app.command("export")(export_cmd)

console = Console()
err_console = Console(stderr=True)

_OPENCOMPLAI_DIR = Path.home() / ".opencomplai"
_CONFIG_FILE = _OPENCOMPLAI_DIR / "config.yaml"
_SIGNING_KEY = _OPENCOMPLAI_DIR / "signing.key"
_SIGNING_PUB = _OPENCOMPLAI_DIR / "signing.pub"


def _state_dir() -> Path:
    """HALT-WIRE system-state directory. Defaults to `_OPENCOMPLAI_DIR`;
    overridable via OPENCOMPLAI_STATE_DIR so tests/CI never touch the real
    ~/.opencomplai."""
    override = os.environ.get("OPENCOMPLAI_STATE_DIR")
    return Path(override) if override else _OPENCOMPLAI_DIR


# ---------------------------------------------------------------------------
# Version & package metadata
# ---------------------------------------------------------------------------


def _resolve_version(dist_name: str = "opencomplai") -> str:
    """Installed version of *dist_name*, falling back to the bundled default."""
    try:
        return importlib.metadata.version(dist_name)
    except importlib.metadata.PackageNotFoundError:
        return __version__


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"opencomplai {_resolve_version()}")
        raise typer.Exit()


@app.callback()
def _main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        is_eager=True,
        callback=_version_callback,
        help="Show the Opencomplai version and exit.",
    ),
) -> None:
    """
    Opencomplai — Open-source AI compliance for a trustworthy future.

    Automated risk assessment, evidence generation, and CI/CD-native
    compliance checks for AI engineering teams.
    """


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------


def _load_config() -> dict:
    """Load ~/.opencomplai/config.yaml; return empty dict if absent."""
    if not _CONFIG_FILE.exists():
        return {}
    try:
        text = _CONFIG_FILE.read_text()
        cfg: dict = {}
        for line in text.splitlines():
            m = re.match(r"^(\w+):\s*(.+)$", line.strip())
            if m:
                cfg[m.group(1)] = m.group(2).strip()
        return cfg
    except Exception:
        return {}


def _write_config(cfg: dict) -> None:
    _OPENCOMPLAI_DIR.mkdir(parents=True, exist_ok=True)
    lines = [f"{k}: {v}" for k, v in cfg.items()]
    _CONFIG_FILE.write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------
# Service communication
# ---------------------------------------------------------------------------


def _call_service(path: str, payload: dict) -> tuple[int, dict]:
    base_url = os.environ.get("OPENCOMPLAI_API_URL", "").rstrip("/")
    if not base_url:
        raise ConnectionError("OPENCOMPLAI_API_URL not set — using local engine")
    url = f"{base_url}{path}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())
    except Exception as exc:
        raise ConnectionError(f"Service call failed: {exc}") from exc


def _emit_event(
    event_type: str, payload: dict, signer_id: str | None = None
) -> str | None:
    """Append a ledger event; return event_id or None on failure."""
    try:
        _, data = _call_service(
            "/v1/evidence/events",
            {"event_type": event_type, "payload": payload, "signer_id": signer_id},
        )
        return data.get("event_id")
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Control register sync (CTRL-ASSESS) — talks to the evidence-vault CTRL-STORE
# endpoints directly (PUT/GET), not through the gateway `_call_service` above.
# ---------------------------------------------------------------------------


def _service_base(env_name: str) -> str:
    """Trailing-slash-stripped base URL for an internal service from its env
    var, or "" if unset/blank — the single place every `*_configured()` /
    `*_request()` pair reads its base URL from."""
    return os.environ.get(env_name, "").strip().rstrip("/")


def _vault_configured() -> bool:
    """D11: vault-less OSS mode when OPENCOMPLAI_VAULT_URL is unset/empty."""
    return bool(_service_base("OPENCOMPLAI_VAULT_URL"))


def _tenant_id() -> str:
    """Tenant part of the vault header and of every control id. Changing it
    changes every control id, so set it once and leave it."""
    return os.environ.get("OPENCOMPLAI_TENANT_ID", "oss-default")


def _internal_service_headers(service_name: str) -> dict[str, str]:
    """Signed service-token header (SEC-SERVICE-AUTH) plus X-Tenant-Id, shared
    by every internal service the CLI calls directly (evidence-vault,
    risk-engine, ...)."""
    headers = {
        "Content-Type": "application/json",
        "X-Tenant-Id": _tenant_id(),
    }
    secret = load_shared_secret()
    if secret is not None:
        headers["Authorization"] = f"Bearer {mint_service_token(service_name, secret)}"
    return headers


def _vault_headers() -> dict[str, str]:
    """Alias kept for existing call sites; identical to `_internal_service_headers`."""
    return _internal_service_headers("opencomplai-cli")


def _vault_request(method: str, path: str, body: dict | None = None) -> dict:
    base_url = _service_base("OPENCOMPLAI_VAULT_URL")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        f"{base_url}{path}",
        data=data,
        headers=_vault_headers(),
        method=method,
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.loads(response.read())


def _risk_engine_configured() -> bool:
    """CTRL-FRESH: reassessment against risk-engine is skipped (with a note)
    when OPENCOMPLAI_RISK_ENGINE_URL is unset/empty — same vault-less-style
    opt-in as `_vault_configured`."""
    return bool(_service_base("OPENCOMPLAI_RISK_ENGINE_URL"))


def _risk_engine_request(method: str, path: str, body: dict | None = None) -> dict:
    base_url = _service_base("OPENCOMPLAI_RISK_ENGINE_URL")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        f"{base_url}{path}",
        data=data,
        headers=_internal_service_headers("opencomplai-cli"),
        method=method,
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.loads(response.read())


def _derive_controls(
    report: GapReport,
    manifest: SystemManifest,
    *,
    extra: Iterable[FrameworkReport] = (),
    include_eu: bool = True,
    existing: Sequence[ControlInstance] = (),
) -> list[ControlInstance]:
    """Control instances for this run, with no network call.

    `include_eu=False` (no target uses the EU AI Act) skips the EU controls.

    `extra` are other frameworks' reports: each natively evaluated one adds
    its controls after the EU AI Act's, its exclusions as waived controls.
    Derived reports (NIST AI RMF) add none, since their rows re-project the
    EU AI Act's and would duplicate its controls.

    `existing` is the vault's current register (empty without a vault). Ids
    do not depend on it, so a run with and without a vault gives the same ids.
    """
    tenant_id = _tenant_id()
    catalog = get_catalog()
    derived = (
        derive_controls(report, manifest, catalog, existing, tenant_id=tenant_id)
        if include_eu
        else []
    )
    for framework_report in extra:
        if framework_report.derived_from is None:
            derived += derive_controls(
                framework_report.report,
                manifest,
                catalog,
                existing,
                tenant_id=tenant_id,
                excluded=framework_report.excluded,
            )
    return derived


def _sync_controls_to_vault(
    report: GapReport,
    manifest: SystemManifest,
    *,
    quiet: bool,
    extra: Iterable[FrameworkReport] = (),
    include_eu: bool = True,
) -> list[ControlInstance] | None:
    """Upsert control instances derived from `report` + the manifest fingerprint.

    See `_derive_controls` for what is derived.

    Fully skipped (no output at all) when no vault is configured — D11
    vault-less OSS mode; `check` then calls `_derive_controls` itself. When a
    vault is configured, any failure here is a warning only: `gaps`/`check`
    stay informational for this side effect and their own exit code / primary
    output is unaffected.

    Returns the derived control list on success so a caller (the `check`
    local path) can build the artifact's optional `controls` block (D9) from
    the same run without a second vault round trip. Returns `None` when
    vault-less or when the sync failed. After a failed sync the caller must
    omit the `controls` block rather than write one missing the vault state.
    """
    if not _vault_configured():
        return None

    try:
        existing_items = _vault_request("GET", f"/v1/controls/{manifest.system_id}")[
            "items"
        ]
        existing = [ControlInstance.model_validate(item) for item in existing_items]
        derived = _derive_controls(
            report, manifest, extra=extra, include_eu=include_eu, existing=existing
        )
        _vault_request(
            "PUT",
            "/v1/controls",
            {"items": [c.model_dump(mode="json") for c in derived]},
        )
        fingerprint = fingerprint_manifest(manifest)

        if not quiet:
            satisfied = sum(1 for c in derived if c.state == ControlState.SATISFIED)
            missing = sum(
                1 for c in derived if c.state == ControlState.EVIDENCE_MISSING
            )
            console.print(
                f"[dim]Control register synced to vault: {len(derived)} controls "
                f"({satisfied} satisfied, {missing} evidence_missing) — "
                f"fingerprint {fingerprint[:12]}[/dim]"
            )

        if _risk_engine_configured():
            # The reassess endpoint stores the fingerprint itself — the CLI
            # must not also PUT it, or a manifest-change comparison next run
            # would compare against a fingerprint the CLI already overwrote.
            try:
                result = _risk_engine_request(
                    "POST",
                    "/v1/controls/reassess",
                    {
                        "system_id": manifest.system_id,
                        "commit_ref": manifest.commit_ref,
                        "current_fingerprint": fingerprint,
                    },
                )
                if not quiet:
                    console.print(
                        "[dim]Reassessment: manifest changed="
                        f"{result.get('manifest_changed')}, "
                        f"{len(result.get('stale_controls', []))} controls stale, "
                        f"{len(result.get('review_items_enqueued', []))} review "
                        "items enqueued[/dim]"
                    )
            except Exception as exc:
                if not quiet:
                    err_console.print(
                        f"[yellow]Warning:[/yellow] reassessment failed: {exc}"
                    )
        else:
            _vault_request(
                "PUT",
                f"/v1/fingerprints/{manifest.system_id}",
                {"fingerprint": fingerprint},
            )
            if not quiet:
                console.print(
                    "[dim]Reassessment skipped: OPENCOMPLAI_RISK_ENGINE_URL not "
                    "set[/dim]"
                )

        return derived
    except Exception as exc:
        if not quiet:
            err_console.print(
                f"[yellow]Warning:[/yellow] control register sync failed: {exc}"
            )
        return None


# ---------------------------------------------------------------------------
# ScanStatusArtifact helpers
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# risk / docs / sync sub-commands
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# keys sub-commands
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# ai sub-commands (requires opencomplai-ai)
# ---------------------------------------------------------------------------


# >>> command registration
# order of these lines fixes the --help listing
app.command("version")(version_cmd)
app.command("info")(info_cmd)
app.command("init")(init_cmd)
app.command("checker")(checker_cmd)
app.command("validate-manifest")(validate_manifest_cmd)
app.command("gaps")(gaps_cmd)
app.command("recommend")(recommend_cmd)
app.command("report")(report_cmd)
app.command("scan")(scan_cmd)
app.command("check")(check_cmd)
app.command("eval")(eval_cmd)
app.command("serve")(serve_cmd)
app.command("push")(push_cmd)
app.command("verify-output")(verify_output_cmd)
risk_app.command("classify")(risk_classify_cmd)
docs_app.command("generate")(docs_generate_cmd)
fria_app.command("generate")(fria_generate_cmd)
sync_app.command("metadata")(sync_metadata_cmd)
keys_app.command("rotate")(keys_rotate_cmd)
keys_app.command("register")(keys_register_cmd)
ai_app.command("configure")(ai_configure_cmd)
ai_app.command("status")(ai_status_cmd)
# <<< command registration
