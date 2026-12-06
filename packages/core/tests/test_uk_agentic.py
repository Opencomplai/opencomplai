"""UK_AGENTIC (beta) checks UKA-01..08: engine rules, PE-26 cap, ingest hygiene."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest
from opencomplai_core.models import UK_AGENTIC_WAIVER_ERROR, GapStatus, SystemManifest
from opencomplai_core.signed_log import SignedLog
from opencomplai_core.signing import SigningDomain
from opencomplai_core.uk_agentic import (
    ALL_WARNING_CODES,
    FAIL_CODES,
    NOTE_CODES,
    ROW_IDS,
    WARNING_CODES,
    NotApplicable,
    NotEvaluated,
    applicable_limit,
    classify_tool_name,
    evaluate,
    limit_verdict,
    load_agent_log,
    normalise_mechanism,
    to_row,
    uk_agent_counts,
    uk_display_status,
    uk_row_status,
)

TODAY = date(2026, 11, 27)
FIX = Path(__file__).parent / "fixtures" / "uk_agentic"


def _agent(**over) -> dict:
    agent = {
        "id": "support-agent",
        "name": "Support agent",
        "tools": [{"name": "lookup_order", "kind": "function", "side_effects": False}],
        "models": [
            {
                "provider": "openai",
                "model": "gpt-4.1",
                "fallback": {"provider": "anthropic", "model": "claude-sonnet-4"},
            }
        ],
        "mandate": {
            "permitted_actions": ["tool:lookup_order"],
            "granted_by": "Head of Ops",
            "granted_at": "2026-11-01",
            "expires_at": "2027-11-30",
            "review_cadence": "quarterly",
        },
        "logging": {
            "decision_log_ref": "https://example.test/log",
            "captures_intent": True,
        },
        "autonomy": "supervised",
        "consumer_facing": False,
        "stop_control": {
            "mechanism": "halt_state",
            "evidence_ref": "https://example.test/runbook",
            "last_tested": "2026-11-20",
        },
        "accountability": {
            "business_owner_role": "Head of Customer Operations",
            "technical_owner_role": "Platform Engineering Lead",
        },
    }
    agent.update(over)
    return agent


def _manifest(*agents: dict, **over) -> SystemManifest:
    doc = {
        "system_id": "uk-test",
        "intended_purpose": "customer support assistant",
        "compliance_target": "EU_AI_ACT",
    }
    if agents:
        doc["agent_inventory"] = {"agents": list(agents)}
    doc.update(over)
    return SystemManifest.model_validate(doc)


def _money_tool(**over) -> dict:
    tool = {"name": "refund_customer", "kind": "function", "side_effects": True}
    tool.update(over)
    return tool


def _with_tool(tool: dict, limits: dict | None = None, **over) -> dict:
    agent = _agent(**over)
    agent["tools"] = [*agent["tools"], tool]
    agent["mandate"]["permitted_actions"].append(f"tool:{tool['name']}")
    if limits is not None:
        agent["mandate"]["limits"] = limits
    return agent


def _results(manifest, **kw):
    return evaluate(manifest, None, today=TODAY, **kw)


def _uka(manifest, n: int, **kw):
    return _results(manifest, **kw)[ROW_IDS[n - 1]]


def _write_log(path: Path, entries: list[dict]) -> Path:
    log = SignedLog(path, SigningDomain.AGENT_LOG)
    for i, e in enumerate(entries, 1):
        payload = {
            "agent_id": "support-agent",
            "mandate_ref": None,
            "intent": "do it",
            "tool": "refund_customer",
            "input_hash": "sha256:" + "0" * 64,
            "outcome": "success",
            "outside_mandate": False,
            **e,
        }
        log.append(payload, ts=f"2026-11-27T10:00:{i:02d}+00:00")
    return path


# --- enums -------------------------------------------------------------------------


def test_warning_code_enum_is_the_30_in_spec_order():
    assert len(WARNING_CODES) == 30
    assert WARNING_CODES[0] == "mandate_expiring"
    assert WARNING_CODES[-1] == "undeclared_in_sample_path"
    for code in ("limit_zero", "evidence_url_unchecked", "scan_not_run",
                 "possible_regulated_activity", "limit_unresolved", "limit_implausible"):  # fmt: skip
        assert code in WARNING_CODES
    for code in ("mechanism_unreleased", "classify_tool", "control_missing",
                 "declared_not_detected", "fallback_same_provider", "no_granted_by",
                 "autonomy_unset", "no_models"):  # fmt: skip
        assert code not in WARNING_CODES + NOTE_CODES
    assert "no_gate_no_limit" in WARNING_CODES
    assert "unclassified_money_tool" in WARNING_CODES
    assert ALL_WARNING_CODES == WARNING_CODES
    assert not set(NOTE_CODES) & set(WARNING_CODES)
    assert "control_missing" not in WARNING_CODES + FAIL_CODES


def test_ingest_schema_enum_matches_the_engine():
    root = Path(__file__).resolve().parents[3]
    path = root / "dashboard-saas" / "schemas" / "first_scan_status.schema.json"
    if not path.is_file():
        pytest.skip("the dashboard schema is not in this tree")
    schema = json.loads(path.read_text(encoding="utf-8"))
    defs = schema["$defs"]
    assert tuple(defs["UkWarningCode"]["enum"]) == ALL_WARNING_CODES
    fail = defs["ArticleGapStatus"]["properties"]["fail_codes"]["items"]["enum"]
    assert tuple(fail) == FAIL_CODES


# --- UKA-01 ------------------------------------------------------------------------


def test_t01_keyword_match_without_action_class_is_unclassified_only():
    """QA v0.2 T01: no action_class + keyword match -> Partial + unclassified_money_tool."""
    m = _manifest(_with_tool(_money_tool()))
    row = to_row(_uka(m, 1), fail_capable=False)
    assert row.status is GapStatus.PARTIAL
    assert row.warning_codes == [
        "unclassified_money_tool"
    ]  # spec F2: no heuristic_match
    assert row.fail_codes is None


def test_t01b_payment_class_without_gate_or_limit_is_no_gate_no_limit():
    """QA v0.2 T01b: action_class payment, no gate or limit -> Partial + no_gate_no_limit."""
    m = _manifest(_with_tool(_money_tool(action_class="payment")))
    row = to_row(_uka(m, 1), fail_capable=False)
    assert row.status is GapStatus.PARTIAL
    assert row.warning_codes == ["no_gate_no_limit"]
    assert row.fail_codes is None


def test_uka01_raw_status_is_missing_when_promoted():
    m = _manifest(_with_tool(_money_tool(action_class="payment")))
    row = to_row(_uka(m, 1), fail_capable=True)
    assert row.status is GapStatus.MISSING
    assert row.fail_codes == ["no_gate_no_limit"]


_UKA01_PREFIX = "Money or credit tools: "
_CEILING_TEXT = " Declared, not verified (UK_AGENTIC beta)."


def _uka01_rationale(manifest) -> str:
    text = to_row(_uka(manifest, 1), fail_capable=False).rationale
    assert text.startswith(_UKA01_PREFIX)
    assert text.endswith(_CEILING_TEXT)
    return text[len(_UKA01_PREFIX) : -len(_CEILING_TEXT)]


def test_uka01_rationale_t01b_counts_the_failing_agent_once():
    """QA 4ba63544 P3: T01b (payment class, no gate, no limit) is one failing agent,
    not also a warned one, and the text names no cause the row doesn't have."""
    t01b = _manifest(_with_tool(_money_tool(action_class="payment")))
    assert _uka01_rationale(t01b) == (
        "1 in scope across 1 agent(s); 1 agent(s) with a classified tool that has "
        "no approval gate or valid limit."
    )
    # Same agent with a warning as well (an advice tool): still counted once.
    both = _with_tool(_money_tool(action_class="payment"))
    both["tools"].append(
        {
            "name": "suggest_product",
            "kind": "function",
            "side_effects": True,
            "action_class": "advice",
        }
    )
    row = to_row(_uka(_manifest(both), 1), fail_capable=False)
    assert row.warning_codes == ["no_gate_no_limit", "possible_regulated_activity"]
    assert _uka01_rationale(_manifest(both)) == (
        "1 in scope across 1 agent(s); 1 agent(s) with a classified tool that has "
        "no approval gate or valid limit."
    )


