"""`opencomplai serve` and `opencomplai push` commands."""

from __future__ import annotations

import sys
from pathlib import Path

import typer

from opencomplai_cli.commands._types import PushKind
from opencomplai_cli.commands.push import run_push, run_push_dossier
from opencomplai_cli.commands.serve import run_serve


def serve_cmd(
    project_root: Path = typer.Argument(
        Path("."),
        help="Project directory to scan (must stay on this machine)",
    ),
    host: str = typer.Option("127.0.0.1", "--host", help="Loopback host only"),
    port: int = typer.Option(8420, "--port", help="Local port"),
) -> None:
    """Start a localhost-only scan dashboard (not Pro / SaaS)."""
    run_serve(project_root, host=host, port=port)


def push_cmd(
    artifact_file: Path | None = typer.Argument(
        None,
        help=(
            "Path to the artifact to publish. Defaults to "
            "compliance-artifact.json for --kind scan-status, or the most "
            "recently written dossier_*.json in the current directory for "
            "--kind dossier-envelope."
        ),
    ),
    kind: PushKind = typer.Option(
        PushKind.scan_status,
        "--kind",
        help="Which artifact shape to publish: scan-status (default) or dossier-envelope.",
    ),
) -> None:
    """
    Publish a signed artifact to the Opencomplai Premium Dashboard
    (GO-LIVE CORE-4 / DG-10).

    Requires OPENCOMPLAI_API_KEY (an `ock_...` key issued by the dashboard)
    and OPENCOMPLAI_DASHBOARD_URL (the dashboard's ingest base URL, e.g.
    `https://app.opencomplai.com/api/ingest`) in the environment. Separate
    from `check`/`scan`'s CI-gating exit codes: this command's own exit
    code (0 on success, 3 otherwise) reflects only whether the push
    reached the dashboard, never the scan result itself.

    `--kind dossier-envelope` publishes an Annex IV dossier produced by
    `opencomplai docs generate` (which can also push directly via its own
    `--push` flag) instead of a compliance-artifact.json scan status.
    """
    from opencomplai_cli import main as _m

    if kind is PushKind.dossier_envelope:
        dossier_file = artifact_file or _latest_dossier_file(Path("."))
        if dossier_file is None:
            _m.err_console.print(
                "[red]Error:[/red] no dossier_*.json found in the current "
                "directory. Run [bold]opencomplai docs generate[/bold] first, "
                "or pass an explicit path."
            )
            sys.exit(3)
        sys.exit(run_push_dossier(dossier_file))
    sys.exit(run_push(artifact_file or Path("compliance-artifact.json")))


def _latest_dossier_file(directory: Path) -> Path | None:
    """Most recently modified ``dossier_*.json`` in *directory*, or None."""
    candidates = sorted(
        directory.glob("dossier_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None
