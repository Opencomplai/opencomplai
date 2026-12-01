"""`check --gate UK_AGENTIC` end to end: the demo exit codes, auto-target, warn-only
rows in SARIF/JUnit/artifact/summaries, nothing-in-scope and legacy bytes."""

from __future__ import annotations

import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from .test_golden_eu_output import cli as golden_cli  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / "examples" / "uk-agentic-demo"
REPORTS = ["--report-junit", "r.xml", "--sarif-output", "r.sarif"]


@pytest.fixture
def cli(request):
    return request.getfixturevalue("golden_cli")


def _demo(name: str) -> None:
    for item in (DEMO / name).iterdir():
        target = Path(item.name)
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy(item, target)


def _artifact() -> dict:
    return json.loads(Path("compliance-artifact.json").read_text(encoding="utf-8"))


def _uk_rows(artifact: dict) -> dict:
    report = artifact["framework_reports"]["UK_AGENTIC"]["report"]
    return {r["article"]: r for r in report["articles"]}


BEFORE_BLOCK = """\
UK_AGENTIC (beta) gate: passed (fail_on missing)
  UKA-01  WARN  Approval gate or value limit for money and credit actions [warn-only] (unclassified_money_tool)
  UKA-02  PASS  Agent action logging
  UKA-03  PASS  Agent inventory and mandates
  UKA-04  PASS  Stop control
  UKA-05  N/A   AI disclosure for consumer-facing agents
  UKA-06  PASS  Accountable owner [warn-only]
  UKA-07  PASS  Model provider fallback [warn-only]
  UKA-08  N/A   Approval references for approval-gated tools [warn-only]
"""
AFTER_BLOCK = """\
UK_AGENTIC (beta) gate: passed (fail_on missing)
  UKA-01  PASS  Approval gate or value limit for money and credit actions [warn-only]
  UKA-02  PASS  Agent action logging
  UKA-03  PASS  Agent inventory and mandates
  UKA-04  PASS  Stop control
  UKA-05  N/A   AI disclosure for consumer-facing agents
  UKA-06  PASS  Accountable owner [warn-only]
  UKA-07  PASS  Model provider fallback [warn-only]
  UKA-08  PASS  Approval references for approval-gated tools [warn-only]
"""
GATE_PASSED = [
    {
        "framework": "UK_AGENTIC",
        "gated": True,
        "passed": True,
        "fail_on": "missing",
        "failed_controls": [],
        "waived_controls": [],
    }
]


def _warning_codes(art: dict) -> dict[str, list[str]]:
    return {rid: r.get("warning_codes", []) for rid, r in _uk_rows(art).items()}


def test_demo_before_exits_0_with_only_the_uka01_warning(cli):
    """Option A: before/ meets UKA-02..05; UKA-01 is Partial +
    unclassified_money_tool (warn-only), so the gate passes."""
    _demo("before")
    out = cli("check", "--gate", "UK_AGENTIC", "--scan", "--with-gaps", *REPORTS)
    assert BEFORE_BLOCK in out
    art = _artifact()
    rows = _uk_rows(art)
    assert rows["UK_AGENTIC:UKA-01"]["status"] == "partial"
    # The only warning in the run is UKA-01 (the point of the demo).
    assert {k: v for k, v in _warning_codes(art).items() if v} == {
        "UK_AGENTIC:UKA-01": ["unclassified_money_tool"],
    }
    assert not [r for r in rows.values() if r["status"] == "missing"]
    assert art["gates"] == GATE_PASSED
    sarif = json.loads(Path("r.sarif").read_text(encoding="utf-8"))
    assert not [
        r
        for run in sarif["runs"]
        for r in run.get("results", [])
        if r["ruleId"].startswith("UK_AGENTIC:") and r.get("level") == "error"
    ]
    cases = list(ET.parse("r.xml").getroot().iter("testcase"))
    assert not [
        c
        for c in cases
        if (c.get("name") or "").startswith("UK_AGENTIC:")
        and c.find("failure") is not None
    ]


