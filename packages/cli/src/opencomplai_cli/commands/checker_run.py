"""`opencomplai checker` command."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import typer
from opencomplai_core.compliance_checker.models import CheckerSession

from opencomplai_cli import PROJECT_DOCS_URL
from opencomplai_cli.commands._types import OutputFormat
from opencomplai_cli.commands.checker import (
    display_results,
    evaluate_roles,
    load_answers_file,
    parse_roles,
    run_interactive_wizard,
    write_exports,
)
from opencomplai_cli.commands.checker_manifest import write_or_append_manifest


def _checker_web(*, local: bool) -> None:
    """Open the browser-based checker — hosted page or local server."""
    import webbrowser

    from opencomplai_cli import main as _m

    hosted_url = os.environ.get(
        "OPENCOMPLAI_DOCS_URL",
        f"{PROJECT_DOCS_URL}/getting-started/eu-ai-act-checker/",
    )

    if not local:
        _m.console.print(f"Opening checker: [link]{hosted_url}[/link]")
        webbrowser.open(hosted_url)
        return

    # --local: serve the pre-built widget HTML from package data
    import http.server
    import importlib.resources
    import socket
    import threading

    # Locate the bundled standalone HTML (installed as package data)
    try:
        pkg_files = importlib.resources.files("opencomplai_cli")
        html_path = pkg_files / "data" / "checker-local.html"
        html_bytes = html_path.read_bytes()
    except (FileNotFoundError, TypeError):
        _m.err_console.print(
            "[red]Local checker not bundled.[/red] "
            "Run the docs build first or use [bold]opencomplai checker --web[/bold] "
            "to open the hosted page."
        )
        sys.exit(1)

    # Pick a free port
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path.startswith("/__ococ_shutdown"):
                self._respond_shutdown()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html_bytes)

        def do_POST(self) -> None:
            if self.path.startswith("/__ococ_shutdown"):
                self._respond_shutdown()
                return
            self.send_response(404)
            self.end_headers()

        def _respond_shutdown(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(b"stopping")
            # serve_forever() can't be stopped from inside its own
            # request-handling call stack — shut down from another thread.
            threading.Thread(target=server.shutdown, daemon=True).start()

        def log_message(self, *_args: object) -> None:
            pass  # suppress request logs

    server = http.server.HTTPServer(("127.0.0.1", port), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    local_url = f"http://127.0.0.1:{port}/?local=1"
    _m.console.print(f"Serving checker locally: [link]{local_url}[/link]")
    _m.console.print(
        "Press [bold]Ctrl+C[/bold], or use the Stop button on the page, to stop."
    )
    webbrowser.open(local_url)
    try:
        thread.join()
    except KeyboardInterrupt:
        server.shutdown()


def checker_cmd(
    answers_file: Path | None = typer.Option(
        None, "--answers", help="JSON file with checker answers (non-interactive)"
    ),
    entity_type: list[str] | None = typer.Option(
        None,
        "--entity-type",
        help="Operator role; repeat for each role (provider, deployer, ...)",
    ),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
    export_json: Path | None = typer.Option(None, "--export-json"),
    export_md: Path | None = typer.Option(None, "--export-md"),
    export_pdf: Path | None = typer.Option(None, "--export-pdf"),
    export_all_base: Path | None = typer.Option(
        None, "--export-all", help="Base path without extension for .json/.md/.pdf"
    ),
    write_manifest: Path | None = typer.Option(
        None, "--write-manifest", help="Write bridged fields into manifest at this path"
    ),
    intended_purpose: str | None = typer.Option(
        None,
        "--intended-purpose",
        help=(
            "With --write-manifest: what the system does. Prompted when omitted "
            "and the manifest does not exist yet; an existing manifest keeps its own value"
        ),
    ),
    web: bool = typer.Option(
        False, "--web", help="Open the browser-based checker on the docs site"
    ),
    local: bool = typer.Option(
        False,
        "--local",
        help="With --web: serve the checker locally instead of opening the hosted page",
    ),
) -> None:
    """
    Run the EU AI Act applicability checker (checker version v2025-07-28).

    Interactive by default; pass --answers for CI replay. Export with --export-* flags.
    Use --web to open the browser-based checker; add --local to serve it offline.
    """
    from opencomplai_cli import main as _m

    if web:
        _checker_web(local=local)
        return

    roles = parse_roles(entity_type)
    if answers_file is not None:
        loaded = load_answers_file(answers_file)
        entity = loaded.answers.get("e1_entity_type")
        if not roles and entity is not None and parse_roles([str(entity)]) != [entity]:
            # exit 2 on an unknown role, as --entity-type (a non-string or
            # padded value would still crash the engine)
            raise typer.BadParameter(
                f"Unknown e1_entity_type {entity!r} in {answers_file}"
            )

        def session_for_role(role: str | None) -> CheckerSession | None:
            return CheckerSession(answers=dict(loaded.answers))
    else:

        def session_for_role(role: str | None) -> CheckerSession | None:
            return run_interactive_wizard(skip_allowed=False, preset_entity=role)

    merged = evaluate_roles(session_for_role, roles)
    result = merged.result

    if output == OutputFormat.json:
        _m.console.print_json(result.model_dump_json(indent=2))
    else:
        display_results(result)

    write_exports(
        result,
        export_json=export_json,
        export_md=export_md,
        export_pdf=export_pdf,
        export_all_base=export_all_base,
        rationale=merged.rationale,
    )

    if write_manifest is not None:
        report_path = export_json or (
            export_all_base.with_suffix(".json") if export_all_base else None
        )
        write_or_append_manifest(
            write_manifest,
            result=result,
            report_path=report_path,
            roles=merged.roles,
            rationale=merged.rationale,
            obligation_ids=merged.obligation_ids,
            intended_purpose=intended_purpose,
        )
