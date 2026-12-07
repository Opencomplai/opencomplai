"""CLI: ``opencomplai attestations pull``.

Fetches the attestation bundle from the endpoint configured in
``OPENCOMPLAI_DASHBOARD_URL`` (with ``OPENCOMPLAI_API_KEY``, the pair
``opencomplai push`` uses) and writes it to a file, so a CI job can run
``check --attestations-file`` against a bundle it can pin and replay. Same exit
convention as ``push``: 0 on success, 3 otherwise; it never changes a gate.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from opencomplai_cli.attestations import AttestationError, fetch_from_env

console = Console()
err_console = Console(stderr=True)

EXIT_OK = 0
EXIT_PULL_FAILED = 3

app = typer.Typer(help="Attestation bundle commands.")


def run_pull(
    output_file: Path,
    system_id: str | None = None,
    *,
    env: Mapping[str, str] | None = None,
) -> int:
    """Fetch the bundle and write it to ``output_file`` as pretty JSON.

    ``env`` defaults to ``os.environ``; tests pass a synthetic one.
    """
    try:
        bundle = fetch_from_env(system_id, env)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(
            bundle.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )
    except (AttestationError, OSError) as exc:
        err_console.print(f"[red]Pull failed:[/red] {escape(str(exc))}")
        return EXIT_PULL_FAILED
    console.print(f"[green]Wrote {escape(str(output_file))}.[/green]")
    console.print(f"  records:   {bundle.count}")
    console.print(f"  issued_at: {escape(bundle.issued_at)}")
    return EXIT_OK


@app.command("pull")
def pull_cmd(
    output_file: Path = typer.Option(
        ...,
        "--output",
        "-o",
        help="File to write the attestation bundle to (pretty-printed JSON).",
    ),
    system_id: str | None = typer.Option(
        None,
        "--system-id",
        help=(
            "System the bundle is for. Without it the bundle holds the "
            "organisation-wide records only."
        ),
    ),
) -> None:
    """
    Download the attestation bundle for a system and write it to a file.

    Requires OPENCOMPLAI_API_KEY and OPENCOMPLAI_DASHBOARD_URL, the pair
    `opencomplai push` uses. Plain http is refused for any host other than
    localhost. Feed the file to `opencomplai check --attestations-file`. Exits 0
    on success and 3 otherwise.
    """
    sys.exit(run_pull(output_file, system_id))


@app.command("import")
def import_cmd(
    csv_file: Path = typer.Argument(
        ..., help="CSV tracker to read (see the format page)."
    ),
    manifest: Path = typer.Option(
        Path("system-manifest.json"),
        "--manifest",
        help="Manifest to add the records to.",
    ),
    on_duplicate: str = typer.Option(
        "error",
        "--on-duplicate",
        help="A requirement repeated in the file or already attested: error, skip or replace.",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="Check the file and print the summary; write nothing."
    ),
) -> None:
    """
    Import attestations from a CSV tracker into the manifest's framework_inputs.

    All or nothing: any problem lists the lines at fault, exits 2 and writes nothing.
    The statements come from the file as written; nothing is generated.
    """
    import json

    from opencomplai_core.attestation_import import (
        DUPLICATE_POLICIES,
        MAX_BYTES,
        parse_csv,
    )
    from opencomplai_core.models import SystemManifest

    def fail(msg: str) -> None:
        err_console.print(f"[red]Error:[/red] {escape(msg)}")
        sys.exit(2)

    if on_duplicate not in DUPLICATE_POLICIES:
        fail(f"--on-duplicate must be one of {', '.join(DUPLICATE_POLICIES)}")
    try:
        if csv_file.stat().st_size > MAX_BYTES:
            fail(f"{csv_file} is larger than {MAX_BYTES} bytes")
        text = csv_file.read_text(encoding="utf-8-sig")
        raw = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        fail(f"cannot read input: {exc}")
    inputs = raw.get("framework_inputs") or {}
    existing = {k for fi in inputs.values() for k in (fi.get("attested") or {})}
    res = parse_csv(text, existing=existing, on_duplicate=on_duplicate)
    if res.errors:
        for e in res.errors[:50]:
            err_console.print(escape(e))
        fail(f"{len(res.errors)} problem(s); nothing written")
    for r in res.rows:
        raw.setdefault("framework_inputs", {}).setdefault(r.framework, {}).setdefault(
            "attested", {}
        )[r.key] = r.attestation.model_dump(mode="json")
    try:
        SystemManifest.model_validate(raw)
    except ValueError as exc:
        fail(f"the result is not a valid manifest: {str(exc).splitlines()[0]}")
    if not dry_run and res.rows:
        manifest.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    verb = "Would import" if dry_run else "Imported"
    console.print(
        f"{verb} {len(res.rows)} attestation(s); {res.skipped} duplicate(s) skipped."
    )