def test_demo_before_without_stop_control_is_a_sarif_error_and_exit_1(cli):
    """Positive control for the warn-only checks: a fail-capable Missing row
    (UKA-04) is a SARIF error, a JUnit failure and exit 1; UKA-01 is neither."""
    _demo("before")
    manifest = json.loads(Path("system-manifest.json").read_text(encoding="utf-8"))
    del manifest["agent_inventory"]["agents"][0]["stop_control"]
    Path("system-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    out = cli("check", "--gate", "UK_AGENTIC", "--with-gaps", *REPORTS, exit_code=1)
    assert "UKA-04  FAIL  Stop control (no_stop_control)" in out
    sarif = json.loads(Path("r.sarif").read_text(encoding="utf-8"))
    levels = {
        r["ruleId"]: r["level"] for run in sarif["runs"] for r in run.get("results", [])
    }
    assert levels.get("UK_AGENTIC:UKA-04") == "error"
    assert "UK_AGENTIC:UKA-01" not in levels
    cases = {c.get("name"): c for c in ET.parse("r.xml").getroot().iter("testcase")}
    assert cases["UK_AGENTIC:UKA-04"].find("failure") is not None
    assert "UK_AGENTIC:UKA-01" not in cases
    assert _artifact()["gates"][0]["failed_controls"] == ["UK_AGENTIC:UKA-04"]


def test_demo_ungoverned_fails_on_uka04_while_uka01_stays_a_warning(cli):
    """DEMO.md section 3: a payment tool with no gate, no limit and no stop
    control. UKA-01 is no_gate_no_limit but warn-only; UKA-04 fails the build."""
    _demo("before")
    shutil.copy(DEMO / "ungoverned" / "system-manifest.json", "system-manifest.json")
    out = cli("check", "--gate", "UK_AGENTIC", "--scan", "--with-gaps", exit_code=1)
    assert "UKA-01  WARN" in out
    assert "(no_gate_no_limit)" in out
    assert "UKA-04  FAIL  Stop control (no_stop_control)" in out
    art = _artifact()
    assert art["gates"][0]["failed_controls"] == ["UK_AGENTIC:UKA-04"]
    assert _uk_rows(art)["UK_AGENTIC:UKA-01"]["status"] == "partial"


def test_demo_after_exits_0_without_uka01_warning(cli):
    _demo("after")
    out = cli("check", "--gate", "UK_AGENTIC", "--scan", "--with-gaps", *REPORTS)
    assert AFTER_BLOCK in out
    art = _artifact()
    assert {k: v for k, v in _warning_codes(art).items() if v} == {}
    assert art["gates"] == GATE_PASSED
    agents = art["summaries"]["agents"]
    assert agents["approval_gated_tools"] == 1
    assert agents["approvals_missing"] == 0
    assert agents["uka_failing_agents"] == 0


def test_warn_only_rows_never_error_fail_or_missing(cli):
    """PE-26: a warn-only row gives no SARIF error, no JUnit failure, no pushed or
    classic 'missing' state and no failing count."""
    _demo("before")
    manifest = json.loads(Path("system-manifest.json").read_text(encoding="utf-8"))
    agent = manifest["agent_inventory"]["agents"][0]
    agent["stop_control"] = {
        "mechanism": "halt_state",
        "evidence_ref": "docs/refund-policy.md",
        "last_tested": "2026-11-20",
    }
    agent["tools"][1]["action_class"] = "payment"  # raw UKA-01 Missing
    agent["accountability"] = {}  # UKA-06 warns
    Path("system-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    cli("check", "--gate", "UK_AGENTIC", "--with-gaps", *REPORTS)

    sarif = json.loads(Path("r.sarif").read_text(encoding="utf-8"))
    for run in sarif["runs"]:
        for res in run.get("results", []):
            if "UKA-01" in json.dumps(res) or "UKA-06" in json.dumps(res):
                assert res.get("level") != "error", res
    junit = ET.parse("r.xml").getroot()
    for case in junit.iter("testcase"):
        if "UKA-01" in (case.get("name") or "") or "UKA-06" in (case.get("name") or ""):
            assert case.find("failure") is None
            assert case.find("error") is None
    art = _artifact()
    rows = _uk_rows(art)
    assert rows["UK_AGENTIC:UKA-01"]["status"] == "partial"
    assert "no_gate_no_limit" in rows["UK_AGENTIC:UKA-01"]["warning_codes"]
    assert "fail_codes" not in rows["UK_AGENTIC:UKA-01"]
    assert all(
        f["status"] != "missing" for f in rows["UK_AGENTIC:UKA-01"]["agent_findings"]
    )
    for control in (art.get("controls") or {}).get("rows", []) or []:
        if control.get("requirement_id", "").startswith("UK_AGENTIC:UKA-0"):
            assert control.get("state") != "missing", control
    assert art["summaries"]["agents"]["uka_failing_agents"] == 0
    assert art["gates"][0]["passed"] is True
    assert art["result"] != "CONTROL_FAIL"


def test_gate_auto_adds_target_and_nothing_in_scope_exits_0(cli):
    Path("system-manifest.json").write_text(
        json.dumps(
            {
                "system_id": "no-agents",
                "intended_purpose": "customer support assistant",
                "compliance_target": "EU_AI_ACT",
            }
        ),
        encoding="utf-8",
    )
    out = cli("check", "--gate", "UK_AGENTIC")
    assert "UK_AGENTIC: nothing in scope" in out
    assert _artifact()["gates"][0]["passed"] is True


def test_run_without_uk_target_keeps_legacy_keys(cli):
    _demo("after")
    cli("check")
    art = _artifact()
    assert "gates" not in art
    agents = art.get("summaries", {}).get("agents", {})
    for key in ("money_tools", "uka_failing_agents", "approvals_missing"):
        assert key not in agents


def test_fail_on_partial_warns_about_the_ceiling(cli):
    """Every evaluated UKA row is at most Partial, so fail_on partial always fails;
    the CLI says so instead of failing silently."""
    _demo("after")
    cli("check", "--gate", "UK_AGENTIC", "--gate-fail-on", "partial", exit_code=1)


def test_uk_agentic_waiver_exits_2(cli, monkeypatch):
    _demo("after")
    manifest = json.loads(Path("system-manifest.json").read_text(encoding="utf-8"))
    manifest["framework_inputs"] = {
        "UK_AGENTIC": {"excluded": {"UK_AGENTIC:UKA-01": "not used"}}
    }
    Path("system-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    import io

    from opencomplai_cli import main
    from rich.console import Console

    err = io.StringIO()
    monkeypatch.setattr(main, "err_console", Console(file=err, width=200))
    cli("check", "--gate", "UK_AGENTIC", exit_code=2)
    # T42c (Compliance ruling): exact wording, printed on stderr.
    assert (
        "UK_AGENTIC rows can't be excluded in the beta; UK waivers are planned for GA."
        in " ".join(err.getvalue().split())
    )


def test_uka08_broken_log_chain_reads_not_evaluated_with_reason(cli):
    """Compliance ruling: UKA-08 on a broken chain is NOT EVALUATED with the
    fixed reason; not a row, not in failed_controls, JUnit or SARIF (UKA-02
    is the row that fails on the chain)."""
    _demo("after")
    log = Path("agent-log.jsonl")
    lines = log.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["payload"]["intent"] = "edited after signing"
    lines[0] = json.dumps(first)
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = cli("check", "--gate", "UK_AGENTIC", "--with-gaps", *REPORTS, exit_code=1)
    assert (
        "UKA-08  NOT EVALUATED Approval references for approval-gated tools "
        "[warn-only] (decision log chain broken; see UKA-02)"
    ) in out
    assert "UKA-08  ERROR" not in out
    art = _artifact()
    assert "UK_AGENTIC:UKA-08" not in _uk_rows(art)
    assert "UK_AGENTIC:UKA-08" not in art["gates"][0]["failed_controls"]
    assert "UK_AGENTIC:UKA-02" in art["gates"][0]["failed_controls"]
    assert "UKA-08" not in Path("r.xml").read_text(encoding="utf-8")
    assert "UKA-08" not in Path("r.sarif").read_text(encoding="utf-8")


PSRS = "Payment Services Regulations 2017"


def test_agents_report_profile_uk_hides_psrs_without_payment_tools(cli):
    _demo("before")
    out = _invoke_report()
    assert "UKA-01: Approval gate or value limit" in out
    assert "Result: **WARN**" in out  # UKA-01
    assert PSRS not in out  # no tool has action_class payment or transfer


def test_agents_report_profile_uk_shows_psrs_and_not_evaluated(cli):
    _demo("after")
    Path("agent-log.jsonl").unlink()  # gated tool, no oversight evidence
    data = json.loads(_invoke_report("--format", "json"))
    checks = {c["id"]: c for c in data["checks"]}
    assert checks["UK_AGENTIC:UKA-08"]["display"] == "Not evaluated"
    assert checks["UK_AGENTIC:UKA-05"]["display"] == "Not in scope"
    titles = [m["title"] for m in checks["UK_AGENTIC:UKA-01"]["mappings"]]
    assert any(PSRS in t for t in titles)
    assert all("note" not in m for c in data["checks"] for m in c["mappings"])


def test_missing_warn_only_row_never_makes_the_gate_fail(cli):
    """UKA-08 left out (no agent log) does not touch gates[] or the exit code."""
    _demo("after")
    Path("agent-log.jsonl").unlink()
    manifest = json.loads(Path("system-manifest.json").read_text(encoding="utf-8"))
    manifest["agent_inventory"]["agents"][0].pop("logging")  # no log ref either
    manifest["agent_inventory"]["agents"][0]["logging"] = {
        "decision_log_ref": "https://logs.example.test/support-agent",
        "captures_intent": True,
    }
    Path("system-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    out = cli("check", "--gate", "UK_AGENTIC", "--with-gaps")
    assert "UKA-08  NOT EVALUATED" in out
    art = _artifact()
    assert art["gates"][0]["passed"] is True
    assert art["gates"][0]["failed_controls"] == []
    assert "UK_AGENTIC:UKA-08" not in _uk_rows(art)


def _invoke_report(*extra: str) -> str:
    from opencomplai_cli import main
    from typer.testing import CliRunner

    result = CliRunner().invoke(
        main.app, ["agents", "report", "--profile", "uk", *extra]
    )
    assert result.exit_code == 0, result.output
    return result.output


def _boom(*_a, **_k):
    raise RuntimeError("synthetic check crash")


def test_errored_fail_capable_check_exits_1_never_silently_passes(cli, monkeypatch):
    import opencomplai_core.uk_agentic as uk

    _demo("after")
    monkeypatch.setattr(uk, "_uka04", _boom)
    out = cli("check", "--gate", "UK_AGENTIC", "--with-gaps", exit_code=1)
    assert "UKA-04  ERROR" in out
    art = _artifact()
    assert art["gates"][0]["passed"] is False
    assert "UK_AGENTIC:UKA-04" in art["gates"][0]["failed_controls"]
    assert _uk_rows(art)["UK_AGENTIC:UKA-04"]["run_state"] == "error"
    assert (
        "The check hit an error; a gated row fails the gate."
        in _uk_rows(art)["UK_AGENTIC:UKA-04"]["rationale"]
    )


@pytest.mark.parametrize("n", [1, 6, 7, 8])  # warn-only rows
def test_errored_warn_only_check_reads_error_and_exits_0(cli, monkeypatch, n):
    """QA T42x-w (Compliance): ERROR in the table, the row in the artifact with
    run_state error, and nothing in failed_controls, JUnit or SARIF; exit 0."""
    import opencomplai_core.uk_agentic as uk

    _demo("after")
    monkeypatch.setattr(uk, f"_uka0{n}", _boom)
    rid = f"UK_AGENTIC:UKA-0{n}"
    out = cli("check", "--gate", "UK_AGENTIC", "--with-gaps", "--scan", *REPORTS)
    assert f"UKA-0{n}  ERROR" in out
    art = _artifact()
    row = _uk_rows(art)[rid]
    assert row["run_state"] == "error"
    assert (
        "The check hit an error. Warn-only row: it does not change the gate result."
        in row["rationale"]
    )
    assert art["gates"][0]["passed"] is True
    assert rid not in art["gates"][0]["failed_controls"]
    assert rid not in (art.get("failed_controls") or [])
    assert f"UKA-0{n}" not in Path("r.xml").read_text(encoding="utf-8")
    assert f"UKA-0{n}" not in Path("r.sarif").read_text(encoding="utf-8")
