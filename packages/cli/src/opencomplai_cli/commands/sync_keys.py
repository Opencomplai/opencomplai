"""`opencomplai sync metadata` and `opencomplai keys rotate` commands."""

from __future__ import annotations

import json
import sys

import typer

from opencomplai_cli.commands._types import OutputFormat


def sync_metadata_cmd(
    system_id: str = typer.Option(..., "--system-id"),
    endpoint: str | None = typer.Option(None, "--endpoint"),
) -> None:
    """Sync allowlisted metadata to the premium dashboard (Phase 18)."""
    from opencomplai_cli import main as _m

    try:
        status, data = _m._call_service(
            "/v1/sync/metadata",
            {"system_id": system_id},
        )
        if status >= 400:
            _m.err_console.print(f"[red]Service error ({status}):[/red] {data}")
            sys.exit(3)
        _m.console.print_json(json.dumps(data))
        sys.exit(0)
    except ConnectionError:
        _m.err_console.print(
            "[yellow]sync metadata requires the egress-proxy service.[/yellow]\n"
            "Set OPENCOMPLAI_API_URL and ensure the Docker Compose stack is running."
        )
        sys.exit(3)


def keys_rotate_cmd(
    output: OutputFormat = typer.Option(OutputFormat.human, "--output", "-o"),
) -> None:
    """
    Rotate the local Ed25519 signing keypair (ISO 27001 A.8.24 / FedRAMP SC-12).

    Generates a new keypair in ~/.opencomplai/, archives the old private key
    as signing.key.prev, and prints the new public key fingerprint.
    Recommend running every 90 days. See docs/src/security/key-management.md.
    """
    import hashlib
    import shutil

    from opencomplai_cli import main as _m

    if not _m._SIGNING_KEY.exists():
        _m.err_console.print(
            "[red]Error:[/red] No signing key found. Run [bold]opencomplai init[/bold] first."
        )
        sys.exit(2)

    try:
        from opencomplai_core.signing import generate_keypair
    except ImportError:
        _m.err_console.print(
            "[red]Error:[/red] cryptography package not installed. "
            "Run: pip install cryptography"
        )
        sys.exit(1)

    # Archive the old key
    prev_key_path = _m._OPENCOMPLAI_DIR / "signing.key.prev"
    prev_pub_path = _m._OPENCOMPLAI_DIR / "signing.pub.prev"
    shutil.copy2(_m._SIGNING_KEY, prev_key_path)
    prev_key_path.chmod(0o600)
    if _m._SIGNING_PUB.exists():
        shutil.copy2(_m._SIGNING_PUB, prev_pub_path)

    # Generate new keypair (overwrites signing.key + signing.pub)
    new_install_id = generate_keypair(_m._OPENCOMPLAI_DIR)

    # Compute public key fingerprint (SHA-256 of PEM bytes)
    pub_bytes = _m._SIGNING_PUB.read_bytes()
    fingerprint = hashlib.sha256(pub_bytes).hexdigest()[:16]

    # Update config with new install_id
    cfg = _m._load_config()
    cfg["install_id"] = new_install_id
    _m._write_config(cfg)

    if output == OutputFormat.json:
        _m.console.print_json(
            json.dumps(
                {
                    "status": "rotated",
                    "new_install_id": new_install_id,
                    "public_key_fingerprint": fingerprint,
                    "archived_to": str(prev_key_path),
                }
            )
        )
    else:
        _m.console.print("\n[bold green]Signing key rotated successfully[/bold green]")
        _m.console.print(f"  new install_id:        {new_install_id}")
        _m.console.print(f"  public key fingerprint: sha256:{fingerprint}...")
        _m.console.print(f"  old key archived to:    {prev_key_path}")
        _m.console.print(
            "\n[dim]Update your SaaS dashboard enrollment with the new public key.[/dim]"
        )
