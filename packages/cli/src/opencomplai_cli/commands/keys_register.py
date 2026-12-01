"""`opencomplai keys register`: register this install's public signing key with the push endpoint.

A push signed with a key the endpoint has never been given fails with SIGNATURE_INVALID. This sends
the PUBLIC half only (it is derived from the private key, never the other way, and a private key
is never put on the wire). Needs OPENCOMPLAI_API_KEY and OPENCOMPLAI_DASHBOARD_URL, as `push` does.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import typer

from opencomplai_cli.commands._types import OutputFormat
from opencomplai_cli.publish import LOCAL_HOSTNAMES, _parse_json_body


def register_public_key(
    base_url: str, api_key: str, public_pem: str, timeout: int = 30
) -> tuple[int, dict]:
    """POST ``{base_url}/v1/signing-keys``. Returns (status, body); status 0 is a network failure."""
    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/v1/signing-keys",
        data=json.dumps({"public_key_pem": public_pem}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, _parse_json_body(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, _parse_json_body(exc.read())
    except Exception as exc:  # network failure: reported, not raised
        return 0, {"error": str(exc)}


def keys_register_cmd(
    public_key: Path | None = typer.Option(
        None,
        "--public-key",
        help="PEM file holding the public key to register. Default: the public half of "
        "SIGNING_KEY_PRIVATE or ~/.opencomplai/signing.key.",
    ),
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
) -> None:
    """
    Register your public signing key so signed pushes verify.

    Safe to run again: a key that is already registered is reported, not duplicated.
    Exit 0 registered or already registered; 2 no usable key or missing settings; 3 refused or
    unreachable.
    """
    from opencomplai_cli import main as _m

    api_key = os.environ.get("OPENCOMPLAI_API_KEY", "")
    base_url = os.environ.get("OPENCOMPLAI_DASHBOARD_URL", "").rstrip("/")
    if not api_key or not base_url:
        _m.err_console.print(
            "[red]Error:[/red] OPENCOMPLAI_API_KEY and OPENCOMPLAI_DASHBOARD_URL must both be set."
        )
        sys.exit(2)
    parsed = urlparse(base_url)
    if parsed.scheme == "http" and parsed.hostname not in LOCAL_HOSTNAMES:
        _m.err_console.print(
            "[red]Error:[/red] OPENCOMPLAI_DASHBOARD_URL uses plain http to a remote host; "
            "the API key would be sent unencrypted. Use https."
        )
        sys.exit(2)

    try:
        if public_key is not None:
            pem = public_key.read_text(encoding="utf-8")
        else:
            from opencomplai_core.agent_attestation import public_pem_for_private_pem
            from opencomplai_core.signing import resolve_key

            pem = public_pem_for_private_pem(resolve_key(_m._SIGNING_KEY)).decode(
                "ascii"
            )
    except (
        Exception
    ) as exc:  # SigningKeyError, unreadable file: message carries no key material
        _m.err_console.print(
            f"[red]Error:[/red] no usable signing key: {type(exc).__name__}: {exc}"
        )
        sys.exit(2)
    if "PRIVATE" in pem:
        _m.err_console.print(
            "[red]Error:[/red] that file holds a private key; pass the public key."
        )
        sys.exit(2)

    status, data = register_public_key(base_url, api_key, pem)
    if status in (200, 201):
        if output == OutputFormat.json:
            outcome = "registered" if status == 201 else "already_registered"
            _m.console.print_json(json.dumps({**data, "status": outcome}))
        elif status == 201:
            _m.console.print(
                f"[green]Registered[/green] signing key {data.get('key_id')}"
            )
        else:
            _m.console.print(f"Already registered: signing key {data.get('key_id')}")
        sys.exit(0)
    if status == 403:
        _m.err_console.print(
            "[red]Registration refused (403):[/red] registering a signing key needs an "
            "admin-scoped API key. Ask an organisation admin to issue one with scope admin, "
            "then set it as OPENCOMPLAI_API_KEY."
        )
        sys.exit(3)
    detail = data.get("message") or data.get("error") or data.get("error_code") or ""
    _m.err_console.print(f"[red]Registration failed ({status}):[/red] {detail}")
    sys.exit(3)
