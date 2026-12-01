"""`controls queue` and `controls assign --due-at` (T068): missing and stale evidence
queued with an owner and a deadline."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import opencomplai_cli.main as main_module
import pytest
from opencomplai_cli.main import app
from typer.testing import CliRunner

sys.path.insert(0, str(Path(__file__).parent))
from test_controls_cmd import SYSTEM_ID, _control, _FakeVault

runner = CliRunner()


@pytest.fixture
def vault(monkeypatch):
    monkeypatch.setenv("OPENCOMPLAI_VAULT_URL", "http://fake-vault.invalid")
    monkeypatch.setenv("OPENCOMPLAI_NOW", "2026-06-01T00:00:00+00:00")
    fake = _FakeVault()
    monkeypatch.setattr(main_module, "_vault_request", fake)
    return fake


def _queue() -> list[dict]:
    res = runner.invoke(
        app, ["controls", "queue", "--system-id", SYSTEM_ID, "--output", "json"]
    )
    assert res.exit_code == 0, res.output
    return json.loads(res.stdout)["queue"]


def test_queue_lists_missing_stale_and_pending_with_owner_and_deadline(vault):
    vault.seed(
        _control("c-ok", state="satisfied", last_evidence_at="2026-05-30T00:00:00+00:00",
                 due_at="2027-01-01T00:00:00+00:00"),
        _control("c-late", article_ref="Art. 10", owner="a@x.eu", due_at="2026-05-01"),
        _control("c-soon", article_ref="Art. 11", due_at="2026-07-01T00:00:00+00:00"),
        _control("c-none", article_ref="Art. 12"),
        _control("c-pend", article_ref="Art. 13", state="pending_review"),
        _control("c-ttl", article_ref="Art. 14", state="satisfied",
                 last_evidence_at="2025-01-01T00:00:00+00:00",
                 due_at="2025-03-01T00:00:00+00:00"),
    )  # fmt: skip
    rows = _queue()
    assert [r["control_id"] for r in rows] == [
        "c-ttl",
        "c-late",
        "c-soon",
        "c-none",
        "c-pend",
    ]
    by = {r["control_id"]: r for r in rows}
    assert by["c-ttl"]["reason"] == "ttl_expired"
    assert by["c-late"]["overdue"] is True
    assert by["c-late"]["owner"] == "a@x.eu"
    assert by["c-soon"]["overdue"] is False
    assert by["c-none"]["needs_owner"] is True
    assert "c-ok" not in by


def test_assign_sets_a_deadline_and_rejects_a_bad_one(vault):
    vault.seed(_control("c-1"))
    base = ["controls", "assign", "c-1", "--system-id", SYSTEM_ID, "--owner", "a@x.eu"]
    bad = runner.invoke(app, [*base, "--due-at", "next week"])
    assert bad.exit_code == 2
    assert vault.controls[SYSTEM_ID]["c-1"]["due_at"] is None
    ok = runner.invoke(app, [*base, "--due-at", "2026-09-01"])
    assert ok.exit_code == 0, ok.output
    assert vault.controls[SYSTEM_ID]["c-1"]["due_at"] == "2026-09-01"
    assert _queue()[0]["due_at"] == "2026-09-01"
