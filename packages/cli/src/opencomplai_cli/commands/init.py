"""`opencomplai init` command."""

from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

import typer
from opencomplai_core.model_card_import import ModelCardError, import_model_card
from opencomplai_core.models import SystemManifest

from opencomplai_cli.commands.interactive_init import run_interactive_init


def init_cmd(
    system_id: str | None = typer.Option(
        None, "--system-id", help="Unique system identifier"
    ),
    intended_purpose: str | None = typer.Option(
        None,
        "--intended-purpose",
        help="Primary intended purpose (maps to Annex III categories)",
    ),
    interactive: bool = typer.Option(
        False,
        "--interactive",
        help="Run EU AI Act applicability checker wizard, then prompt for manifest fields",
    ),
    skip_checker: bool = typer.Option(
        False,
        "--skip-checker",
        help="With --interactive, skip the applicability checker wizard",
    ),
    compliance_target: str = typer.Option("EU_AI_ACT", "--compliance-target"),
    high_risk_presumption: bool = typer.Option(
        False, "--high-risk-presumption/--no-high-risk-presumption"
    ),
    training_data_description: str | None = typer.Option(
        None,
        "--training-data-description",
        help=(
            "Annex IV Section 2: free-text summary of training data sources "
            "and curation. REQUIRED for HIGH-risk systems."
        ),
    ),
    model_architecture: str | None = typer.Option(
        None,
        "--model-architecture",
        help=(
            "Annex IV Section 2: free-text architecture description. "
            "REQUIRED for HIGH-risk systems."
        ),
    ),
    monitoring_approach: str | None = typer.Option(
        None,
        "--monitoring-approach",
        help="Annex IV Section 3: how the system is monitored in production.",
    ),
    incident_response_procedure: str | None = typer.Option(
        None,
        "--incident-response-procedure",
        help="Annex IV Section 3: incident-response pointer or summary.",
    ),
    section_extras_file: Path | None = typer.Option(
        None,
        "--section-extras-file",
        help=(
            "Path to a JSON file with structured Section 2/3 inputs "
            "(performance_metrics, known_limitations, human_oversight_measures). "
            "Merged into the manifest. See docs/customer-workflow for the schema."
        ),
    ),
    from_model_card: Path | None = typer.Option(
        None,
        "--from-model-card",
        help=(
            "Offline import of Hugging Face model card front matter; values are "
            "recorded as attested, not verified."
        ),
    ),
    output_file: Path = typer.Option(Path("system-manifest.json"), "--output", "-o"),
    run_code_scan: bool = typer.Option(
        False, "--scan", help="Run code corroboration after writing manifest"
    ),
    repo_root: Path = typer.Option(Path("."), "--repo-root"),
) -> None:
    """
    Initialise compliance tooling and create a system manifest.

    Sets up ~/.opencomplai/ (Ed25519 signing keypair + config) on first run,
    then writes a system manifest to --output.

    HIGH-risk systems MUST populate Section 2 (training data, architecture)
    and SHOULD populate Section 3 (oversight, monitoring) — either via the
    inline flags above or with --section-extras-file.
    """
    from opencomplai_cli import main as _m

    if interactive and from_model_card is not None:
        _m.err_console.print(
            "[red]Error:[/red] --from-model-card cannot be combined with --interactive."
        )
        sys.exit(2)
    if interactive:
        extras: dict = {}
        if section_extras_file is not None:
            if not section_extras_file.exists():
                _m.err_console.print(
                    f"[red]Error:[/red] --section-extras-file not found: {section_extras_file}"
                )
                sys.exit(2)
            try:
                extras = json.loads(section_extras_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                _m.err_console.print(
                    f"[red]Error parsing --section-extras-file:[/red] {exc}"
                )
                sys.exit(2)
        if not _m._SIGNING_KEY.exists():
            try:
                from opencomplai_core.signing import generate_keypair

                install_id = generate_keypair(_m._OPENCOMPLAI_DIR)
                existing_cfg = _m._load_config()
                existing_cfg["install_id"] = install_id
                _m._write_config(existing_cfg)
                _m.console.print(
                    f"[green]Signing keypair generated[/green] → {_m._OPENCOMPLAI_DIR}"
                )
            except ImportError:
                _m.console.print(
                    "[yellow]cryptography not installed — signing disabled.[/yellow]"
                )
        run_interactive_init(
            skip_checker=skip_checker,
            output_file=output_file,
            compliance_target=compliance_target,
            section_extras=extras or None,
            signing_setup_fn=None,
        )
        return

    if not system_id or not intended_purpose:
        _m.err_console.print(
            "[red]Error:[/red] --system-id and --intended-purpose are required "
            "(or use --interactive)."
        )
        sys.exit(2)

    # --- Tool setup (idempotent) ---
    if not _m._SIGNING_KEY.exists():
        try:
            from opencomplai_core.signing import generate_keypair

            install_id = generate_keypair(_m._OPENCOMPLAI_DIR)
            existing_cfg = _m._load_config()
            existing_cfg["install_id"] = install_id
            existing_cfg["gateway_url"] = os.environ.get(
                "OPENCOMPLAI_API_URL", "http://localhost:8080"
            )
            _m._write_config(existing_cfg)
            _m.console.print(
                f"[green]Signing keypair generated[/green] → {_m._OPENCOMPLAI_DIR}"
            )
            _m.console.print(f"  install_id: {install_id}")
        except ImportError:
            install_id = str(uuid.uuid4())
            existing_cfg = _m._load_config()
            if "install_id" not in existing_cfg:
                existing_cfg["install_id"] = install_id
                _m._write_config(existing_cfg)
            _m.console.print(
                "[yellow]cryptography not installed — signing disabled. "
                "Run: pip install cryptography[/yellow]"
            )
    else:
        _m.console.print(
            f"[dim]Signing keypair already exists at {_m._OPENCOMPLAI_DIR}[/dim]"
        )

    # --- Optional structured extras (Section 2/3 fields too unwieldy for flags) ---
    extras: dict = {}
    if section_extras_file is not None:
        if not section_extras_file.exists():
            _m.err_console.print(
                f"[red]Error:[/red] --section-extras-file not found: {section_extras_file}"
            )
            sys.exit(2)
        try:
            extras = json.loads(section_extras_file.read_text(encoding="utf-8"))
            if not isinstance(extras, dict):
                raise ValueError("extras file must contain a JSON object at top level")
        except (json.JSONDecodeError, ValueError) as exc:
            _m.err_console.print(
                f"[red]Error parsing --section-extras-file:[/red] {exc}"
            )
            sys.exit(2)

    # --- System manifest ---
    manifest_kwargs: dict = {
        "system_id": system_id,
        "intended_purpose": intended_purpose,
        "compliance_target": compliance_target,
        "high_risk_presumption": high_risk_presumption,
        "commit_ref": "HEAD",
        "training_data_description": training_data_description,
        "model_architecture": model_architecture,
        "monitoring_approach": monitoring_approach,
        "incident_response_procedure": incident_response_procedure,
    }
    # Inline flags win over the extras file when both are supplied.
    for key in (
        "performance_metrics",
        "known_limitations",
        "human_oversight_measures",
    ):
        if key in extras:
            manifest_kwargs[key] = extras[key]
    for key, value in extras.items():
        if key not in manifest_kwargs or manifest_kwargs.get(key) is None:
            manifest_kwargs[key] = value

    if from_model_card is not None:
        try:
            card = import_model_card(
                from_model_card.read_text(encoding="utf-8-sig"),
                source_name=from_model_card.name,
                today=datetime.now(UTC).date(),
            )
        except (OSError, UnicodeDecodeError, ModelCardError) as exc:
            _m.err_console.print("[red]Error reading --from-model-card:[/red]", end=" ")
            _m.err_console.print(str(exc), markup=False)
            sys.exit(2)
        # Explicit flags and the extras file win over the card.
        filled = [k for k in card.fields if not manifest_kwargs.get(k)]
        for key in filled:
            manifest_kwargs[key] = card.fields[key]
        if filled:
            manifest_kwargs["imported_evidence"] = {k: card.evidence[k] for k in filled}
        _m.console.print(
            f"[dim]Imported {len(filled)} field(s) from model card "
            "(attested, not verified)[/dim]"
        )
        for warning in card.warnings:
            _m.console.print(warning, style="yellow", markup=False)

    try:
        manifest = SystemManifest(**manifest_kwargs)
    except Exception as exc:
        _m.err_console.print(f"[red]Invalid manifest input:[/red] {exc}")
        sys.exit(2)
    _m._exit_on_inventory_errors(manifest)

    output_file.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    _m.console.print(f"[green]Manifest written to {output_file}[/green]")
    _m.console.print(f"  system_id:         {manifest.system_id}")
    _m.console.print(f"  intended_purpose:  {manifest.intended_purpose}")
    _m.console.print(f"  compliance_target: {manifest.compliance_target}")
    if high_risk_presumption and not (
        manifest.training_data_description and manifest.model_architecture
    ):
        _m.console.print(
            "\n[yellow]Warning:[/yellow] high_risk_presumption is set but Annex IV "
            "Section 2 fields (training_data_description, model_architecture) are "
            "missing. The resulting dossier will misrepresent the system to an auditor."
        )
    if run_code_scan:
        scan_config = _m._bootstrap_ocignore(
            repo_root, ocignore_path=None, bootstrap=True
        )
        _, report, _ = _m._run_scan_corroboration(
            manifest,
            manifest.commit_ref,
            repo_root,
            emit_evidence=False,
            scan_config=scan_config,
        )
        _m._print_scan_human(report, repo_root=repo_root.resolve())
        if report.discrepancies:
            _m.console.print(
                "\n[yellow]Confirm or update --intended-purpose before committing.[/yellow]"
            )
    else:
        _m.console.print(
            "\nNext step: run [bold]opencomplai check[/bold] to assess compliance."
        )
