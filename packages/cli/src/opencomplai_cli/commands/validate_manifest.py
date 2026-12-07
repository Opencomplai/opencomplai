"""`opencomplai validate-manifest` command."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer
from opencomplai_core.agent_inventory import check_inventory
from opencomplai_core.manifest_sources import oversight_warnings
from opencomplai_core.models import SystemManifest
from rich.markup import escape

from opencomplai_cli.commands._types import OutputFormat


def _exit_on_inventory_errors(manifest: SystemManifest) -> None:
    """Exit 2 listing every agent-inventory graph error (no-op without a block)."""
    from opencomplai_cli import main as _m

    if manifest.agent_inventory is None:
        return
    errors = check_inventory(manifest.agent_inventory)
    for error in errors:
        _m.err_console.print(f"[red]Invalid agent inventory:[/red] {escape(error)}")
    if errors:
        sys.exit(2)


def validate_manifest_cmd(
    manifest_file: Path = typer.Argument(..., help="Path to system manifest JSON file"),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
) -> None:
    """Validate a system manifest against the required schema."""
    from opencomplai_cli import main as _m

    if not manifest_file.exists():
        _m.err_console.print(
            f"[red]Error:[/red] manifest file not found: {manifest_file}"
        )
        _m.err_console.print(
            "Tip: run [bold]opencomplai init --system-id <id> --intended-purpose <purpose>[/bold] first."
        )
        sys.exit(2)
    try:
        data = json.loads(manifest_file.read_text(encoding="utf-8-sig"))
        manifest = SystemManifest.model_validate(data)
    except Exception as e:
        _m.err_console.print(f"[red]Validation error:[/red] {e}")
        sys.exit(2)
    # The model accepts any framework id; check and gaps reject unknown ones.
    _m._resolve_targets_or_exit(manifest, None)
    _exit_on_inventory_errors(manifest)
    for warning in oversight_warnings(manifest):
        _m.err_console.print(f"[yellow]Warning:[/yellow] {warning}")

    if output == OutputFormat.json:
        _m.console.print_json(manifest.model_dump_json(indent=2))
    else:
        _m.console.print("[green]Manifest is valid.[/green]")
        _m.console.print(f"  system_id:             {manifest.system_id}")
        _m.console.print(f"  intended_purpose:      {manifest.intended_purpose}")
        _m.console.print(f"  compliance_target:     {manifest.compliance_target}")
        if manifest.compliance_targets:
            targets = ", ".join(manifest.compliance_targets)
            _m.console.print(f"  compliance_targets:    {targets}")
        _m.console.print(f"  high_risk_presumption: {manifest.high_risk_presumption}")
        if manifest.agent_inventory is not None:
            _m.console.print(
                f"  Agents declared:       {len(manifest.agent_inventory.agents)}"
            )
        if manifest.human_oversight is not None:
            roles = manifest.human_oversight.roles
            can = sum(r.can_intervene for r in roles)
            _m.console.print(
                f"  human_oversight:       {len(roles)} role(s), {can} can intervene"
            )