def test_uka01_rationale_failing_and_warned_only_agents():
    failing = _with_tool(_money_tool(action_class="payment"))
    warned = _with_tool(_money_tool(), id="agent-b")
    assert _uka01_rationale(_manifest(failing, warned)) == (
        "2 in scope across 2 agent(s); 1 agent(s) with a classified tool that has "
        "no approval gate or valid limit; 1 more agent(s) with warnings only."
    )


def test_uka01_rationale_unclassified_only():
    assert _uka01_rationale(_manifest(_with_tool(_money_tool()))) == (
        "1 in scope across 1 agent(s); 0 agent(s) with a classified tool that has "
        "no approval gate or valid limit; 1 agent(s) with warnings only."
    )


def test_uka01_rationale_clean():
    clean = _with_tool(_money_tool(action_class="payment", requires_approval=True))
    assert _uka01_rationale(_manifest(clean)) == (
        "1 in scope across 1 agent(s); 0 agent(s) with a classified tool that has "
        "no approval gate or valid limit."
    )


def _promote_uka01(monkeypatch):
    """UKA-01 as if promoted: `fail_capable: true` in the pack data (one-line data
    change, PE-26)."""
    import dataclasses

    from opencomplai_core import frameworks

    pack = frameworks.FRAMEWORKS["UK_AGENTIC"]
    reqs = {k: dict(v) for k, v in frameworks.pack_requirements(pack).items()}
    reqs[ROW_IDS[0]]["fail_capable"] = True
    monkeypatch.setitem(
        frameworks.FRAMEWORKS,
        "UK_AGENTIC",
        dataclasses.replace(pack, requirements_data=reqs),
    )
    assert frameworks.fail_capable(ROW_IDS[0])


