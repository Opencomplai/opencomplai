"""`opencomplai keys register`: sends only the public key, to the push endpoint, with the API key."""

from __future__ import annotations

import base64
import io
import json
import urllib.error
from unittest.mock import MagicMock, patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from opencomplai_cli.main import app
from typer.testing import CliRunner

runner = CliRunner()


def _private_pem() -> bytes:
    return Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


def _env(private: bytes) -> dict[str, str]:
    return {
        "OPENCOMPLAI_API_KEY": "ock_test",
        "OPENCOMPLAI_DASHBOARD_URL": "https://push.example.test/ingest",
        "SIGNING_KEY_PRIVATE": base64.b64encode(private).decode(),
    }


def _response(status: int, body: dict) -> MagicMock:
    resp = MagicMock()
    resp.status = status
    resp.read.return_value = json.dumps(body).encode()
    resp.__enter__.return_value = resp
    return resp


def test_registers_the_public_half_only() -> None:
    private = _private_pem()
    body = {"key_id": "sha256:0123456789abcdef", "status": "active", "created": True}
    with patch("urllib.request.urlopen", return_value=_response(201, body)) as urlopen:
        result = runner.invoke(app, ["keys", "register"], env=_env(private))
    assert result.exit_code == 0, result.output
    assert "sha256:0123456789abcdef" in result.output
    (req,), _ = urlopen.call_args
    assert req.full_url == "https://push.example.test/ingest/v1/signing-keys"
    assert req.get_header("Authorization") == "Bearer ock_test"
    sent = json.loads(req.data)["public_key_pem"]
    assert "BEGIN PUBLIC KEY" in sent
    assert "PRIVATE" not in sent
    assert b"PRIVATE" not in req.data


def test_already_registered_is_exit_0() -> None:
    body = {"key_id": "sha256:0123456789abcdef", "status": "active", "created": False}
    with patch("urllib.request.urlopen", return_value=_response(200, body)):
        result = runner.invoke(
            app, ["keys", "register", "-o", "json"], env=_env(_private_pem())
        )
    assert result.exit_code == 0
    assert json.loads(result.output)["status"] == "already_registered"


def test_403_says_an_admin_scoped_key_is_needed() -> None:
    refused = urllib.error.HTTPError(
        "https://x",
        403,
        "no",
        {},
        io.BytesIO(b'{"error_code": "FORBIDDEN"}'),  # type: ignore[arg-type]
    )
    with patch("urllib.request.urlopen", side_effect=refused):
        result = runner.invoke(app, ["keys", "register"], env=_env(_private_pem()))
    assert result.exit_code == 3
    assert "admin-scoped" in result.output
    assert "(403)" in result.output


def test_refusal_is_exit_3_and_missing_settings_exit_2() -> None:
    refused = urllib.error.HTTPError(
        "https://x",
        401,
        "no",
        {},
        io.BytesIO(b'{"error_code": "UNAUTHORIZED"}'),  # type: ignore[arg-type]
    )
    with patch("urllib.request.urlopen", side_effect=refused):
        result = runner.invoke(app, ["keys", "register"], env=_env(_private_pem()))
    assert result.exit_code == 3
    assert "401" in result.output
    env = _env(_private_pem())
    del env["OPENCOMPLAI_API_KEY"]
    assert runner.invoke(app, ["keys", "register"], env=env).exit_code == 2
    plain = {
        **_env(_private_pem()),
        "OPENCOMPLAI_DASHBOARD_URL": "http://push.example.test",
    }
    assert runner.invoke(app, ["keys", "register"], env=plain).exit_code == 2
    with patch("urllib.request.urlopen", side_effect=OSError("down")):
        assert (
            runner.invoke(app, ["keys", "register"], env=_env(_private_pem())).exit_code
            == 3
        )
