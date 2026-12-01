"""`opencomplai version` and `opencomplai info` commands."""

from __future__ import annotations

import importlib.metadata
import json
import re
from pathlib import Path

import typer
from rich.table import Table

from opencomplai_cli import (
    PROJECT_AUTHOR,
    PROJECT_AUTHOR_EMAIL,
    PROJECT_HOMEPAGE,
    PROJECT_LICENSE,
    PROJECT_TAGLINE,
    SUITE_PACKAGES,
)
from opencomplai_cli.commands._types import OutputFormat


def _dep_name(requirement: str) -> str:
    """Extract the bare distribution name from a requirement specifier."""
    return re.split(r"[<>=!~;\[ (]", requirement, maxsplit=1)[0].strip()


def _reverse_dependencies(dist_name: str) -> list[str]:
    """Installed distributions that declare a runtime dependency on *dist_name*.

    Mirrors pip's ``Required-by``: only unconditional runtime requirements
    count (dependencies gated behind an ``extra`` marker are ignored).
    """
    target = dist_name.replace("-", "_").lower()
    dependents: set[str] = set()
    for dist in importlib.metadata.distributions():
        name = dist.metadata["Name"]
        if not name:
            continue
        for requirement in dist.requires or []:
            if "extra ==" in requirement:
                continue
            if _dep_name(requirement).replace("-", "_").lower() == target:
                dependents.add(name)
                break
    return sorted(dependents)


def _distribution_info(dist_name: str) -> dict:
    """pip-show-style metadata for one Opencomplai distribution.

    Home page, author, e-mail and licence come from the canonical constants
    in :mod:`opencomplai_cli`, so the output is always complete regardless of
    how (or whether) the package was installed.
    """
    from opencomplai_cli import main as _m

    info: dict = {
        "name": dist_name,
        "version": _m._resolve_version(dist_name),
        "summary": "",
        "home_page": PROJECT_HOMEPAGE,
        "author": PROJECT_AUTHOR,
        "author_email": PROJECT_AUTHOR_EMAIL,
        "license": PROJECT_LICENSE,
        "location": "",
        "requires": [],
        "required_by": [],
        "installed": False,
    }
    try:
        dist = importlib.metadata.distribution(dist_name)
    except importlib.metadata.PackageNotFoundError:
        return info

    info["installed"] = True
    info["summary"] = dist.metadata["Summary"] or ""
    requires: list[str] = []
    for requirement in dist.requires or []:
        if "extra ==" in requirement:
            continue
        name = _dep_name(requirement)
        if name and name not in requires:
            requires.append(name)
    info["requires"] = requires
    info["required_by"] = _reverse_dependencies(dist_name)
    try:
        info["location"] = str(Path(str(dist.locate_file(""))).resolve())
    except Exception:
        info["location"] = ""
    return info


def version_cmd(
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
) -> None:
    """Show the installed Opencomplai version."""
    from opencomplai_cli import main as _m

    version = _m._resolve_version()
    if output == OutputFormat.json:
        _m.console.print_json(json.dumps({"name": "opencomplai", "version": version}))
    else:
        _m.console.print(f"opencomplai {version}")


def info_cmd(
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
) -> None:
    """
    Show full package metadata — a complete replacement for `pip show opencomplai`.

    Prints name, version, summary, home page, author, licence, install
    location and the dependency graph for the Opencomplai suite, with every
    field populated.
    """
    from opencomplai_cli import main as _m

    roles = dict(SUITE_PACKAGES)
    primary = _m._distribution_info("opencomplai")
    suite = [_m._distribution_info(name) for name, _role in SUITE_PACKAGES]

    if output == OutputFormat.json:
        _m.console.print_json(json.dumps({**primary, "suite": suite}, indent=2))
        return

    _m.console.print(f"\n[bold]Opencomplai[/bold] — {PROJECT_TAGLINE}\n")

    def _field(label: str, value: str) -> None:
        _m.console.print(f"  [dim]{label:<13}[/dim] {value}")

    summary = primary["summary"] or (
        "Opencomplai Python SDK for AI compliance: the EU AI Act, "
        "and NIST AI RMF evaluated from the same evidence, mapping pending external review"
    )
    _field("Name:", primary["name"])
    _field("Version:", primary["version"])
    _field("Summary:", summary)
    _field("Home-page:", primary["home_page"])
    _field("Author:", primary["author"])
    _field("Author-email:", primary["author_email"])
    _field("License:", primary["license"])
    _field("Location:", primary["location"] or "(not installed)")
    _field("Requires:", ", ".join(primary["requires"]) or "(none)")
    _field("Required-by:", ", ".join(primary["required_by"]) or "(none)")

    table = Table(
        title="\nOpencomplai suite",
        title_justify="left",
        show_header=True,
        header_style="bold",
    )
    table.add_column("Package", style="cyan")
    table.add_column("Version")
    table.add_column("Role", style="dim")
    table.add_column("Installed")
    for pkg in suite:
        installed = "[green]yes[/green]" if pkg["installed"] else "[red]no[/red]"
        table.add_row(
            pkg["name"], pkg["version"], roles.get(pkg["name"], ""), installed
        )
    _m.console.print(table)
    _m.console.print(
        f"\n  [dim]Docs: {PROJECT_HOMEPAGE}  ·  License: {PROJECT_LICENSE}[/dim]\n"
    )
