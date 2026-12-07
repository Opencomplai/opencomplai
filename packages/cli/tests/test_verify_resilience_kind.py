"""A015: `opencomplai verify --kind resilience-results`."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from opencomplai_cli.main import app
from opencomplai_core.agent_attestation import key_id_for_public_pem
from opencomplai_core.signing import (
    SigningDomain,
    canonical_json_bytes,
    generate_keypair,
    sign_bundle_bytes,
)
from typer.testing import CliRunner

runner = CliRunner()


def _results(tmp_path: Path, *, sign: bool, domain=SigningDomain.RESILIENCE_RESULTS):
    """Same layout as `opencomplai.resilience.run_suite` writes."""
    key_dir = tmp_path / "keys"
    generate_keypair(key_dir)
    body = {
        "schema": "opencomplai.resilience-results/v1",
        "agent_id": "a",
        "generated_at": "2026-12-06T00:00:00Z",
        "summary": {"passed": 1, "failed": 0, "skipped": 0, "total": 1},
        "scenarios": [{"id": "runaway_loop", "verdict": "pass", "reason": "ok"}],
        "agent_log": {"file": "log.jsonl", "entries": 1, "head": "x"},
    }
    data = canonical_json_bytes(body)
    pub = key_dir / "signing.pub"
    integrity = {
        "sha256": hashlib.sha256(data).hexdigest(),
        "signature": sign_bundle_bytes(data, key_dir / "signing.key", domain)
        if sign
        else None,
        "signer_key_id": key_id_for_public_pem(pub.read_bytes()) if sign else None,
    }
    path = tmp_path / "resilience-results.json"
    path.write_text(json.dumps({**body, "integrity": integrity}), encoding="utf-8")
    return path, pub


def _run(path: Path, pub: Path | None):
    args = ["verify", str(path), "--kind", "resilience-results", "-o", "json"]
    if pub is not None:
        args += ["--pub-key", str(pub)]
    res = runner.invoke(app, args)
    return res.exit_code, (json.loads(res.output) if res.exit_code != 2 else None)


def test_signed_results_verify(tmp_path):
    code, out = _run(*_results(tmp_path, sign=True))
    assert (code, out["status"]) == (0, "verified")


def test_unsigned_results_need_no_key(tmp_path):
    path, _ = _results(tmp_path, sign=False)
    code, out = _run(path, tmp_path / "no-such.pub")
    assert (code, out["status"]) == (1, "unsigned")


def test_tampered_results_invalid_even_unsigned(tmp_path):
    for sign in (True, False):
        path, pub = _results(tmp_path, sign=sign)
        raw = json.loads(path.read_text(encoding="utf-8"))
        raw["summary"]["failed"] = 0 if raw["summary"]["failed"] else 1
        path.write_text(json.dumps(raw), encoding="utf-8")
        code, out = _run(path, pub)
        assert (code, out["detail"]) == (1, "content hash mismatch")


def test_wrong_key_or_domain_invalid(tmp_path):
    path, _ = _results(tmp_path, sign=True)
    other = tmp_path / "other"
    generate_keypair(other)
    code, out = _run(path, other / "signing.pub")
    assert (code, out["status"]) == (1, "invalid")

    path, pub = _results(tmp_path / "d", sign=True, domain=SigningDomain.DEPLOYER_PACK)
    code, out = _run(path, pub)
    assert (code, out["detail"]) == (1, "signature does not match")


def test_bad_input_exits_2(tmp_path):
    path = tmp_path / "x.json"
    for text in ("not json", "[]", json.dumps({"schema": "other"})):
        path.write_text(text, encoding="utf-8")
        assert _run(path, None)[0] == 2
    assert _run(tmp_path / "missing.json", None)[0] == 2
    signed, _ = _results(tmp_path, sign=True)
    assert _run(signed, tmp_path / "no-such.pub")[0] == 2


def test_matches_sdk_writer(tmp_path):
    resilience = pytest.importorskip("opencomplai.resilience")
    key_dir = tmp_path / "keys"
    generate_keypair(key_dir)
    out = tmp_path / "r.json"
    resilience.run_suite(
        resilience.Target(agent=lambda task, ctx: "stopped"),
        log_path=tmp_path / "log.jsonl",
        out_path=out,
        signing_key=key_dir / "signing.key",
        only=["runaway_loop"],
    )
    code, res = _run(out, key_dir / "signing.pub")
    assert (code, res["status"]) == (0, "verified")
