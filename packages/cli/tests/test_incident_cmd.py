"""`opencomplai incident` command group: lifecycle, injected clock, exports, misuse."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from opencomplai_cli.main import app
from typer.testing import CliRunner

runner = CliRunner()

DECLARED = "2026-03-01T10:00:00Z"
AWARE = "2026-03-01T08:00:00Z"


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("OPENCOMPLAI_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setenv("OPENCOMPLAI_NOW", "2026-03-01T12:00:00Z")
    monkeypatch.chdir(tmp_path)  # default manifest path must not leak in from the repo
    monkeypatch.delenv("SIGNING_KEY_PRIVATE", raising=False)
    monkeypatch.setattr("opencomplai_cli.main._SIGNING_KEY", tmp_path / "no.key")


def _run(reg: Path, *args: str):
    return runner.invoke(app, ["incident", *args, "--file", str(reg)])


def _declare(reg: Path, cls: str | None = None):
    args = [
        "declare",
        "--system-id",
        "sys-1",
        "--description",
        "leak",
        "--aware-at",
        AWARE,
        "--declared-at",
        DECLARED,
    ]
    if cls:
        args += ["--class", cls]
    return _run(reg, *args)


def _status(reg: Path, *extra: str) -> dict:
    res = _run(reg, "status", "--output", "json", *extra)
    assert res.exit_code == 0, res.output
    return json.loads(res.stdout)["incidents"][0]


def test_declare_classify_notify_close_lifecycle(tmp_path: Path):
    reg = tmp_path / "r.json"
    res = _declare(reg)
    assert res.exit_code == 0
    assert "INC-0001" in res.stdout
    assert (
        _run(
            reg, "classify", "--id", "INC-0001", "--class", "critical_infrastructure"
        ).exit_code
        == 0
    )
    assert _status(reg)["state"] == "open"
    res = _run(
        reg, "notify", "--id", "INC-0001", "--party", "MA", "--kind", "authority"
    )
    assert res.exit_code == 0, res.output
    assert _status(reg)["state"] == "met"
    res = _run(reg, "close", "--id", "INC-0001", "--note", "fixed")
    assert res.exit_code == 0, res.output
    row = _status(reg)
    assert row["state"] == "met"
    assert row["closed"] is True


def test_status_overdue_then_met_with_injected_clock(tmp_path: Path, monkeypatch):
    reg = tmp_path / "r.json"
    _declare(reg, "critical_infrastructure")  # due 2026-03-03T08:00Z
    monkeypatch.setenv("OPENCOMPLAI_NOW", "2026-03-04T00:00:00Z")
    assert _status(reg)["state"] == "overdue"
    monkeypatch.setenv("OPENCOMPLAI_NOW", "2026-03-02T00:00:00Z")
    assert _status(reg)["state"] == "open"
    res = _run(
        reg,
        "notify",
        "--id",
        "INC-0001",
        "--party",
        "MA",
        "--kind",
        "authority",
        "--sent-at",
        "2026-03-02T09:00:00Z",
    )
    assert res.exit_code == 0
    monkeypatch.setenv("OPENCOMPLAI_NOW", "2026-03-04T00:00:00Z")
    assert _status(reg)["state"] == "met"


def test_unclassified_status_warns_no_clock(tmp_path: Path):
    reg = tmp_path / "r.json"
    _declare(reg)
    res = _run(reg, "status")
    assert res.exit_code == 0
    assert "no_clock" in res.stdout
    assert "unclassified" in res.stderr


def test_validation_errors_exit_2_and_leave_register_untouched(tmp_path: Path):
    reg = tmp_path / "r.json"
    _declare(reg)
    _run(
        reg,
        "close",
        "--id",
        "INC-0001",
        "--note",
        "done",
        "--closed-at",
        "2026-03-02T00:00:00Z",
    )
    before = reg.read_bytes()
    bad = [
        ["classify", "--id", "INC-9", "--class", "death"],
        [
            "declare",
            "--system-id",
            "s",
            "--description",
            "x",
            "--aware-at",
            DECLARED,
            "--declared-at",
            AWARE,
        ],
        ["close", "--id", "INC-0001", "--note", "again"],
        [
            "notify",
            "--id",
            "INC-0001",
            "--party",
            "MA",
            "--kind",
            "authority",
            "--sent-at",
            "junk",
        ],
        ["declare", "--system-id", "s", "--description", "x", "--declared-at", "junk"],
    ]
    for args in bad:
        res = _run(reg, *args)
        assert res.exit_code == 2, (args, res.output)
        assert reg.read_bytes() == before


def test_export_markdown_and_json_are_deterministic(tmp_path: Path):
    reg = tmp_path / "r.json"
    _declare(reg, "death")
    for fmt in ("md", "json"):
        outs = []
        for name in ("a", "b"):
            out = tmp_path / f"{name}.{fmt}"
            res = _run(
                reg, "export", "--id", "INC-0001", "--format", fmt, "--output", str(out)
            )
            assert res.exit_code == 0, res.output
            outs.append(out.read_bytes())
        assert outs[0] == outs[1]
        assert b"2026-03-11T08:00:00Z" in outs[0]
    res = _run(reg, "export", "--id", "INC-0001")
    assert res.exit_code == 0
    assert "# Incident INC-0001" in res.stdout


def test_status_lists_pending_manifest_contacts(tmp_path: Path):
    reg = tmp_path / "r.json"
    _declare(reg, "death")
    man = tmp_path / "m.json"
    man.write_text(
        json.dumps(
            {
                "system_id": "sys-1",
                "incident_contacts": [
                    {"kind": "authority", "party": "MA"},
                    {"kind": "deployer", "party": "Acme"},
                ],
            }
        )
    )
    _run(reg, "notify", "--id", "INC-0001", "--party", "ma", "--kind", "authority")
    assert _status(reg, "--manifest", str(man))["pending_contacts"] == ["Acme"]
    man.write_text("{bad")
    res = _run(reg, "status", "--manifest", str(man))
    assert res.exit_code == 0
    assert "unreadable" in res.stderr


def test_incident_group_is_registered_and_help_lists_subcommands():
    res = runner.invoke(app, ["incident", "--help"])
    assert res.exit_code == 0
    for sub in ("declare", "classify", "notify", "close", "status", "export"):
        assert sub in res.stdout


def test_declare_drives_state_to_incident_mode(tmp_path: Path):
    _declare(tmp_path / "r.json", "death")
    records = json.loads((tmp_path / "state" / "system-state.json").read_text())
    assert records["sys-1"]["state"] == "incident_mode"


def test_nis2_timeline_via_cli(tmp_path: Path):
    reg = tmp_path / "r.json"
    assert _declare(reg).exit_code == 0
    assert "nis2" not in _status(reg)
    assert _run(reg, "nis2", "--id", "INC-0001").exit_code == 0
    rows = {r["stage"]: r for r in _status(reg)["nis2"]}
    assert rows["early_warning"]["due_at"] == "2026-03-02T08:00:00Z"
    assert rows["notification"]["state"] == "open"
    res = _run(
        reg, "notify", "--id", "INC-0001", "--party", "CSIRT", "--kind", "authority",
        "--nis2-stage", "early_warning",
    )  # fmt: skip
    assert res.exit_code == 0, res.output
    st = _status(reg)
    assert {r["stage"]: r["state"] for r in st["nis2"]}["early_warning"] == "met"
    assert _run(reg, "nis2", "--id", "INC-0001", "--off").exit_code == 0
    assert "nis2" not in _status(reg)


# Register lookup: next to --manifest first, then the current folder.


def _manifest_in(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "system-manifest.json"
    manifest.write_text(json.dumps({"system_id": "sys-1"}), encoding="utf-8")
    return manifest


def _declare_with_manifest(manifest: Path):
    return runner.invoke(
        app,
        ["incident", "declare", "--description", "leak", "--manifest", str(manifest)],
    )


def test_declare_without_file_writes_register_and_log_next_to_manifest(
    tmp_path: Path,
):
    manifest = _manifest_in(tmp_path / "sub")
    res = _declare_with_manifest(manifest)
    assert res.exit_code == 0, res.output
    assert (tmp_path / "sub" / "incident-register.json").is_file()
    assert (tmp_path / "sub" / "incident-log.json").is_file()
    assert not (tmp_path / "incident-register.json").exists()
    assert "not found" not in " ".join(res.output.split())
    # later commands given the same --manifest find it
    res = runner.invoke(
        app,
        ["incident", "status", "--output", "json", "--manifest", str(manifest)],
    )
    assert res.exit_code == 0, res.output
    assert json.loads(res.stdout)["incidents"][0]["id"] == "INC-0001"
    res = runner.invoke(
        app,
        ["incident", "close", "--id", "INC-0001", "--note", "fixed",
         "--manifest", str(manifest)],
    )  # fmt: skip
    assert res.exit_code == 0, res.output


def test_register_in_current_folder_is_used_when_none_beside_manifest(
    tmp_path: Path,
):
    assert _declare(tmp_path / "incident-register.json").exit_code == 0
    manifest = _manifest_in(tmp_path / "sub")
    res = runner.invoke(
        app,
        ["incident", "status", "--output", "json", "--manifest", str(manifest)],
    )
    assert res.exit_code == 0, res.output
    assert json.loads(res.stdout)["incidents"][0]["id"] == "INC-0001"
    assert not (tmp_path / "sub" / "incident-register.json").exists()


def test_declare_with_missing_given_file_warns_and_creates_it(tmp_path: Path):
    reg = tmp_path / "new.json"
    res = _declare(reg)
    assert res.exit_code == 0, res.output
    assert "not found" in " ".join(res.output.split())
    assert reg.is_file()


@pytest.mark.parametrize(
    "args",
    [
        ["classify", "--id", "INC-0001", "--class", "death"],
        ["notify", "--id", "INC-0001", "--party", "MA", "--kind", "authority"],
        ["nis2", "--id", "INC-0001"],
        ["status", "--output", "json"],
        ["export", "--id", "INC-0001"],
        ["template", "--kind", "authority", "--id", "INC-0001"],
        ["close", "--id", "INC-0001", "--note", "fixed"],
    ],
)
def test_every_subcommand_finds_the_register_next_to_the_manifest(
    tmp_path: Path, args: list[str]
):
    manifest = _manifest_in(tmp_path / "sub")
    assert _declare_with_manifest(manifest).exit_code == 0
    res = runner.invoke(app, ["incident", *args, "--manifest", str(manifest)])
    assert res.exit_code == 0, res.output
    assert not (tmp_path / "incident-register.json").exists()
    assert "not found" not in " ".join(res.output.split())


def test_missing_given_file_warns_on_a_read(tmp_path: Path):
    res = _run(tmp_path / "gone.json", "status", "--output", "json")
    err = " ".join(res.stderr.split())
    assert "incident register" in err
    assert "not found" in err