def test_unclassified_money_tool_stays_a_warning_after_uka01_promotion(monkeypatch):
    """uka-check-specs UKA-01 F2: unclassified_money_tool stays WARN after promotion.
    It lands in warning_codes, never in fail_codes, and does not fail the gate."""
    from opencomplai_core.frameworks import evaluate_targets, gate_failures

    _promote_uka01(monkeypatch)
    m = _manifest(_with_tool(_money_tool()))  # keyword match, no action_class
    row = to_row(_uka(m, 1), fail_capable=True)
    assert row.status is GapStatus.PARTIAL
    assert row.warning_codes == ["unclassified_money_tool"]
    assert not row.fail_codes
    for finding in row.agent_findings or []:
        assert finding.status is GapStatus.PARTIAL
        assert finding.warning_codes == ["unclassified_money_tool"]
    reports = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    (uk_row,) = [
        r for r in reports["UK_AGENTIC"].report.articles if r.article == ROW_IDS[0]
    ]
    assert uk_row.warning_codes == ["unclassified_money_tool"]
    assert not uk_row.fail_codes
    assert ROW_IDS[0] not in gate_failures(reports, ["UK_AGENTIC"], "missing")
    # A classified payment tool with no gate or limit does fail once promoted.
    paid = _manifest(_with_tool(_money_tool(action_class="payment")))
    reports = evaluate_targets(paid, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    assert ROW_IDS[0] in gate_failures(reports, ["UK_AGENTIC"], "missing")


def test_unclassified_money_tool_row_unchanged_in_0_17_0():
    """0.17.0 (UKA-01 warn-only): the row reads as before, Partial with the warning
    only, outside the gate; the rationale counts it as a warning, not a failure."""
    from opencomplai_core.frameworks import (
        evaluate_targets,
        fail_capable,
        gate_failures,
    )

    assert not fail_capable(ROW_IDS[0])
    m = _manifest(_with_tool(_money_tool()))
    reports = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    (row,) = [
        r for r in reports["UK_AGENTIC"].report.articles if r.article == ROW_IDS[0]
    ]
    assert row.status is GapStatus.PARTIAL
    assert row.warning_codes == ["unclassified_money_tool"]
    assert not row.fail_codes
    assert uk_display_status(row) == "WARN"
    assert [(f.status, f.warning_codes) for f in row.agent_findings] == [
        (GapStatus.PARTIAL, ["unclassified_money_tool"])
    ]
    assert row.rationale.startswith(
        "Money or credit tools: 1 in scope across 1 agent(s); 0 agent(s) with a "
        "classified tool that has no approval gate or valid limit; 1 agent(s) with "
        "warnings only."
    )
    for fail_on in ("missing", "partial", "unverified"):
        assert ROW_IDS[0] not in gate_failures(reports, ["UK_AGENTIC"], fail_on)


@pytest.mark.parametrize(
    ("tool", "limits"),
    [
        (_money_tool(action_class="payment", requires_approval=True), None),
        (_money_tool(action_class="payment"), {"max_value_per_action": 250}),
        (_money_tool(action_class="payment"), {"tool:refund_customer": "£1,000"}),
    ],
)
def test_uka01_gate_or_limit_satisfies(tool, limits):
    row = to_row(_uka(_manifest(_with_tool(tool, limits)), 1), fail_capable=False)
    assert row.status is GapStatus.PARTIAL
    assert not row.warning_codes


def test_uka01_count_limit_only_and_nonstandard_key_warn():
    t = _money_tool(action_class="payment")
    count = to_row(_uka(_manifest(_with_tool(t, {"max_actions_per_day": 5})), 1))
    assert "count_limit_only" in count.warning_codes
    odd = to_row(_uka(_manifest(_with_tool(t, {"refund_cap": 100})), 1))
    assert "limit_key_nonstandard" in odd.warning_codes
    assert "no_gate_no_limit" not in (odd.warning_codes or [])


def test_uka01_not_applicable_without_money_tools():
    assert _uka(_manifest(_agent()), 1).not_applicable is not None


def test_uka01_transfer_handoff_is_not_money():
    m = _manifest(_with_tool(_money_tool(name="transfer_to_billing_agent")))
    assert _uka(m, 1).not_applicable is not None


@pytest.mark.parametrize(
    ("value", "verdict"),
    [
        (250, "ok"),
        ("£1,000", "ok"),
        ("GBP 1,000.50", "ok"),
        ("1e3", "ok"),
        (0, "disabled"),
        (1e9, "implausible"),
        (float("inf"), "implausible"),
        ("${REFUND_LIMIT}", "unresolved"),
        ("USD $5", "invalid"),  # T54d: two currency markers
        ("lots", "invalid"),
    ],
)
def test_limit_parser(value, verdict):
    assert limit_verdict(value) == verdict


def test_applicable_limit_global_key():
    from opencomplai_core.agent_inventory import AgentTool

    tool = AgentTool(name="refund_customer", kind="function")
    assert applicable_limit(tool, {"max_value_per_day": "€500"}).satisfied


def _holdout(name: str) -> list[list]:
    return json.loads((FIX / name).read_text(encoding="utf-8"))["tools"]


def test_holdout_benign_set_has_zero_false_positives():
    """QA held-out benign set, side_effects as declared: zero FP (target)."""
    flagged = []
    for name, money, side_effects in _holdout("tool_name_holdout.json"):
        if money:
            continue
        tool = {"name": name, "kind": "function", "side_effects": side_effects}
        res = _uka(_manifest(_with_tool(tool)), 1)
        if any("unclassified_money_tool" in a.fail_codes for a in res.agents):
            flagged.append(name)
    assert flagged == []


def test_holdout_and_corpus_rates_are_pinned():
    """FP/FN of the name classifier, pinned so a change is a decision."""

    def rates(rows):
        fp = sorted(
            n for n, money, _ in rows if classify_tool_name(n) == "money" and not money
        )
        fn = sorted(
            n for n, money, _ in rows if classify_tool_name(n) != "money" and money
        )
        return fp, fn

    assert rates(_holdout("tool_name_holdout.json")) == (
        [],
        ["executeSwap", "release_escrow"],
    )
    assert rates(_holdout("tool_name_corpus.json")) == (
        ["borrow_library_book", "reconcile_payments", "reorder_list_items"],
        ["check_and_pay_invoice"],
    )


def test_read_only_exception_applies_by_position():
    assert classify_tool_name("get_payment_status") == "readonly"
    assert classify_tool_name("pay_invoice") == "money"


# --- UKA-02 ------------------------------------------------------------------------


def test_uka02_fails_without_decision_log():
    a = _with_tool(_money_tool(action_class="payment", requires_approval=True))
    del a["logging"]
    m = _manifest(a)
    row = to_row(_uka(m, 2))
    assert row.status is GapStatus.MISSING
    assert row.fail_codes == ["no_decision_log"]


def test_uka02_passes_with_resolvable_log(tmp_path):
    log = _write_log(tmp_path / "agent-log.jsonl", [{"approval_ref": "A-1"}])
    agent = _with_tool(
        _money_tool(action_class="payment", requires_approval=True),
        logging={"decision_log_ref": "agent-log.jsonl", "captures_intent": True},
    )
    m = _manifest(agent)
    res = _uka(
        m, 2, repo_root=tmp_path, agent_log=load_agent_log(log, m.agent_inventory)
    )
    assert to_row(res).status is GapStatus.PARTIAL
    assert not to_row(res).warning_codes


# --- UKA-03 ------------------------------------------------------------------------


def test_uka03_expired_mandate_fails_and_expiring_warns():
    a = _agent()
    a["mandate"]["expires_at"] = "2026-11-26"
    assert to_row(_uka(_manifest(a), 3)).fail_codes == ["mandate_expired"]
    b = _agent()
    b["mandate"]["expires_at"] = "2026-12-27"
    assert "mandate_expiring" in to_row(_uka(_manifest(b), 3)).warning_codes
    c = _agent()
    c["mandate"]["expires_at"] = "2026-12-28"
    assert "mandate_expiring" not in to_row(_uka(_manifest(c), 3)).warning_codes


def test_uka03_scan_not_run_warns():
    res = _uka(_manifest(_agent()), 3)
    assert to_row(res).warning_codes == ["scan_not_run"]
    assert uk_display_status(to_row(res)) == "WARN"


def test_codes_not_emitted_in_0_17():
    a = _with_tool(_money_tool(action_class="payment", requires_approval=True))
    del a["mandate"]["granted_by"]
    del a["autonomy"]
    a["models"] = [
        {
            "provider": "openai",
            "model": "a",
            "fallback": {"provider": "openai", "model": "b"},
        }
    ]
    codes = set()
    for res in _results(_manifest(a)).values():
        for ag in res.agents:
            codes |= set(ag.warning_codes)
        codes |= set(res.row_warnings)
    assert not codes & {"no_granted_by", "autonomy_unset", "fallback_same_provider",
                        "declared_not_detected", "no_models"}  # fmt: skip


def _framework_report(*locations: str):
    from types import SimpleNamespace

    from opencomplai_core.models import (
        CorroborationReport,
        EvidenceScope,
        SignalCategory,
    )

    finding = SimpleNamespace(
        scope=EvidenceScope.PROD,
        signal_category=SignalCategory.AGENT_FRAMEWORK,
        locations=list(locations),
        evidence_ids=[],
    )
    return CorroborationReport.model_construct(evidence=[], findings=[finding])


@pytest.mark.parametrize(
    ("locations", "expect"),
    [
        (["examples/bot/agent.py:1"], "warn"),  # T23b-nx
        (["examples/bot/agent.py:1", "src/agent.py:3"], "fail"),  # T23b-ny
        (["src/agent.py:3"], "fail"),  # T18
        (["tests/test_agent.py:1"], "na"),  # tests/ excluded silently
        # R-03 (adopt the engine): the other six of the eight folder names.
        (["example/bot/agent.py:1"], "warn"),
        (["samples/bot/agent.py:1"], "warn"),
        (["sample/bot/agent.py:1"], "warn"),
        (["demo/bot/agent.py:1"], "warn"),
        (["demos/bot/agent.py:1"], "warn"),
        (["test/test_agent.py:1"], "na"),
    ],
)
def test_uka03_undeclared_in_sample_path(locations, expect):
    m = _manifest()  # no inventory
    res = evaluate(m, _framework_report(*locations), today=TODAY)[ROW_IDS[2]]
    if expect == "na":
        assert res.not_applicable is not None
        return
    row = to_row(res)
    if expect == "warn":
        assert row.status is GapStatus.PARTIAL
        assert row.warning_codes == ["undeclared_in_sample_path"]
    else:
        assert row.status is GapStatus.MISSING
        assert row.fail_codes == ["undeclared_framework"]


# --- UKA-04 ------------------------------------------------------------------------


def test_uka04_missing_stop_control_fails():
    a = _with_tool(_money_tool(action_class="payment", requires_approval=True))
    del a["stop_control"]
    row = to_row(_uka(_manifest(a), 4))
    assert row.status is GapStatus.MISSING
    assert row.fail_codes == ["no_stop_control"]


def test_uka04_sdk_pause_fails_and_mechanism_normalised():
    a = _with_tool(_money_tool(action_class="payment", requires_approval=True))
    a["stop_control"]["mechanism"] = "SDK-Pause"
    assert "mechanism_not_allowed" in to_row(_uka(_manifest(a), 4)).fail_codes
    assert normalise_mechanism(" Halt State ") == "halt_state"


def test_uka04_untested_after_90_days_warns():
    a = _with_tool(_money_tool(action_class="payment", requires_approval=True))
    a["stop_control"]["last_tested"] = "2026-08-28"  # 91 days before TODAY
    assert "stop_control_untested" in to_row(_uka(_manifest(a), 4)).warning_codes
    a["stop_control"]["last_tested"] = "2026-08-29"  # 90 days
    assert "stop_control_untested" not in to_row(_uka(_manifest(a), 4)).warning_codes


# --- UKA-05 ------------------------------------------------------------------------


def test_uka05_consumer_facing_without_disclosures_fails():
    a = _agent(consumer_facing=True)
    row = to_row(_uka(_manifest(a), 5))
    assert row.status is GapStatus.MISSING
    assert "no_disclosures" in row.fail_codes


def test_uka05_not_applicable_when_not_consumer_facing():
    assert _uka(_manifest(_agent()), 5).not_applicable is not None


def _disclosing_agent() -> dict:
    return _agent(
        consumer_facing=True,
        disclosures={
            "ai_interaction": True,
            "limits_of_advice": True,
            "human_route": True,
        },
    )


@pytest.mark.parametrize(
    ("name", "body", "passes"),
    [
        ("ai-disclosure-TODO.md", "", False),  # T32b: empty TODO file
        ("ai-disclosure-TODO.md", "  \n\t\n", False),  # T32b whitespace variant
        ("ai-disclosure-TODO.md", "We use AI.", False),  # name contains todo
        ("ai-disclosure.md", "", False),  # zero bytes
        ("ai-disclosure.md", "  \n\t\n", False),  # whitespace only
        ("ai-disclosure.md", "You are talking to an AI assistant.", True),  # T31
    ],
)
def test_uka05_art50_fallback_needs_a_non_empty_non_todo_file(
    tmp_path, name, body, passes
):
    """F4 (spec v0.2, QA P05 / T32b): with no evidence_ref, the Art. 50 probe
    satisfies UKA-05 only through a non-empty file whose name has no `todo`."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / name).write_text(body, encoding="utf-8")
    row = to_row(_uka(_manifest(_disclosing_agent()), 5, repo_root=tmp_path))
    if passes:
        assert not row.fail_codes
        assert row.status is GapStatus.PARTIAL
    else:
        assert row.status is GapStatus.MISSING
        assert row.fail_codes == ["disclosure_evidence_missing"]


# --- UKA-06..08 warn-only (PE-26) -----------------------------------------------------


def test_uka06_missing_owner_warns_and_vendor_deployer_role():
    a = _agent(accountability={"deployer_accountable_role": "COO"})
    row = to_row(_uka(_manifest(a), 6), fail_capable=False)
    assert row.status is GapStatus.PARTIAL
    assert {"business_owner_missing", "technical_owner_missing"} <= set(
        row.warning_codes
    )


def test_uka07_single_provider_without_fallback_warns():
    a = _with_tool(
        _money_tool(action_class="payment", requires_approval=True),
        models=[{"provider": "openai", "model": "gpt-4.1"}],
    )
    row = to_row(_uka(_manifest(a), 7), fail_capable=False)
    assert row.status is GapStatus.PARTIAL
    assert "no_fallback" in row.warning_codes


_WS_BODIES = {
    "zero": "",
    "ws": " \n\n  \t\n",
    "unicode-ws": "\ufeff\u00a0\u3000\n",
    "utf16-ws": " \n".encode("utf-16"),
}


def _write(path: Path, body: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(body, bytes):
        path.write_bytes(body)
    else:
        path.write_text(body, encoding="utf-8")


def _side_effect(**over):
    return _with_tool(
        _money_tool(action_class="payment", requires_approval=True), **over
    )


@pytest.mark.parametrize("kind", sorted(_WS_BODIES))
def test_t17d_ws_uka02_blank_log_evidence_warns_evidence_empty(tmp_path, kind):
    """T17d / T17d-ws (CE-10): an empty or whitespace-only logging evidence file
    is present, so WARN evidence_empty, never FAIL."""
    _write(tmp_path / "docs/decision-log-schema.json", _WS_BODIES[kind])
    a = _side_effect(
        logging={
            "decision_log_ref": "docs/decision-log-schema.json",
            "captures_intent": True,
        }
    )
    row = to_row(_uka(_manifest(a), 2, repo_root=tmp_path))
    assert not row.fail_codes
    assert row.warning_codes == ["evidence_empty"]


@pytest.mark.parametrize("kind", sorted(_WS_BODIES))
def test_t28e_ws_uka04_blank_runbook_warns_evidence_empty(tmp_path, kind):
    _write(tmp_path / "docs/runbooks/halt.md", _WS_BODIES[kind])
    a = _side_effect(
        stop_control={
            "mechanism": "halt_state",
            "evidence_ref": "docs/runbooks/halt.md",
            "last_tested": "2026-11-20",
        }
    )
    row = to_row(_uka(_manifest(a), 4, repo_root=tmp_path))
    assert not row.fail_codes
    assert row.warning_codes == ["evidence_empty"]


@pytest.mark.parametrize("kind", sorted(_WS_BODIES))
def test_t32c_ws_uka05_blank_notice_warns_evidence_empty(tmp_path, kind):
    _write(tmp_path / "docs/ai-notice.md", _WS_BODIES[kind])
    a = _disclosing_agent()
    a["disclosures"]["evidence_ref"] = "docs/ai-notice.md"
    row = to_row(_uka(_manifest(a), 5, repo_root=tmp_path))
    assert not row.fail_codes
    assert row.warning_codes == ["evidence_empty"]


@pytest.mark.parametrize(
    "body",
    ["x", "  real content after spaces", "\ufeffnotice", "notice".encode("utf-16")],
)
def test_evidence_with_content_is_not_empty(tmp_path, body):
    _write(tmp_path / "docs/runbooks/halt.md", body)
    a = _side_effect(
        stop_control={
            "mechanism": "halt_state",
            "evidence_ref": "docs/runbooks/halt.md",
            "last_tested": "2026-11-20",
        }
    )
    row = to_row(_uka(_manifest(a), 4, repo_root=tmp_path))
    assert "evidence_empty" not in (row.warning_codes or [])


def test_evidence_content_read_is_bounded(tmp_path, monkeypatch):
    """Whitespace beyond the 1 MiB scan limit is not read: the file counts as
    having content (it is not empty in any useful sense)."""
    import opencomplai_core.uk_agentic as uk

    monkeypatch.setattr(uk, "_CONTENT_SCAN_LIMIT", 128)
    monkeypatch.setattr(uk, "_CONTENT_CHUNK", 64)
    big = tmp_path / "big.md"
    big.write_text(" " * 10_000, encoding="utf-8")
    assert uk._file_has_content(big) is True
    small = tmp_path / "small.md"
    small.write_text(" " * 100, encoding="utf-8")
    assert uk._file_has_content(small) is False


def _vendor_manifest_with_role(role="Head of Customer Operations", **roles):
    a = _agent(
        accountability={
            "business_owner_role": "Head of Payments",
            "technical_owner_role": "Platform lead",
            "deployer_accountable_role": role,
        }
    )
    return _manifest(a, **(roles or {"operator_roles": ["provider"]}))


def test_uka06_vendor_set_deployer_role_is_never_presented_as_recorded():
    """Compliance (UKA-06 W5): the code stays deployer_role_vendor_set, the role
    value appears in no row, finding, message, local report, dossier or docs
    payload, and the warning copy is shown instead."""
    import json

    from opencomplai_cli.agent_inventory_payload import agent_inventory_payload
    from opencomplai_core.uk_agentic import (
        DEPLOYER_ROLE_VENDOR_SET_COPY,
        shareable_inventory,
        uk_local_report,
    )

    role = "Head of Customer Operations"
    m = _vendor_manifest_with_role(role)
    res = _uka(m, 6)
    row = to_row(res, fail_capable=False)
    assert "deployer_role_vendor_set" in row.warning_codes
    assert "deployer_role_unset" not in row.warning_codes
    assert any(DEPLOYER_ROLE_VENDOR_SET_COPY in msg for msg in res.messages)
    assert role not in json.dumps(row.model_dump(mode="json"))
    assert role not in " ".join(res.messages)
    assert role not in json.dumps(uk_local_report(m, today=TODAY), default=str)
    # Outbound inventory (dossier and /v1/docs/generate payloads): role dropped,
    # every other declared field kept.
    out = shareable_inventory(m)
    acc = out.agents[0].accountability
    assert acc.deployer_accountable_role is None
    assert acc.business_owner_role == "Head of Payments"
    payload = json.dumps(agent_inventory_payload(m))
    assert role not in payload
    assert "Head of Payments" in payload
    # The manifest the user loaded is not mutated.
    assert m.agent_inventory.agents[0].accountability.deployer_accountable_role == role


def test_uka06_deployer_manifest_keeps_its_recorded_role():
    role = "Chief Operating Officer"
    m = _vendor_manifest_with_role(role, operator_roles=["provider", "deployer"])
    row = to_row(_uka(m, 6), fail_capable=False)
    assert "deployer_role_vendor_set" not in (row.warning_codes or [])
    from opencomplai_core.uk_agentic import shareable_inventory

    assert shareable_inventory(m) is m.agent_inventory


def _fallback_row(primary, fallback):
    a = _with_tool(
        _money_tool(action_class="payment", requires_approval=True),
        models=[{**primary, "fallback": fallback}],
    )
    return to_row(_uka(_manifest(a), 7), fail_capable=False)


@pytest.mark.parametrize(
    ("primary", "fallback", "single"),
    [
        # T37b: anthropic primary, Claude on AWS Bedrock fallback = same vendor.
        (
            {"provider": "anthropic", "model": "claude-sonnet-4"},
            {"provider": "aws-bedrock", "model": "anthropic.claude-sonnet-4-v1:0"},
            True,
        ),
        (
            {"provider": "anthropic", "model": "claude-sonnet-4"},
            {"provider": "bedrock", "model": "claude-3-5-haiku"},
            True,
        ),
        (
            {"provider": "anthropic", "model": "claude-sonnet-4"},
            {"provider": "vertex", "model": "claude-sonnet-4@20250514"},
            True,
        ),
        (
            {"provider": "openai", "model": "gpt-4.1"},
            {"provider": "azure-openai", "model": "gpt-4.1"},
            True,
        ),
        (
            {"provider": "openai", "model": "gpt-4.1"},
            {"provider": "azure_openai", "model": "gpt-4.1"},
            True,
        ),
        (
            {"provider": "google", "model": "gemini-2.5-pro"},
            {"provider": "vertex", "model": "gemini-2.5-flash"},
            True,
        ),
        # Different vendors stay different, also behind a host.
        (
            {"provider": "anthropic", "model": "claude-sonnet-4"},
            {"provider": "openai", "model": "gpt-4.1"},
            False,
        ),
        (
            {"provider": "openai", "model": "gpt-4.1"},
            {"provider": "aws-bedrock", "model": "anthropic.claude-sonnet-4-v1:0"},
            False,
        ),
        (
            {"provider": "anthropic", "model": "claude-sonnet-4"},
            {"provider": "aws-bedrock", "model": "amazon.nova-pro-v1:0"},
            False,
        ),
    ],
)
def test_uka07_provider_alias_map(primary, fallback, single):
    """Spec UKA-07 v0.2 FP note (QA T37b): host aliases fold into the model vendor."""
    row = _fallback_row(primary, fallback)
    codes = row.warning_codes or []
    assert ("single_provider" in codes) is single
    assert "no_fallback" not in codes


def _gated_manifest():
    return _manifest(
        _with_tool(
            _money_tool(action_class="payment", requires_approval=True),
            logging={"decision_log_ref": "agent-log.jsonl", "captures_intent": True},
        )
    )


def test_uka08_no_agents_is_not_in_scope():
    m = _manifest()
    assert isinstance(
        uk_row_status(ROW_IDS[7], m, today=TODAY, fail_capable=False), NotApplicable
    )


def test_uka08_no_gated_tool_is_not_in_scope():
    m = _manifest(_agent())
    assert isinstance(
        uk_row_status(ROW_IDS[7], m, today=TODAY, fail_capable=False), NotApplicable
    )


def test_uka08_without_oversight_evidence_is_not_evaluated():
    m = _gated_manifest()
    out = uk_row_status(ROW_IDS[7], m, today=TODAY, fail_capable=False)
    assert isinstance(out, NotEvaluated)


def test_uka08_no_logged_gated_run_is_not_evaluated(tmp_path):
    log = _write_log(tmp_path / "agent-log.jsonl", [{"tool": "lookup_order"}])
    m = _gated_manifest()
    out = uk_row_status(
        ROW_IDS[7],
        m,
        today=TODAY,
        agent_log=load_agent_log(log, m.agent_inventory),
        fail_capable=False,
    )
    assert isinstance(out, NotEvaluated)


def test_uka08_approval_ref_recorded_passes_and_missing_ref_warns(tmp_path):
    m = _gated_manifest()
    ok = _write_log(tmp_path / "ok.jsonl", [{"approval_ref": "APPROVAL-1042"}])
    row = uk_row_status(
        ROW_IDS[7], m, today=TODAY,
        agent_log=load_agent_log(ok, m.agent_inventory), fail_capable=False,
    )  # fmt: skip
    assert row.status is GapStatus.PARTIAL
    assert not row.warning_codes
    assert "approval reference recorded" in row.rationale
    bad = _write_log(tmp_path / "bad.jsonl", [{}])
    row = uk_row_status(
        ROW_IDS[7], m, today=TODAY,
        agent_log=load_agent_log(bad, m.agent_inventory), fail_capable=False,
    )  # fmt: skip
    assert row.status is GapStatus.PARTIAL
    assert row.warning_codes == ["approval_not_evidenced"]


def _break_chain(path: Path) -> Path:
    lines = path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["payload"]["intent"] = "edited after signing"
    lines[0] = json.dumps(first)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_uka08_broken_chain_is_not_evaluated_not_error(tmp_path):
    """Compliance ruling: a broken decision-log chain is Not evaluated with a
    fixed reason (UKA-02 reports the chain); never ERROR, never a row, never in
    failed_controls."""
    from opencomplai_core.frameworks import evaluate_targets, gate_failures

    m = _gated_manifest()
    log_path = _break_chain(
        _write_log(tmp_path / "log.jsonl", [{"approval_ref": "APPROVAL-1"}] * 2)
    )
    log = load_agent_log(log_path, m.agent_inventory)
    assert not log.report.chain.ok
    res = uk_row_status(ROW_IDS[7], m, today=TODAY, agent_log=log, fail_capable=False)
    assert isinstance(res, NotEvaluated)
    assert res.reason == "decision log chain broken; see UKA-02"
    from opencomplai_core.uk_agentic import evaluate

    r = evaluate(m, today=TODAY, agent_log=log)[ROW_IDS[7]]
    assert r.not_evaluated == "decision log chain broken; see UKA-02"
    assert r.run_state is None
    reports = evaluate_targets(
        m, ["UK_AGENTIC"], commit_ref="x", today=TODAY, agent_log=log
    )
    report = reports["UK_AGENTIC"].report
    assert ROW_IDS[7] not in {a.article for a in report.articles}
    assert ROW_IDS[7] not in report.not_applicable
    for fail_on in ("missing", "partial", "unverified"):
        assert ROW_IDS[7] not in gate_failures(reports, ["UK_AGENTIC"], fail_on)


def test_uka08_mandate_ref_is_not_an_approval(tmp_path):
    m = _gated_manifest()
    log = _write_log(tmp_path / "l.jsonl", [{"mandate_ref": "MANDATE-7"}])
    row = uk_row_status(
        ROW_IDS[7], m, today=TODAY,
        agent_log=load_agent_log(log, m.agent_inventory), fail_capable=False,
    )  # fmt: skip
    assert row.warning_codes == ["approval_not_evidenced"]


def test_uka08_omitted_row_in_gap_report_and_never_failing():
    from opencomplai_core.frameworks import evaluate_targets, gate_failures

    m = _gated_manifest()

    reports = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    uk = reports["UK_AGENTIC"].report
    ids = {r.article for r in uk.articles}
    assert ROW_IDS[7] not in ids
    assert ROW_IDS[7] not in (uk.not_applicable or {})
    assert ROW_IDS[7] not in gate_failures(reports, ["UK_AGENTIC"], "missing")
    counts = uk_agent_counts(m, list(uk.articles))
    assert counts["approvals_missing"] == 0


# --- PE-26: warn-only rows ---------------------------------------------------------


def _warn_only_missing_manifest():
    # UKA-01 raw Missing (no gate/limit on a payment tool); everything else fine.
    return _manifest(_with_tool(_money_tool(action_class="payment")))


def test_warn_only_row_never_missing_or_failing():
    from opencomplai_core.frameworks import (
        evaluate_targets,
        fail_capable,
        gate_failures,
    )

    assert fail_capable(ROW_IDS[0]) is False
    assert [fail_capable(r) for r in ROW_IDS] == [
        False, True, True, True, True, False, False, False,
    ]  # fmt: skip
    m = _warn_only_missing_manifest()
    reports = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    rows = {r.article: r for r in reports["UK_AGENTIC"].report.articles}
    uka01 = rows[ROW_IDS[0]]
    assert uka01.status is GapStatus.PARTIAL
    assert uka01.fail_codes is None
    assert uk_display_status(uka01) == "WARN"
    assert all(f.status is not GapStatus.MISSING for f in uka01.agent_findings)
    for fail_on in ("missing", "partial", "unverified"):
        failed = gate_failures(reports, ["UK_AGENTIC"], fail_on)
        assert ROW_IDS[0] not in failed
    counts = uk_agent_counts(m, list(rows.values()))
    assert counts["uka_failing_agents"] == 0
    assert counts["money_tools"] == 1


def test_fail_capable_missing_counts_as_failing():
    from opencomplai_core.frameworks import evaluate_targets, gate_failures

    a = _with_tool(_money_tool(action_class="payment", requires_approval=True))
    del a["stop_control"]
    m = _manifest(a)
    reports = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    rows = list(reports["UK_AGENTIC"].report.articles)
    assert gate_failures(reports, ["UK_AGENTIC"], "missing") == [ROW_IDS[3]]
    assert uk_agent_counts(m, rows)["uka_failing_agents"] == 1


def test_nothing_in_scope_all_rows_not_applicable():
    from opencomplai_core.frameworks import evaluate_targets, gate_failures

    m = _manifest()
    reports = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    uk = reports["UK_AGENTIC"].report
    assert not [r for r in uk.articles if r.status is GapStatus.MISSING]
    assert gate_failures(reports, ["UK_AGENTIC"], "missing") == []


# --- D-36 ingest hygiene -----------------------------------------------------------


def test_pushed_rows_carry_no_tool_model_or_role_names(tmp_path):
    m = _manifest(_with_tool(_money_tool(name="refund_customer")))
    for res in _results(m).values():
        if res.not_applicable or res.not_evaluated:
            continue
        dumped = to_row(res, fail_capable=False).model_dump_json()
        for secret in ("refund_customer", "lookup_order", "gpt-4.1", "openai",
                       "anthropic", "Head of Customer Operations", "example.test"):  # fmt: skip
            assert secret not in dumped, (res.row_id, secret)


def test_non_slug_agent_id_is_not_pushed():
    a = _with_tool(_money_tool(action_class="payment"), id="Jane Doe's agent")
    row = to_row(_uka(_manifest(a), 1), fail_capable=False)
    assert row.agent_findings is None


def test_never_met():
    m = _manifest(
        _with_tool(_money_tool(action_class="payment", requires_approval=True))
    )
    for res in _results(m).values():
        if res.not_applicable or res.not_evaluated:
            continue
        assert to_row(res).status is not GapStatus.MET


@pytest.mark.parametrize(
    ("loc", "ships"),
    [
        ("src/agent.py:3", True),
        ("examples/demo_agent.py:1", False),
        ("tests/test_agent.py:1", False),
        ("packages/x/tests/conftest.py:2", False),
        ("samples/a/b.py", False),
        ("demo/run.py", False),
        ("src/demo_utils.py", True),
    ],
)
def test_uka03_scan_exclusions_any_depth(loc, ships):
    """QA R1: test and sample folders say nothing about the shipped system."""
    from opencomplai_core.models import CorroborationReport
    from opencomplai_core.uk_agentic import _shipping_only

    report = CorroborationReport.model_construct(
        findings=[type("F", (), {"locations": [loc]})()]
    )
    kept = _shipping_only(report).findings
    assert bool(kept) is ships


def test_limit_zero_counts_as_a_limit_with_a_warning():
    """QA R3: 0 is a limit, with limit_zero."""
    t = _money_tool(action_class="payment")
    res = _uka(_manifest(_with_tool(t, {"max_value_per_action": 0})), 1)
    assert to_row(res, fail_capable=False).warning_codes == ["limit_zero"]


def test_unresolved_limit_is_not_a_limit():
    t = _money_tool(action_class="payment")
    res = _uka(_manifest(_with_tool(t, {"max_value_per_action": "${CAP}"})), 1)
    codes = to_row(res, fail_capable=False).warning_codes
    assert "limit_unresolved" in codes
    assert "no_gate_no_limit" in codes


@pytest.mark.parametrize("key", ["currency", "Currency", "CURRENCY", " currency "])
def test_currency_key_is_metadata_not_a_limit(key):
    """Compliance ruling: a `currency` limits key in any case is neither a limit
    nor a warning, alone or next to a real limit; amount parsing is unchanged."""
    from opencomplai_core.agent_inventory import AgentTool

    tool = AgentTool(name="refund_customer", kind="function")
    alone = applicable_limit(tool, {key: "GBP"})
    assert alone.satisfied is False
    assert alone.warnings == ()
    both = applicable_limit(tool, {key: "GBP", "max_value_per_action": "GBP 100"})
    assert both.satisfied is True
    assert both.warnings == ()
    assert (
        applicable_limit(tool, {key: "GBP", "max_value_per_action": "1e3"}).warnings
        == ()
    )
    assert applicable_limit(
        tool, {key: "GBP", "max_value_per_action": "1e9"}
    ).warnings == ("limit_implausible",)


@pytest.mark.parametrize(
    ("value", "verdict"),
    [
        ("GBP £100", "invalid"),  # T54d: two currency markers
        ("£100 GBP", "invalid"),  # T54e (Compliance R-02): prefix symbol + suffix code
        ("GBP 100 GBP", "invalid"),
        ("£250", "ok"),
        ("100 GBP", "ok"),
        ("GBP 100", "ok"),
        ("GBP 1,000.50", "ok"),
        ("1e3", "ok"),
    ],
)
def test_t54d_one_currency_marker_at_most(value, verdict):
    assert limit_verdict(value) == verdict


def test_t54d_two_markers_is_no_limit_so_no_gate_no_limit():
    a = _with_tool(
        _money_tool(action_class="payment"),
        limits={"max_value_per_action": "GBP £100"},
    )
    row = to_row(_uka(_manifest(a), 1), fail_capable=False)
    assert row.warning_codes == ["no_gate_no_limit"]


# --- no waivers in the beta ---------------------------------------------------------


def test_uk_agentic_excluded_is_rejected_at_load():
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match=re.escape(UK_AGENTIC_WAIVER_ERROR)):
        _manifest(
            _agent(),
            framework_inputs={"UK_AGENTIC": {"excluded": {ROW_IDS[0]: "not used"}}},
        )


def test_other_framework_excluded_is_unchanged():
    doc = {
        "system_id": "uk-test",
        "intended_purpose": "customer support assistant",
        "compliance_target": "EU_AI_ACT",
        "framework_inputs": {"SOC_2": {"excluded": {"SOC_2:CC1.1": "out of scope"}}},
    }
    m = SystemManifest.model_validate(doc)
    assert m.framework_inputs["SOC_2"].excluded == {"SOC_2:CC1.1": "out of scope"}
    assert m.model_dump(mode="json")["framework_inputs"] == doc["framework_inputs"] | {
        "SOC_2": m.framework_inputs["SOC_2"].model_dump(mode="json")
    }
    # An empty UK_AGENTIC entry (attestations only) still loads.
    SystemManifest.model_validate(doc | {"framework_inputs": {"UK_AGENTIC": {}}})


def test_ga_only_codes_are_never_emitted_by_the_engine_source():
    """R-32: the GA-only codes appear nowhere in the engine as emitted strings."""
    import opencomplai_core.uk_agentic as mod

    src = Path(mod.__file__).read_text(encoding="utf-8")
    for code in ("declared_not_detected", "fallback_same_provider", "no_granted_by",
                 "autonomy_unset", "no_models"):  # fmt: skip
        assert f'"{code}"' not in src, code


# --- errored checks (QA handoff item 3) ---------------------------------------------


def _boom(*_a, **_k):
    raise RuntimeError("synthetic check crash")


@pytest.mark.parametrize("fail_on", ["missing", "partial", "unverified"])
@pytest.mark.parametrize("row", [1, 2, 3, 4])  # UKA-02..05, fail-capable
def test_errored_fail_capable_row_fails_the_gate(monkeypatch, row, fail_on):
    import opencomplai_core.uk_agentic as uk
    from opencomplai_core.frameworks import (
        evaluate_targets,
        gate_failures,
        gate_results,
    )

    monkeypatch.setattr(uk, f"_uka0{row + 1}", _boom)
    m = _manifest(
        _with_tool(_money_tool(action_class="payment", requires_approval=True))
    )
    reports = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    rows = {r.article: r for r in reports["UK_AGENTIC"].report.articles}
    errored = rows[ROW_IDS[row]]
    assert errored.run_state == "error"
    assert errored.status is GapStatus.UNVERIFIED
    assert uk.uk_display_status(errored) == "ERROR"
    assert "synthetic" not in errored.rationale  # exception text stays local
    assert " The check hit an error; a gated row fails the gate." in errored.rationale
    assert "Not run" not in errored.rationale
    assert ROW_IDS[row] in gate_failures(reports, ["UK_AGENTIC"], fail_on)
    (gate,) = gate_results(reports, ["UK_AGENTIC"], fail_on)
    assert gate.passed is False
    assert ROW_IDS[row] in gate.failed_controls


@pytest.mark.parametrize("row", [0, 5, 6, 7])  # UKA-01, 06, 07, 08: warn-only
@pytest.mark.parametrize("fail_on", ["missing", "partial", "unverified"])
def test_errored_warn_only_row_is_error_and_outside_the_gate(monkeypatch, row, fail_on):
    """QA T42x-w (Compliance): an errored warn-only row stays in the report as
    ERROR (run_state error, error rationale), never in failed_controls."""
    import opencomplai_core.uk_agentic as uk
    from opencomplai_core.frameworks import (
        evaluate_targets,
        gate_failures,
        gate_results,
    )

    monkeypatch.setattr(uk, f"_uka0{row + 1}", _boom)
    m = _manifest(
        _with_tool(_money_tool(action_class="payment", requires_approval=True))
    )
    reports = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)
    report = reports["UK_AGENTIC"].report
    rows = {r.article: r for r in report.articles}
    errored = rows[ROW_IDS[row]]
    assert errored.run_state == "error"
    assert errored.status is GapStatus.UNVERIFIED
    assert uk.uk_display_status(errored) == "ERROR"
    assert (
        " The check hit an error. Warn-only row: it does not change the gate result."
        in errored.rationale
    )
    assert "Not run" not in errored.rationale
    assert "synthetic" not in errored.rationale  # exception text stays local
    assert ROW_IDS[row] not in report.not_applicable
    assert ROW_IDS[row] not in gate_failures(reports, ["UK_AGENTIC"], fail_on)
    (gate,) = gate_results(reports, ["UK_AGENTIC"], fail_on)
    assert ROW_IDS[row] not in gate.failed_controls


def test_uka08_without_a_log_is_still_not_evaluated_not_error():
    m = _gated_manifest()
    assert isinstance(
        uk_row_status(ROW_IDS[7], m, today=TODAY, fail_capable=False), NotEvaluated
    )


# --- T42p: --gate-fail-on partial only fails WARN rows ----------------------------


def _uk_report(rows):
    from opencomplai_core.models import FrameworkReport, GapReport

    return {
        "UK_AGENTIC": FrameworkReport(
            framework="UK_AGENTIC",
            label="UK agentic",
            data_version="x",
            derived_from="x",
            disclaimer_ref="DISCLAIMER_V2",
            report=GapReport(
                system_id="s",
                commit_ref="c",
                generated_at="2026-11-27T00:00:00Z",
                articles=rows,
            ),
        )
    }


def _row(rid, status, warnings=None):
    from opencomplai_core.models import ArticleGapSource, ArticleGapStatus

    return ArticleGapStatus(
        article=rid,
        status=status,
        source=ArticleGapSource.MANIFEST,
        evidence_ref="manifest:x",
        rationale="r",
        warning_codes=warnings,
    )


def test_t42p_partial_gate_fails_only_warn_rows():
    from opencomplai_core.frameworks import gate_failures

    rows = [
        _row(ROW_IDS[1], GapStatus.PARTIAL),
        _row(ROW_IDS[2], GapStatus.PARTIAL),
        _row(ROW_IDS[3], GapStatus.PARTIAL, ["untested_90d"]),
        _row(ROW_IDS[4], GapStatus.PARTIAL),
        _row(ROW_IDS[0], GapStatus.PARTIAL, ["no_gate_no_limit"]),  # warn-only
    ]
    assert gate_failures(_uk_report(rows), ["UK_AGENTIC"], "partial") == [ROW_IDS[3]]


def test_t42p_0_all_pass_rows_never_fail_a_partial_gate():
    from opencomplai_core.frameworks import gate_failures

    rows = [_row(r, GapStatus.PARTIAL) for r in ROW_IDS[1:5]]
    assert gate_failures(_uk_report(rows), ["UK_AGENTIC"], "partial") == []
    assert gate_failures(_uk_report(rows), ["UK_AGENTIC"], "unverified") == []


def test_t42p_missing_and_errored_rows_still_fail_a_partial_gate():
    from opencomplai_core.frameworks import gate_failures

    errored = _row(ROW_IDS[4], GapStatus.UNVERIFIED)
    errored.run_state = "error"
    rows = [
        _row(ROW_IDS[1], GapStatus.MISSING),
        errored,
        _row(ROW_IDS[2], GapStatus.PARTIAL),
    ]
    assert gate_failures(_uk_report(rows), ["UK_AGENTIC"], "partial") == [
        ROW_IDS[1],
        ROW_IDS[4],
    ]


def test_one_errored_check_does_not_sink_the_others(monkeypatch):
    import opencomplai_core.uk_agentic as uk

    monkeypatch.setattr(uk, "_uka04", _boom)
    m = _manifest(
        _with_tool(_money_tool(action_class="payment", requires_approval=True))
    )
    res = uk.evaluate(m, today=TODAY)
    assert res[ROW_IDS[3]].run_state == "error"
    assert "synthetic check crash" in res[ROW_IDS[3]].messages[0]
    assert all(res[r].run_state is None for r in ROW_IDS if r != ROW_IDS[3])


def test_possible_regulated_activity_message_says_the_checker_uk_questions_are_planned():
    """R-09 interim copy (open-questions.md, 3 Dec): the checker has no UK track yet, so the
    engine message must not send users to it."""
    agent = _with_tool(
        {
            "name": "suggest_product",
            "kind": "function",
            "side_effects": True,
            "action_class": "advice",
        }
    )
    res = _uka(_manifest(agent), 1)
    msgs = [m for m in res.messages if "regulated activity" in m]
    assert msgs, res.messages
    assert all("planned, not yet available" in m for m in msgs)
    assert not any("UK track" in m for m in msgs)


def test_uk_user_visible_copy_has_no_internal_section_refs():
    """R-10: internal spec refs (e.g. the drill-in banner section) stay in `notes`, never in a
    shipped `label` or `detail`."""
    root = Path(__file__).resolve().parents[3] / "tools" / "packs" / "uk_agentic"
    for name in ("warning-codes.json", "fail-codes.json"):
        doc = json.loads((root / name).read_text(encoding="utf-8"))
        for key, codes in doc.items():
            if key == "_meta":
                continue
            for c in codes:
                for field in ("label", "detail"):
                    assert "§" not in c.get(field, ""), (name, c["code"], field)
                    assert "SPEC" not in c.get(field, ""), (name, c["code"], field)
