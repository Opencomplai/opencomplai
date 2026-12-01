"""`opencomplai webhook send`: post a check result to a webhook you name (opt-in, never automatic).

A standalone step, like `push`: `check`'s exit codes are a CI contract and must never depend on the
network, so nothing here runs unless a pipeline calls it. Two formats:

* ``json`` (default): a small, fixed payload, HMAC-SHA256 signed with a timestamp. The header
  ``X-OpenComplAI-Signature: t=<unix seconds>,v1=<hex>`` signs ``<t>.<raw body>``, so a receiver can
  reject a replay older than its tolerance (see ``verify_signature``).
* ``slack``: the same facts as a Slack incoming-webhook message. Slack has no signature header, so
  none is sent; the webhook URL itself is the secret.

The payload holds the verdict only: system id, commit, result, failed control ids, signed or not. No
evidence, no repository content. The secret comes from OPENCOMPLAI_WEBHOOK_SECRET (never a flag, so
it stays out of shell history and process lists).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import typer
from rich.console import Console

# Importing publish installs the process-wide no-redirect opener, so a webhook URL that redirects
# is a visible failure instead of a silent replay of the body somewhere else.
from opencomplai_cli.publish import LOCAL_HOSTNAMES

console = Console()
err_console = Console(stderr=True)

app = typer.Typer(
    help="Send a check result to a webhook (opt-in).", add_completion=False
)

SIGNATURE_HEADER = "X-OpenComplAI-Signature"
DEFAULT_TOLERANCE_SECONDS = 300
_MAX_FAILED_LISTED = 10


def sign_body(secret: str, body: bytes, timestamp: int) -> str:
    """The header value ``t=<timestamp>,v1=<hex hmac-sha256 of "<timestamp>." + body>``."""
    mac = hmac.new(
        secret.encode("utf-8"), f"{timestamp}.".encode() + body, hashlib.sha256
    )
    return f"t={timestamp},v1={mac.hexdigest()}"


def verify_signature(
    secret: str,
    body: bytes,
    header: str,
    *,
    tolerance: int = DEFAULT_TOLERANCE_SECONDS,
    now: float | None = None,
) -> bool:
    """Receiver side: True only for a well-formed header, a timestamp within ``tolerance`` seconds
    of ``now``, and a constant-time-equal HMAC. Never raises."""
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        timestamp = int(parts["t"])
        given = parts["v1"]
    except (KeyError, ValueError):
        return False
    if abs((time.time() if now is None else now) - timestamp) > tolerance:
        return False
    expected = sign_body(secret, body, timestamp).split("v1=", 1)[1]
    return hmac.compare_digest(expected, given)


def build_payload(
    artifact: dict[str, Any], exit_code: int | None = None
) -> dict[str, Any]:
    failed = artifact.get("failed_controls")
    payload: dict[str, Any] = {
        "event": "opencomplai.check",
        "system_id": str(artifact.get("system_id", "unknown")),
        "commit_ref": str(artifact.get("commit_ref", "")),
        "result": str(artifact.get("result", "unknown")),
        "failed_controls": [str(c) for c in failed] if isinstance(failed, list) else [],
        "signed": bool(artifact.get("signature")),
        "timestamp": artifact.get("timestamp"),
    }
    if exit_code is not None:
        payload["exit_code"] = exit_code
    return payload


def format_slack(payload: dict[str, Any]) -> dict[str, str]:
    """A Slack incoming-webhook body: one `text` field, mrkdwn."""
    failed = payload["failed_controls"]
    verdict = (
        "passed" if payload["result"] == "pass" and not failed else "needs attention"
    )
    lines = [
        f"*OpenComplAI check {verdict}* for `{payload['system_id']}` "
        f"(`{payload['commit_ref'][:12] or 'no commit'}`), result `{payload['result']}`"
    ]
    if failed:
        shown = ", ".join(f"`{c}`" for c in failed[:_MAX_FAILED_LISTED])
        more = len(failed) - _MAX_FAILED_LISTED
        lines.append(
            f"Failed controls: {shown}" + (f" and {more} more" if more > 0 else "")
        )
    if "exit_code" in payload:
        lines.append(f"Exit code: {payload['exit_code']}")
    return {"text": "\n".join(lines)}


def post(url: str, body: bytes, headers: dict[str, str], timeout: int = 10) -> int:
    """POST and return the HTTP status; 0 for a network failure (nothing from the exception is
    echoed: it could quote the URL, which may carry a secret)."""
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except Exception:
        return 0


@app.command("send")
def send_cmd(
    artifact_file: Path = typer.Argument(
        Path("compliance-artifact.json"), help="The artifact `check` wrote."
    ),
    format_: str = typer.Option("json", "--format", help="`json` (signed) or `slack`."),
    exit_code: int | None = typer.Option(
        None, "--exit-code", help="The `check` exit code, to include in the message."
    ),
) -> None:
    """
    Send the check result to OPENCOMPLAI_WEBHOOK_URL.

    `json` also needs OPENCOMPLAI_WEBHOOK_SECRET and signs the body. Exit 0 sent (2xx), 2 not
    configured or unreadable input, 3 the receiver refused or could not be reached.
    """
    url = os.environ.get("OPENCOMPLAI_WEBHOOK_URL", "").strip()
    secret = os.environ.get("OPENCOMPLAI_WEBHOOK_SECRET", "")
    if format_ not in ("json", "slack"):
        err_console.print("[red]Error:[/red] --format must be json or slack.")
        raise typer.Exit(2)
    if not url:
        err_console.print(
            "[red]Error:[/red] OPENCOMPLAI_WEBHOOK_URL is not set; nothing was sent."
        )
        raise typer.Exit(2)
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (
        parsed.scheme == "http" and parsed.hostname in LOCAL_HOSTNAMES
    ):
        err_console.print(
            "[red]Error:[/red] OPENCOMPLAI_WEBHOOK_URL must be https "
            "(plain http is accepted only for localhost)."
        )
        raise typer.Exit(2)
    if format_ == "json" and not secret:
        err_console.print(
            "[red]Error:[/red] OPENCOMPLAI_WEBHOOK_SECRET is not set; a json webhook is always signed."
        )
        raise typer.Exit(2)
    try:
        artifact = json.loads(artifact_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        err_console.print(f"[red]Error:[/red] could not read {artifact_file}: {exc}")
        raise typer.Exit(2) from None
    if not isinstance(artifact, dict):
        err_console.print(f"[red]Error:[/red] {artifact_file} must hold a JSON object.")
        raise typer.Exit(2)

    payload = build_payload(artifact, exit_code)
    if format_ == "slack":
        body = json.dumps(format_slack(payload)).encode("utf-8")
        headers: dict[str, str] = {}
    else:
        body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        headers = {SIGNATURE_HEADER: sign_body(secret, body, int(time.time()))}

    status = post(url, body, headers)
    if 200 <= status < 300:
        console.print(f"Webhook sent ({status}).")
        return
    err_console.print(
        f"[red]Webhook not delivered[/red] (status {status or 'no response'})."
    )
    raise typer.Exit(3)
