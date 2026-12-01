"""`opencomplai webhook send`: signed, timestamped JSON and a Slack formatter, opt-in only."""

from __future__ import annotations

import io
import json
import urllib.error
from unittest.mock import MagicMock, patch

from opencomplai_cli.commands.webhook import (
    SIGNATURE_HEADER,
    build_payload,
    format_slack,
    sign_body,
    verify_signature,
)
from opencomplai_cli.main import app
from typer.testing import CliRunner

runner = CliRunner()
ARTIFACT = {
    "system_id": "sys-1",
    "commit_ref": "0123456789abcdef0123",
    "result": "control_fail",
    "failed_controls": ["Art. 9", "Art. 12"],
    "signature": "c2ln",
    "timestamp": "2026-11-30T10:00:00Z",
    "evidence_hashes": ["never-sent"],
}
ENV = {
    "OPENCOMPLAI_WEBHOOK_URL": "https://hooks.example.test/x",
    "OPENCOMPLAI_WEBHOOK_SECRET": "s3cret",
}


def _ok(status: int = 200) -> MagicMock:
    resp = MagicMock()
    resp.status = status
    resp.__enter__.return_value = resp
    return resp


def _write(tmp_path) -> str:
    path = tmp_path / "compliance-artifact.json"
    path.write_text(json.dumps(ARTIFACT), encoding="utf-8")
    return str(path)


def test_signature_round_trip_and_tamper_and_replay() -> None:
    body = b'{"a":1}'
    header = sign_body("k", body, 1_000_000)
    assert verify_signature("k", body, header, now=1_000_100)
    assert not verify_signature("k", body + b" ", header, now=1_000_100)
    assert not verify_signature("other", body, header, now=1_000_100)
    assert not verify_signature("k", body, header, now=1_000_000 + 301)  # replay window
    assert not verify_signature("k", body, "garbage", now=1_000_000)


def test_json_is_signed_and_carries_the_verdict_only(tmp_path) -> None:
    with patch("urllib.request.urlopen", return_value=_ok()) as urlopen:
        result = runner.invoke(
            app, ["webhook", "send", _write(tmp_path), "--exit-code", "1"], env=ENV
        )
    assert result.exit_code == 0, result.output
    (req,), _ = urlopen.call_args
    sent = json.loads(req.data)
    assert sent["failed_controls"] == ["Art. 9", "Art. 12"]
    assert sent["exit_code"] == 1
    assert sent["signed"] is True
    assert "evidence_hashes" not in sent
    header = req.get_header(SIGNATURE_HEADER.capitalize())
    assert verify_signature("s3cret", req.data, header)


def test_slack_format_is_unsigned_text() -> None:
    text = format_slack(build_payload(ARTIFACT, 1))["text"]
    assert "needs attention" in text
    assert "`Art. 9`" in text
    assert "Exit code: 1" in text


def test_slack_send_has_no_signature_header(tmp_path) -> None:
    with patch("urllib.request.urlopen", return_value=_ok()) as urlopen:
        result = runner.invoke(
            app,
            ["webhook", "send", _write(tmp_path), "--format", "slack"],
            env={"OPENCOMPLAI_WEBHOOK_URL": ENV["OPENCOMPLAI_WEBHOOK_URL"]},
        )
    assert result.exit_code == 0
    (req,), _ = urlopen.call_args
    assert req.get_header(SIGNATURE_HEADER.capitalize()) is None
    assert "text" in json.loads(req.data)


def test_opt_in_and_refusals(tmp_path) -> None:
    path = _write(tmp_path)
    with patch("urllib.request.urlopen") as urlopen:
        assert (
            runner.invoke(app, ["webhook", "send", path], env={}).exit_code == 2
        )  # no url
        no_secret = {"OPENCOMPLAI_WEBHOOK_URL": ENV["OPENCOMPLAI_WEBHOOK_URL"]}
        assert (
            runner.invoke(app, ["webhook", "send", path], env=no_secret).exit_code == 2
        )
        plain = {**ENV, "OPENCOMPLAI_WEBHOOK_URL": "http://hooks.example.test/x"}
        assert runner.invoke(app, ["webhook", "send", path], env=plain).exit_code == 2
        assert (
            runner.invoke(app, ["webhook", "send", "missing.json"], env=ENV).exit_code
            == 2
        )
        urlopen.assert_not_called()


def test_receiver_errors_are_exit_3_without_echoing_the_url(tmp_path) -> None:
    refused = urllib.error.HTTPError("https://x", 500, "no", {}, io.BytesIO(b""))  # type: ignore[arg-type]
    with patch("urllib.request.urlopen", side_effect=refused):
        result = runner.invoke(app, ["webhook", "send", _write(tmp_path)], env=ENV)
    assert result.exit_code == 3
    assert "hooks.example.test" not in result.output
    with patch(
        "urllib.request.urlopen",
        side_effect=OSError("boom https://hooks.example.test/x"),
    ):
        result = runner.invoke(app, ["webhook", "send", _write(tmp_path)], env=ENV)
    assert result.exit_code == 3
    assert "hooks.example.test" not in result.output
