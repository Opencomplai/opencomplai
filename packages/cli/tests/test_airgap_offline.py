"""A024: the offline CLI path makes no outbound network call.

Every test here runs the real CLI in-process with the socket layer replaced by
a recorder: any connection or name lookup that is not loopback is logged and
refused. A test passes only if the command succeeds AND the log is empty, so a
new telemetry ping, update check or model fetch on these paths fails CI.

Scope: the local engine with no service URL set (the default install). The
opt-in network paths (`OPENCOMPLAI_API_URL`, `push`, `dashboard`, `--attestations-remote`,
the `saas` AI model) are out of scope by design; `test_guard_catches_*` proves
the recorder would see them.
"""

from __future__ import annotations

import json
import shutil
import socket
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from opencomplai_cli.main import app
from typer.testing import CliRunner

runner = CliRunner()

_REPO = Path(__file__).resolve().parents[3]
_LIMITED = _REPO / "examples" / "gate-demo" / "limited" / "system-manifest.json"
_CHATBOT_SRC = _REPO / "examples" / "sample-system" / "under-declared-chatbot"

_LOOPBACK = {"127.0.0.1", "::1", "localhost", "0.0.0.0", ""}

# Every variable that points the CLI at a service or an endpoint.
_SERVICE_ENV = (
    "OPENCOMPLAI_API_URL",
    "OPENCOMPLAI_VAULT_URL",
    "OPENCOMPLAI_RISK_ENGINE_URL",
    "OPENCOMPLAI_DASHBOARD_URL",
    "OPENCOMPLAI_DOCS_URL",
    "OPENCOMPLAI_TOKEN_ENDPOINT",
)


def _is_local(host: object) -> bool:
    # A non-str address is an AF_UNIX path or a socket-less call: local.
    return not isinstance(host, str) or host in _LOOPBACK


@pytest.fixture
def blocked_network(monkeypatch):
    """Record and refuse every non-loopback connect / lookup. Yields the log."""
    attempts: list[str] = []

    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex
    real_getaddrinfo = socket.getaddrinfo

    def connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_local(
            address[0]
        ):
            attempts.append(f"connect {address[0]}:{address[1]}")
            raise OSError(f"outbound connection blocked: {address[0]}")
        return real_connect(self, address)

    def connect_ex(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_local(
            address[0]
        ):
            attempts.append(f"connect_ex {address[0]}:{address[1]}")
            raise OSError(f"outbound connection blocked: {address[0]}")
        return real_connect_ex(self, address)

    def getaddrinfo(host, *args, **kwargs):
        if not _is_local(host):
            attempts.append(f"dns {host}")
            raise socket.gaierror(f"name lookup blocked: {host}")
        return real_getaddrinfo(host, *args, **kwargs)

    def gethostbyname(host):
        attempts.append(f"dns {host}")
        raise socket.gaierror(f"name lookup blocked: {host}")

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(socket, "gethostbyname", gethostbyname)
    monkeypatch.setattr(socket, "gethostbyname_ex", gethostbyname)

    # Air-gap mode as the docs describe it: the plugin's own switch plus the
    # Hugging Face library switches, and no service URL anywhere.
    for name in _SERVICE_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OPENCOMPLAI_OFFLINE", "1")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    return attempts


@pytest.fixture
def chatbot(tmp_path) -> Path:
    """A copy of the demo repo: `check --scan` writes `.ocignore` into its root."""
    return Path(shutil.copytree(_CHATBOT_SRC, tmp_path / "repo"))


def _ok(result, attempts, allowed=(0,)):
    assert result.exit_code in allowed, result.output
    assert attempts == [], f"outbound attempts in air-gap mode: {attempts}"


def test_guard_catches_dns_and_connect(blocked_network):
    """The recorder is not vacuous: urllib to a public name is logged and refused."""
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen("http://example.com/", timeout=2)
    assert any(a.startswith("dns example.com") for a in blocked_network)
    blocked_network.clear()
    with socket.socket() as raw, pytest.raises(OSError, match="blocked"):
        raw.connect(("203.0.113.7", 443))
    assert blocked_network == ["connect 203.0.113.7:443"]


def test_guard_catches_opt_in_service_call(blocked_network, monkeypatch, tmp_path):
    """Setting a service URL is the one switch that turns the CLI networked."""
    manifest = tmp_path / "system-manifest.json"
    shutil.copy(_LIMITED, manifest)
    monkeypatch.setenv("OPENCOMPLAI_API_URL", "http://gateway.example.invalid:8080")
    runner.invoke(app, ["check", "--manifest", str(manifest)])
    assert blocked_network, "a configured service URL should have been attempted"


def test_check_demo_manifest_offline(blocked_network, tmp_path):
    manifest = tmp_path / "system-manifest.json"
    shutil.copy(_LIMITED, manifest)
    result = runner.invoke(app, ["check", "--manifest", str(manifest)])
    _ok(result, blocked_network)
    artifact = json.loads(Path("compliance-artifact.json").read_text(encoding="utf-8"))
    assert artifact["system_id"] == "demo-limited"


def test_init_then_check_offline(blocked_network, tmp_path):
    manifest = tmp_path / "m.json"
    result = runner.invoke(
        app,
        [
            "init",
            "--system-id",
            "airgap-test",
            "--intended-purpose",
            "customer support chatbot",
            "--output",
            str(manifest),
        ],
    )
    _ok(result, blocked_network)
    result = runner.invoke(app, ["check", "--manifest", str(manifest)])
    _ok(result, blocked_network)


def test_check_with_code_scan_offline(blocked_network, chatbot, tmp_path):
    out = tmp_path / "out"
    result = runner.invoke(
        app,
        [
            "check",
            "--manifest",
            str(chatbot / "system-manifest.json"),
            "--scan",
            "--repo-root",
            str(chatbot),
            "--output-dir",
            str(out),
        ],
    )
    # 0 or 1: the verdict can legitimately fail; only the network matters here.
    _ok(result, blocked_network, allowed=(0, 1))
    assert (out / "scan-report.json").exists()


def test_scan_with_default_intent_backend_offline(blocked_network, chatbot, tmp_path):
    """`--ai-intent` with the default backend is a local deterministic matcher."""
    result = runner.invoke(
        app,
        [
            "scan",
            "--manifest",
            str(chatbot / "system-manifest.json"),
            "--repo-root",
            str(chatbot),
            "--ai-intent",
            "--no-emit-evidence",
            "--output-file",
            str(tmp_path / "scan.json"),
        ],
    )
    _ok(result, blocked_network, allowed=(0, 1))


def test_gaps_and_ai_status_offline(blocked_network, tmp_path):
    manifest = tmp_path / "system-manifest.json"
    shutil.copy(_LIMITED, manifest)
    _ok(runner.invoke(app, ["gaps", "--manifest", str(manifest)]), blocked_network)
    _ok(runner.invoke(app, ["ai", "status"]), blocked_network)


def test_saas_model_refused_offline(blocked_network):
    """The one AI backend that leaves the machine cannot be chosen offline."""
    result = runner.invoke(app, ["ai", "configure", "--model", "saas"])
    assert result.exit_code == 2, result.output
    assert blocked_network == []
