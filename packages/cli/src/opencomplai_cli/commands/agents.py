"""
`opencomplai agents` -- inventory, check and report over the manifest's
declared agent inventory.

Everything here is offline: it reads the manifest (and an optional scan report)
from disk and never touches the evidence vault or the network. The commands
only read, validate, cross-check and render what `opencomplai_core.agent_*`
already provide; no verdict is computed (output is evidence only).

`opencomplai_cli.main` is imported LAZILY inside the helpers (as in
`commands/qms.py`) because main.py imports this module's `app`.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

import typer
from opencomplai_core.agent_changes import LEDGER_NAME
from opencomplai_core.agent_report import (
    NOT_A_VERDICT,
    build_agent_report,
    render_agent_report_markdown,
)
from opencomplai_core.agent_report import plain_text as _plain
from opencomplai_core.agent_sources import expired_mandates, expiring_mandates
from opencomplai_core.model_hosting import describe
from opencomplai_core.models import CorroborationReport, SystemManifest
from rich.markup import escape

app = typer.Typer(help="Agent inventory commands (offline; evidence only).")


class OutputFormat(StrEnum):
    human = "human"
    json = "json"


class ReportFormat(StrEnum):
    markdown = "markdown"
    json = "json"


class RegisterFormat(StrEnum):
    json = "json"
    csv = "csv"


_MANIFEST = typer.Option(
    Path("system-manifest.json"), "--manifest", "-m", help="System manifest JSON"
)
_SCAN = typer.Option(
    None,
    "--scan-report",
    help="Optional CorroborationReport JSON (from `opencomplai check --scan`) "
    "to cross-check the declared inventory against.",
)


def _today() -> date:
    """The only clock read in this module (UTC date); tests patch it (E-14)."""
    return datetime.now(UTC).date()


def _fail(msg: str) -> None:
    from opencomplai_cli import main as _main

    _main.err_console.print(f"[red]Error:[/red] {msg}", markup=True, highlight=False)
    sys.exit(2)


def _load(
    manifest_file: Path, scan_file: Path | None
) -> tuple[SystemManifest, CorroborationReport | None]:
    from opencomplai_cli import main as _main
    from opencomplai_cli.inputs import load_manifest, read_json_file

    if not manifest_file.exists():
        _fail(f"manifest file not found: {manifest_file}")
    try:
        manifest = load_manifest(manifest_file)
    except Exception as e:
        # pydantic quotes the manifest's own values, and `_fail` reads markup
        _fail(f"invalid manifest: {escape(_plain(str(e)))}")
    scan = None
    if scan_file is not None:
        try:
            scan = CorroborationReport.model_validate(read_json_file(scan_file))
        except Exception as e:
            _main.err_console.print(
                f"Warning: failed to parse {scan_file}: {_plain(str(e))}",
                markup=False,
            )
    return manifest, scan


def _echo_json(payload: Any) -> None:
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))


@app.command("inventory")
def inventory_cmd(
    manifest_file: Path = _MANIFEST,
    scan_report_file: Path | None = _SCAN,
    output_format: OutputFormat = typer.Option(
        OutputFormat.human, "--output-format", "-o"
    ),
) -> None:
    """List the declared agents: parent tree, tools, models and mandate."""
    manifest, scan = _load(manifest_file, scan_report_file)
    agents = build_agent_report(manifest, scan)["inventory"]
    if output_format == OutputFormat.json:
        _echo_json({"system_id": manifest.system_id, "agents": agents})
        return
    if not agents:
        typer.echo("no agent inventory declared")
        return
    ids = {a["id"] for a in agents}
    children: dict[str | None, list[dict]] = {}
    for a in agents:
        # A dangling parent is shown at the top level; `check` reports it.
        children.setdefault(
            a["parent_id"] if a["parent_id"] in ids else None, []
        ).append(a)

    def show(a: dict, depth: int) -> None:
        tools = ", ".join(_plain(t) for t in a["tools"]) or "-"
        models = ", ".join(_plain(m) for m in a["models"]) or "-"
        typer.echo(
            f"{'  ' * depth}- {_plain(a['id'])} ({_plain(a['name'])}) | tools: "
            f"{tools} | models: {models}"
            f" | mandate: {'yes' if a['has_mandate'] else 'no'}"
        )
        for c in children.get(a["id"], []):
            show(c, depth + 1)

    for root in children.get(None, []):
        show(root, 0)
    # Agents in a parent cycle have no root and would recurse forever: flat.
    shown = _reachable(children)
    for a in agents:
        if a["id"] not in shown:
            typer.echo(
                f"- {_plain(a['id'])} ({_plain(a['name'])}) | parent cycle; "
                "see `agents check`"
            )


def _reachable(children: dict[str | None, list[dict]]) -> set[str]:
    out: set[str] = set()
    stack = list(children.get(None, []))
    while stack:
        a = stack.pop()
        if a["id"] not in out:
            out.add(a["id"])
            stack.extend(children.get(a["id"], []))
    return out


@app.command("check")
def check_cmd(
    manifest_file: Path = _MANIFEST,
    scan_report_file: Path | None = _SCAN,
    output_format: OutputFormat = typer.Option(
        OutputFormat.human, "--output-format", "-o"
    ),
) -> None:
    """Validate the inventory and cross-check it against a scan report.

    Exit 2: missing or invalid manifest or inventory. Exit 1: declared-versus-
    detected findings. Exit 0: none. Never a compliance verdict.

    An expired mandate (UTC calendar date, as in `gaps`) is listed after the
    findings, not counted as one, and does not change the exit status. A mandate
    that expires within the next 30 days is listed after the expired ones the
    same way.
    """
    manifest, scan = _load(manifest_file, scan_report_file)
    built = build_agent_report(manifest, scan)
    findings = built["findings"]
    # Hosting suggestions are listed, never counted: they leave the exit code alone.
    hosting = built.get("hosting_suggestions", [])
    today = _today()
    expired = expired_mandates(manifest, today)
    expiring = expiring_mandates(manifest, today)
    invalid = [f for f in findings if f["kind"] == "invalid_inventory"]
    code = 2 if invalid else 1 if findings else 0
    if output_format == OutputFormat.json:
        payload = {
            "system_id": manifest.system_id,
            "notice": NOT_A_VERDICT,
            "findings": findings,
            "expired_mandates": [{"id": i, "expires_at": e} for i, e in expired],
            "expiring_mandates": [{"id": i, "expires_at": e} for i, e in expiring],
            "exit_code": code,
        }
        if hosting:
            payload["hosting_suggestions"] = hosting
        _echo_json(payload)
    else:
        for f in findings:
            typer.echo(f"[{f['evidence']}] {f['kind']}: {_plain(f['detail'])}")
        for s in hosting:
            typer.echo(f"[detected] {s['kind']}: {_plain(describe(s))}")
        for agent_id, expires_at in expired:
            typer.echo(
                f"[declared] expired_mandate: agent '{_plain(agent_id)}' mandate "
                f"expired (expires_at {expires_at})"
            )
        for agent_id, expires_at in expiring:
            typer.echo(
                f"[declared] expiring_mandate: agent '{_plain(agent_id)}' mandate "
                f"expires within 30 days (expires_at {expires_at})"
            )
        typer.echo(f"{len(findings)} finding(s); {NOT_A_VERDICT}.")
    raise typer.Exit(code)


@app.command("register")
def register_cmd(
    manifest_file: Path = _MANIFEST,
    fmt: RegisterFormat = typer.Option(RegisterFormat.json, "--format"),
    output_file: Path | None = typer.Option(
        None, "--output", help="Write here instead of stdout"
    ),
    previous_file: Path | None = typer.Option(
        None,
        "--previous",
        help="An earlier JSON export: unchanged agents keep their revision, "
        "changed ones go up by one.",
    ),
) -> None:
    """Export the agentic autonomy register (JSON or CSV), one versioned entry
    per declared agent. Declared, not verified; evidence only. Each entry has a
    `system_role` derived from the operator roles you declared. It is not a
    legal determination of your role."""
    from opencomplai_core.agent_register import build_register, register_csv

    manifest, _ = _load(manifest_file, None)
    previous = None
    if previous_file is not None:
        try:
            previous = json.loads(previous_file.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            _fail(f"cannot read --previous: {escape(_plain(str(e)))}")
    try:
        register = build_register(manifest, previous)
    except ValueError as e:
        _fail(escape(_plain(str(e))))
    text = (
        register_csv(register)
        if fmt == RegisterFormat.csv
        else json.dumps(register, indent=2, sort_keys=True) + "\n"
    )
    if output_file is None:
        typer.echo(text, nl=False)
    else:
        output_file.write_text(text, encoding="utf-8", newline="")


@app.command("report")
def report_cmd(
    manifest_file: Path = _MANIFEST,
    scan_report_file: Path | None = _SCAN,
    fmt: ReportFormat = typer.Option(ReportFormat.markdown, "--format"),
    output_file: Path | None = typer.Option(
        None, "--output", help="Write here instead of stdout"
    ),
    profile: str | None = typer.Option(
        None,
        "--profile",
        help="uk: the UK_AGENTIC (beta) checks with local detail (tool and "
        "provider names stay on this machine). Markdown or JSON; no PDF.",
    ),
    agent_log_file: Path | None = typer.Option(
        None,
        "--agent-log",
        help="Agent decision log for --profile uk (default: agent-log.jsonl "
        "when present).",
    ),
) -> None:
    """Inventory, findings and the responsibility map (with review flags)."""
    manifest, scan = _load(manifest_file, scan_report_file)
    if profile is not None:
        if profile != "uk":
            _fail(f"unknown --profile {profile!r} (supported: uk)")
        from opencomplai_core.uk_agentic import (
            load_agent_log,
            render_uk_report_markdown,
            uk_local_report,
        )

        log_path = agent_log_file or Path("agent-log.jsonl")
        log = (
            load_agent_log(log_path, manifest.agent_inventory)
            if log_path.is_file()
            else None
        )
        uk = uk_local_report(
            manifest,
            scan,
            today=_today(),
            repo_root=manifest_file.resolve().parent,
            agent_log=log,
        )
        text = (
            json.dumps(uk, indent=2) + "\n"
            if fmt == ReportFormat.json
            else render_uk_report_markdown(uk)
        )
        if output_file is None:
            typer.echo(text, nl=False)
        else:
            output_file.write_text(text, encoding="utf-8")
        return
    report = build_agent_report(manifest, scan)
    text = (
        json.dumps(report, indent=2, sort_keys=True) + "\n"
        if fmt == ReportFormat.json
        else render_agent_report_markdown(report)
    )
    if output_file is None:
        typer.echo(text, nl=False)
    else:
        output_file.write_text(text, encoding="utf-8")


@app.command("review")
def review_cmd(
    seq: int = typer.Option(
        ..., "--seq", help="Sequence number of the agent-log entry"
    ),
    reviewer: str = typer.Option(
        ...,
        "--reviewer",
        help=(
            "Who reviewed it, as a role or reviewer id; must not be an agent of the "
            "inventory. Stored as free text in the signed oversight log, so do not "
            "put personal data (names, emails) in it."
        ),
    ),
    decision: str = typer.Option(..., "--decision", help="approved or rejected"),
    reviewed_at: str | None = typer.Option(
        None, "--reviewed-at", help="ISO 8601; default now"
    ),
    manifest_file: Path = _MANIFEST,
    agent_log_file: Path | None = typer.Option(
        None, "--agent-log", help="Agent decision log (default: agent-log.jsonl)"
    ),
    key: Path | None = typer.Option(
        None, "--key", help="Private key to sign the oversight log entry"
    ),
) -> None:
    """Record a human review of one logged AI action (Art. 14 evidence).

    Refused (exit 2) when the reviewer is the acting agent or any inventory agent,
    when the entry is not a successful run of an approval-gated tool, or when the
    agent log chain does not verify. Written to the signed oversight log.
    """
    from opencomplai_core.agent_log_verify import verify_agent_log
    from opencomplai_core.oversight_evidence import (
        RECORD_EVENT,
        gated_actions,
        record_problem,
    )
    from opencomplai_core.signed_log import SignedLog
    from opencomplai_core.signing import SigningDomain

    from opencomplai_cli import main as _main
    from opencomplai_cli.commands import oversight_log
    from opencomplai_cli.summaries_emit import _DEFAULT_AGENT_LOG

    manifest, _ = _load(manifest_file, None)
    inventory = manifest.agent_inventory
    log = agent_log_file or Path(_DEFAULT_AGENT_LOG)
    if inventory is None:
        _fail("the manifest declares no agent inventory")
    if not log.is_file():
        _fail(f"agent log not found: {log}")
    if not verify_agent_log(log).chain.ok:
        _fail("the agent log chain does not verify")
    entries = SignedLog(log, SigningDomain.AGENT_LOG).entries()
    actions = gated_actions(entries, inventory)
    entry = next((e for e in entries if e.get("seq") == seq), None)
    act = actions.get(entry["hash"]) if entry else None
    if act is None:
        _fail(f"entry {seq} is not a successful run of an approval-gated tool")
    when = reviewed_at or _now_iso()
    payload = {
        "agent_id": act["agent_id"],
        "entry_hash": entry["hash"],
        "action": act["tool"],
        "reviewer": reviewer,
        "reviewed_at": when,
        "decision": decision,
    }
    problem = record_problem(payload, inventory, actions)
    if problem:
        _fail(f"review refused: {problem}")
    try:
        oversight_log.append_entry(
            {"event": RECORD_EVENT, "system_id": manifest.system_id, **payload},
            key or _main._SIGNING_KEY,
        )
    except OSError as exc:
        _fail(f"cannot write the oversight log: {escape(str(exc))}")
    typer.echo(f"Recorded: entry {seq} {decision} by {reviewer}")


def _now_iso() -> str:
    """The only wall-clock read of `agents review`; tests set OPENCOMPLAI_NOW."""
    import os

    return os.environ.get("OPENCOMPLAI_NOW") or datetime.now(UTC).isoformat()


@app.command("record-changes")
def record_changes_cmd(
    manifest_file: Path = _MANIFEST,
    ledger: Path = typer.Option(
        Path(LEDGER_NAME), "--ledger", help="Agent change ledger (signed, hash-chained)"
    ),
    key: Path | None = typer.Option(
        None, "--key", help="Private key that signs the ledger entries"
    ),
) -> None:
    """Record what changed in the declared agent inventory since the last run.

    One signed ledger entry per changed (agent, facet): tools, models, permissions,
    limits or config. Nothing changed means nothing is written.
    """
    from opencomplai_core.agent_changes import record_changes
    from opencomplai_core.signing import SigningKeyError, resolve_key

    from opencomplai_cli import main as _main

    manifest, _ = _load(manifest_file, None)
    try:
        pem = resolve_key(key or _main._SIGNING_KEY)
    except SigningKeyError:
        pem = None
        typer.echo("Warning: no signing key; ledger entries are unsigned", err=True)
    try:
        written = record_changes(
            ledger,
            manifest.system_id,
            manifest.agent_inventory,
            ts=_now_iso(),
            private_pem=pem,
        )
    except (ValueError, OSError) as exc:
        _fail(escape(str(exc)))
    for e in written:
        p = e["payload"]
        typer.echo(f"{p['kind']} {p['agent_id']} {p['facet']}")
    typer.echo(f"{len(written)} change(s) recorded")


@app.command("state")
def state_cmd(
    as_of: str = typer.Option(..., "--as-of", help="ISO 8601 date or time (UTC)"),
    ledger: Path = typer.Option(Path(LEDGER_NAME), "--ledger"),
    agent: str | None = typer.Option(None, "--agent", help="Only this agent id"),
) -> None:
    """Print the declared state of each agent on a date, rebuilt from the ledger (JSON)."""
    from opencomplai_core.agent_changes import state_as_of

    try:
        state = state_as_of(ledger, as_of)
    except ValueError as exc:
        _fail(escape(str(exc)))
    if agent is not None:
        state = {k: v for k, v in state.items() if k == agent}
    _echo_json({"as_of": as_of, "agents": state})
