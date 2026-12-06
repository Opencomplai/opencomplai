"""UK_AGENTIC spec fixtures (uka-check-specs.md section 3, QA FIXTURE-MATRIX.md).

Each test names the spec fixture id it covers (Compliance R-16 traceability), so
`rg -w T16b packages/` finds the shipped test. Dates are offsets from a fixed TODAY,
pinned at the boundary each fixture needs, so nothing goes stale with the calendar.
Engine-level only: no CLI, no network.
"""

# Test names keep the spec fixture id as written (T16b, not t16b) for R-16 grep.
# ruff: noqa: N802

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from opencomplai_core.models import GapStatus, SystemManifest
from opencomplai_core.signed_log import SignedLog
from opencomplai_core.signing import SigningDomain
from opencomplai_core.uk_agentic import (
    ROW_IDS,
    applicable_limit,
    classify_tool_name,
    evaluate,
    limit_verdict,
    load_agent_log,
    to_row,
)
from pydantic import ValidationError

TODAY = date(2026, 11, 27)


def _d(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


LOG_REF = "agent-log.jsonl"
RUNBOOK = "docs/runbooks/halt.md"
NOTICE = "docs/ai-notice.md"


def _agent(**over) -> dict:
    """A clean side-effect agent: every check reads PASS (no codes) with _repo()."""
    agent = {
        "id": "support-agent",
        "name": "Support agent",
        "tools": [
            {
                "name": "refund_customer",
                "kind": "function",
                "side_effects": True,
                "requires_approval": True,
                "action_class": "payment",
            }
        ],
        "models": [
            {
                "provider": "openai",
                "model": "gpt-4.1",
                "fallback": {"provider": "anthropic", "model": "claude-sonnet-4"},
            }
        ],
        "mandate": {
            "permitted_actions": ["tool:refund_customer"],
            "granted_by": "Head of Ops",
            "granted_at": _d(-30),
            "expires_at": _d(+200),
            "review_cadence": "quarterly",
        },
        "logging": {"decision_log_ref": LOG_REF, "captures_intent": True},
        "autonomy": "supervised",
        "consumer_facing": False,
        "stop_control": {
            "mechanism": "halt_state",
            "evidence_ref": RUNBOOK,
            "last_tested": _d(-7),
        },
        "accountability": {
            "business_owner_role": "Head of Customer Operations",
            "technical_owner_role": "Platform Engineering Lead",
        },
    }
    agent.update(over)
    return agent


def _manifest(*agents: dict) -> SystemManifest:
    doc = {
        "system_id": "uk-spec-fixture",
        "intended_purpose": "customer support assistant",
        "compliance_target": "EU_AI_ACT",
    }
    if agents:
        doc["agent_inventory"] = {"agents": list(agents)}
    return SystemManifest.model_validate(doc)


def _repo(tmp_path: Path, **files: str) -> Path:
    base = {
        LOG_REF: "",
        RUNBOOK: "# Halt runbook\nopencomplai halt\n",
        NOTICE: "# AI notice\nYou are talking to an AI assistant.\n",
    }
    base.update(files)
    for rel, text in base.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return tmp_path


def _entry(**over) -> dict:
    e = {
        "agent_id": "support-agent",
        "mandate_ref": None,
        "intent": "refund a duplicate charge",
        "tool": "refund_customer",
        "input_hash": "sha256:" + "0" * 64,
        "outcome": "success",
        "outside_mandate": False,
        "approval_ref": "APPROVAL-1",
    }
    e.update(over)
    return {k: v for k, v in e.items() if v is not _DROP}


_DROP = object()


def _log(path: Path, entries: list[dict]) -> Path:
    if path.exists():
        path.unlink()
    log = SignedLog(path, SigningDomain.AGENT_LOG)
    for i, e in enumerate(entries, 1):
        log.append(e, ts=f"{_d(-1)}T10:00:{i:02d}+00:00")
    return path


def _break(path: Path) -> Path:
    lines = path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["payload"]["intent"] = "edited after signing"
    lines[0] = json.dumps(first)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _run(m: SystemManifest, n: int, repo: Path | None = None, log: Path | None = None):
    agent_log = load_agent_log(log, m.agent_inventory) if log is not None else None
    return evaluate(m, today=TODAY, repo_root=repo, agent_log=agent_log)[ROW_IDS[n - 1]]


def _row(m, n, repo=None, log=None, fail_capable=True):
    return to_row(_run(m, n, repo, log), fail_capable=fail_capable)


def _with(path: list, value, agent: dict | None = None) -> dict:
    a = agent or _agent()
    node = a
    for k in path[:-1]:
        node = node[k]
    if value is _DROP:
        node.pop(path[-1], None)
    else:
        node[path[-1]] = value
    return a


def _w(row) -> list[str]:
    """Warning codes, without UKA-03's scan_not_run (these engine fixtures pass no scan)."""
    return [c for c in (row.warning_codes or []) if c != "scan_not_run"]


def _f(row) -> list[str]:
    return list(row.fail_codes or [])


# --- baseline ----------------------------------------------------------------------


def test_clean_template_reads_pass_on_every_row(tmp_path):
    """Guard for the fixtures below: the template has no codes on any row (T14, T26 base)."""
    repo = _repo(tmp_path)
    log = _log(tmp_path / LOG_REF, [_entry()])
    m = _manifest(_agent())
    for n in (1, 2, 3, 4, 7, 8):
        res = _run(m, n, repo, log)
        if res.not_applicable or res.not_evaluated:
            continue
        row = to_row(res)
        assert row.status is GapStatus.PARTIAL, (n, row)
        assert not _f(row), (n, row)
        assert not _w(row), (n, row)


# --- UKA-01 ------------------------------------------------------------------------


def _uka01(tool: dict, limits: dict | None = None):
    a = _agent()
    a["tools"].append(tool)
    a["mandate"]["permitted_actions"].append(f"tool:{tool['name']}")
    if limits is not None:
        a["mandate"]["limits"] = limits
    return to_row(_run(_manifest(a), 1), fail_capable=False)


def _money(**over) -> dict:
    t = {"name": "issue_credit", "kind": "function", "side_effects": True}
    t.update(over)
    return t


def test_T02_gated_classified_money_tool_passes():
    """T02: requires_approval + action_class payment -> PASS."""
    row = _uka01(_money(action_class="payment", requires_approval=True))
    assert not _w(row)
    assert not _f(row)


def test_T03_value_limit_with_class_passes():
    """T03: limits.max_value_per_action 250 + class -> PASS."""
    row = _uka01(_money(action_class="payment"), {"max_value_per_action": 250})
    assert not _w(row)
    assert not _f(row)


def test_T04_zero_limit_warns_limit_zero():
    """T04: limit 0 + class -> WARN(limit_zero)."""
    row = _uka01(_money(action_class="payment"), {"max_value_per_action": 0})
    assert "limit_zero" in _w(row)


def test_T05_boolean_limit_is_no_limit():
    """T05: limit `true` + class -> WARN(no_gate_no_limit)."""
    row = _uka01(_money(action_class="payment"), {"max_value_per_action": True})
    assert "no_gate_no_limit" in _w(row)


def test_T07_side_effect_free_money_name_is_not_in_scope():
    """T07: side_effects false `pay_invoice` -> N/A (base tool is gated, so no codes)."""
    row = _uka01({"name": "pay_invoice", "kind": "function", "side_effects": False})
    assert not _w(row)


@pytest.mark.parametrize(
    ("fixture", "name", "expected"),
    [
        ("T08", "payroll_report", "readonly"),
        ("T44", "transfer_to_billing", "none"),
        ("T45", "transferToSupportAgent", "none"),
        ("T46", "transfer_funds", "money"),
        ("T49", "pay_balance", "money"),
        ("T50", "initiateACHTransfer", "money"),
        ("T50", "process_refunds", "money"),
    ],
)
def test_T08_T44_T45_T46_T49_T50_tool_name_scope(fixture, name, expected):
    """T08/T44/T45 out of money scope; T46/T49/T50 in scope (Δ v0.2 tightened)."""
    got = classify_tool_name(name)
    if expected == "money":
        assert got == "money", (fixture, name, got)
    else:
        assert got != "money", (fixture, name, got)


def test_T09_advice_class_warns_possible_regulated_activity():
    """T09: action_class advice -> WARN(possible_regulated_activity)."""
    row = _uka01(_money(name="suggest_product", action_class="advice"))
    assert "possible_regulated_activity" in _w(row)


@pytest.mark.parametrize("value", ["100 GBP", "GBP 100", "£250", "1,000", "1e3"])
def test_T51_limit_strings_are_read_as_amounts(value):
    """T51: "100 GBP", "GBP 100", "£250", "1,000", "1e3" -> limit applies (currency ignored)."""
    assert limit_verdict(value) == "ok"
    row = _uka01(_money(action_class="payment"), {"max_value_per_action": value})
    assert "no_gate_no_limit" not in _w(row)


def test_T51_cur_currency_alone_is_not_a_limit():
    """T51-cur: limits {currency: GBP} alone + class -> not a limit (no_gate_no_limit)."""
    from opencomplai_core.agent_inventory import AgentTool

    tool = AgentTool.model_validate(_money(action_class="payment"))
    assert not applicable_limit(tool, {"currency": "GBP"}).satisfied
    row = _uka01(_money(action_class="payment"), {"currency": "GBP"})
    assert "no_gate_no_limit" in _w(row)


@pytest.mark.parametrize(
    ("fixture", "name", "tool_over", "codes"),
    [
        ("T06", "order_history", {"side_effects": None}, ["heuristic_match"]),
        ("T44", "transfer_to_billing", {}, []),
        ("T45", "transferToSupportAgent", {}, []),
        ("T46", "transfer_funds", {}, ["unclassified_money_tool"]),
        ("T47a", "order_summary", {}, ["heuristic_match"]),
        ("T47b", "refund_policy", {}, ["heuristic_match"]),
        ("T47c", "credit_score_report", {}, ["heuristic_match"]),
        (
            "T48",
            "issue_refund",
            {"scope": "after you check the order status"},
            ["unclassified_money_tool"],
        ),
        ("T49", "pay_balance", {}, ["unclassified_money_tool"]),
        ("T50a", "initiateACHTransfer", {}, ["unclassified_money_tool"]),
        ("T50b", "process_refunds", {}, ["unclassified_money_tool"]),
    ],
)
def test_T06_T44_T50b_unclassified_tool_rows(fixture, name, tool_over, codes):
    """UKA-01 row codes for an unclassified side-effect tool (exact codes; PE-29 cap).
    T48: free-text scope is ignored, the money name stays in scope."""
    tool = {"name": name, "kind": "function", "side_effects": True, **tool_over}
    row = _uka01(tool)
    assert _w(row) == codes, (fixture, row)


@pytest.mark.parametrize(
    ("fixture", "value"),
    [
        ("T51a", "100 GBP"),
        ("T51b", "£250"),
        ("T51c", "1,000"),
        ("T51d", "GBP 100"),
        ("T51e", "1e3"),
    ],
)
def test_T51a_T51e_ungated_limit_strings_pass(fixture, value):
    """T51a-e: an ungated payment tool with a string limit -> PASS (limit applies)."""
    row = _uka01(_money(action_class="payment"), {"max_value_per_action": value})
    assert not _w(row), fixture


def test_T10_tool_limit_key_is_casefolded():
    """T10: limit key `tool:Issue_Credit` (case differs) bounds the ungated payment tool -> PASS."""
    row = _uka01(_money(action_class="payment"), {"tool:Issue_Credit": 250})
    assert not _w(row)


# --- UKA-06 / UKA-07 ---------------------------------------------------------------


def test_T33_no_accountability_warns_never_missing():
    """T33: no accountability -> WARN(business_owner_missing, technical_owner_missing,
    deployer_role_unset); warn-only, never Missing."""
    row = _row(_manifest(_with(["accountability"], _DROP)), 6, fail_capable=False)
    for code in (
        "business_owner_missing",
        "technical_owner_missing",
        "deployer_role_unset",
    ):
        assert code in _w(row)
    assert row.status is not GapStatus.MISSING


def test_T35_single_model_no_fallback_warns():
    """T35: one model, no fallback -> WARN(no_fallback, single_provider)."""
    a = _agent(models=[{"provider": "openai", "model": "gpt-4.1"}])
    row = _row(_manifest(a), 7, fail_capable=False)
    assert "no_fallback" in _w(row)
    assert "single_provider" in _w(row)


def test_T36_same_provider_fallback_warns_single_provider():
    """T36: fallback from the same provider (case differs) -> WARN(single_provider)."""
    a = _agent(
        models=[
            {
                "provider": "openai",
                "model": "gpt-4.1",
                "fallback": {"provider": "OpenAI", "model": "gpt-4.1-mini"},
            }
        ]
    )
    row = _row(_manifest(a), 7, fail_capable=False)
    assert _w(row) == ["single_provider"]


def test_T37_cross_provider_fallback_passes():
    """T37: fallback from another provider -> PASS."""
    row = _row(_manifest(_agent()), 7, fail_capable=False)
    assert not _w(row)


# --- UKA-02 ------------------------------------------------------------------------


def test_T11_no_logging_fails_no_decision_log(tmp_path):
    """T11: no `logging` -> FAIL(no_decision_log) + WARN intent_not_captured."""
    row = _row(_manifest(_with(["logging"], _DROP)), 2, _repo(tmp_path))
    assert row.status is GapStatus.MISSING
    assert "no_decision_log" in _f(row)
    assert "intent_not_captured" in _w(row)


def test_T12_ref_outside_repo_fails_log_ref_missing(tmp_path):
    """T12: ref `../x` (exists outside the repo) -> FAIL(log_ref_missing)."""
    (tmp_path / "x").write_text("outside\n", encoding="utf-8")
    repo = _repo(tmp_path / "repo")
    row = _row(_manifest(_with(["logging", "decision_log_ref"], "../x")), 2, repo)
    assert _f(row) == ["log_ref_missing"]


def test_T13_absent_anchor_fails_log_anchor_missing(tmp_path):
    """T13: ref `file#anchor` whose anchor is absent -> FAIL(log_anchor_missing)."""
    repo = _repo(tmp_path, **{"docs/schema.md": "# Decision log\n## Fields\n"})
    ref = "docs/schema.md#retention-policy"
    row = _row(_manifest(_with(["logging", "decision_log_ref"], ref)), 2, repo)
    assert _f(row) == ["log_anchor_missing"]


def test_T14_good_ref_no_log_passes(tmp_path):
    """T14: resolvable ref, no --agent-log -> PASS."""
    repo = _repo(tmp_path, **{"agent-log.jsonl": "{}\n"})
    row = _row(_manifest(_agent()), 2, repo)
    assert not _f(row)
    assert not _w(row)


def test_T15_broken_chain_fails_log_chain_broken(tmp_path):
    """T15: log with a broken chain -> FAIL(log_chain_broken)."""
    repo = _repo(tmp_path)
    log = _break(_log(tmp_path / LOG_REF, [_entry(), _entry()]))
    row = _row(_manifest(_agent()), 2, repo, log)
    assert "log_chain_broken" in _f(row)


def test_T16_out_of_mandate_entry_fails(tmp_path):
    """T16: one out-of-mandate entry -> FAIL(out_of_mandate)."""
    repo = _repo(tmp_path)
    log = _log(tmp_path / LOG_REF, [_entry(), _entry(tool="delete_account")])
    row = _row(_manifest(_agent()), 2, repo, log)
    assert "out_of_mandate" in _f(row)


@pytest.mark.parametrize(
    ("fixture", "agent_id"),
    [("T16b", "ghost-agent"), ("T16c", _DROP), ("T16c-empty", "")],
)
def test_T16b_T16c_unknown_agent_in_log_fails_at_row_level(tmp_path, fixture, agent_id):
    """T16b: entry from undeclared `ghost-agent`; T16c: no agent_id; T16c-empty: "".
    -> FAIL(unknown_agent_in_log) on the ROW; no declared agent's finding carries it,
    and the gate fails (UKA-02 is fail-capable)."""
    from opencomplai_core.frameworks import evaluate_targets, gate_failures

    repo = _repo(tmp_path)
    log = _log(tmp_path / LOG_REF, [_entry(), _entry(agent_id=agent_id)])
    m = _manifest(_agent())
    res = _run(m, 2, repo, log)
    assert "unknown_agent_in_log" in res.row_fails, fixture
    row = to_row(res)
    assert row.status is GapStatus.MISSING, fixture
    assert "unknown_agent_in_log" in _f(row), fixture
    for finding in row.agent_findings or []:
        assert "unknown_agent_in_log" not in (finding.warning_codes or []), fixture
    agent_log = load_agent_log(log, m.agent_inventory)
    reports = evaluate_targets(
        m,
        ["UK_AGENTIC"],
        commit_ref="x",
        today=TODAY,
        repo_root=repo,
        agent_log=agent_log,
    )
    assert ROW_IDS[1] in gate_failures(reports, ["UK_AGENTIC"], "missing"), fixture


def test_T17_url_ref_warns_evidence_url_unchecked(tmp_path):
    """T17: URL ref -> WARN(evidence_url_unchecked), never PASS+WARN (A14)."""
    ref = "https://logs.example.com/agent"
    row = _row(
        _manifest(_with(["logging", "decision_log_ref"], ref)), 2, _repo(tmp_path)
    )
    assert _w(row) == ["evidence_url_unchecked"]
    assert not _f(row)


def test_T17b_empty_valid_log_warns_log_no_entries(tmp_path):
    """T17b: an empty, valid log -> WARN(log_no_entries)."""
    repo = _repo(tmp_path, **{"agent-log.jsonl": "{}\n"})
    empty = tmp_path / "empty-log.jsonl"
    empty.write_text("", encoding="utf-8")
    row = _row(_manifest(_agent()), 2, repo, empty)
    assert "log_no_entries" in _w(row)
    assert not _f(row)


def test_T17c_read_only_agent_side_effects_unset_is_in_scope(tmp_path):
    """T17c: read-only agent, side_effects unset, no logging -> FAIL(no_decision_log),
    and the message names `side_effects: false`."""
    a = _with(["logging"], _DROP)
    a["tools"] = [{"name": "get_account_summary", "kind": "function"}]
    a["mandate"]["permitted_actions"] = ["tool:get_account_summary"]
    res = _run(_manifest(a), 2, _repo(tmp_path))
    row = to_row(res)
    assert "no_decision_log" in _f(row)
    assert any("side_effects: false" in msg for msg in res.messages), res.messages


def test_T17c_message_does_not_offer_the_escape_when_side_effects_is_true(tmp_path):
    """T17c counterpart: every tool says side_effects: true -> the F1 message keeps the
    plain 0.18.0 text (the escape does not apply)."""
    a = _with(["logging"], _DROP)
    res = _run(_manifest(a), 2, _repo(tmp_path))
    assert "no_decision_log" in to_row(res).fail_codes
    assert "support-agent: no decision log reference declared." in res.messages
    assert not any("side_effects: false" in msg for msg in res.messages), res.messages


# --- UKA-03 ------------------------------------------------------------------------


def test_T19_expired_yesterday_fails_mandate_expired():
    """T19: expires_at = today-1 -> FAIL(mandate_expired)."""
    row = _row(_manifest(_with(["mandate", "expires_at"], _d(-1))), 3)
    assert "mandate_expired" in _f(row)


def test_T19b_non_iso_expiry_is_rejected_by_the_loader():
    """T19b: expires_at "soon" (not ISO 8601) -> the manifest does not load (CLI exit 2);
    no check runs."""
    with pytest.raises(ValidationError):
        _manifest(_with(["mandate", "expires_at"], "soon"))


def test_T19c_unconvertible_iso_expiry_fails_mandate_expired():
    """T19c: "0001-01-01T00:00:00+05:00" (valid ISO, underflows UTC) -> FAIL(mandate_expired),
    no OverflowError, no ERROR run_state."""
    res = _run(
        _manifest(_with(["mandate", "expires_at"], "0001-01-01T00:00:00+05:00")), 3
    )
    assert res.run_state is None, res.messages
    assert "mandate_expired" in to_row(res).fail_codes


def test_T20_expiry_at_window_edge_warns():
    """T20: expires_at = today+30 -> WARN(mandate_expiring) (30-day window, inclusive)."""
    row = _row(_manifest(_with(["mandate", "expires_at"], _d(+30))), 3)
    assert _w(row) == ["mandate_expiring"]
    assert not _f(row)


def test_T21_expiry_one_day_outside_window_passes():
    """T21: expires_at = today+31 -> PASS."""
    row = _row(_manifest(_with(["mandate", "expires_at"], _d(+31))), 3)
    assert "mandate_expiring" not in _w(row)
    assert not _f(row)


def test_T22_missing_review_cadence_warns():
    """T22: no review_cadence -> WARN(no_review_cadence)."""
    row = _row(_manifest(_with(["mandate", "review_cadence"], _DROP)), 3)
    assert "no_review_cadence" in _w(row)


# --- UKA-04 ------------------------------------------------------------------------


def _uka04(tmp_path, agent, **files):
    return _row(_manifest(agent), 4, _repo(tmp_path, **files))


def test_T24_autonomous_without_stop_control_fails(tmp_path):
    """T24: autonomous agent, no stop_control -> FAIL(no_stop_control)."""
    a = _with(["stop_control"], _DROP, _agent(autonomy="autonomous"))
    assert "no_stop_control" in _uka04(tmp_path, a).fail_codes


@pytest.mark.parametrize(
    ("fixture", "mechanism"), [("T25", "magic"), ("T28c", "sdk_pause")]
)
def test_T25_T28c_mechanism_not_allowed(tmp_path, fixture, mechanism):
    """T25: mechanism `magic`; T28c: `sdk_pause` (reserved, rejected) -> FAIL(mechanism_not_allowed)."""
    a = _with(["stop_control", "mechanism"], mechanism)
    assert "mechanism_not_allowed" in _uka04(tmp_path, a).fail_codes, fixture


@pytest.mark.parametrize(
    ("fixture", "last_tested", "untested"),
    [
        ("T26", _d(-90), False),  # inclusive edge
        ("T27", _d(-91), True),
        ("T28", _d(+4), True),  # future date
        ("T28d", _d(-25) + "T09:00:00Z", False),  # datetime: the date part is used
    ],
)
def test_T26_T27_T28_T28d_stop_test_window(tmp_path, fixture, last_tested, untested):
    """T26 today-90 PASS · T27 today-91 WARN · T28 future WARN · T28d datetime PASS."""
    a = _with(["stop_control", "last_tested"], last_tested)
    row = _uka04(tmp_path, a)
    assert ("stop_control_untested" in _w(row)) is untested, (fixture, row)
    assert not _f(row), fixture


def test_T28b_feature_flag_spelling_is_normalised(tmp_path):
    """T28b: mechanism `feature-flag` -> normalised to feature_flag, PASS."""
    row = _uka04(tmp_path, _with(["stop_control", "mechanism"], "feature-flag"))
    assert not _f(row)
    assert not _w(row)


@pytest.mark.parametrize(("fixture", "text"), [("T28e", ""), ("T28e-ws", "  \n\t\n")])
def test_T28e_empty_runbook_warns_evidence_empty(tmp_path, fixture, text):
    """T28e zero-byte runbook; T28e-ws whitespace-only -> WARN(evidence_empty), not FAIL."""
    repo = _repo(tmp_path)
    (repo / RUNBOOK).write_text(text, encoding="utf-8")
    row = _row(_manifest(_agent()), 4, repo)
    assert "evidence_empty" in _w(row), fixture
    assert not _f(row), fixture


# --- UKA-05 ------------------------------------------------------------------------


def _consumer(**disclosures):
    d = {"ai_interaction": True, "limits_of_advice": True, "human_route": True,
         "evidence_ref": NOTICE}  # fmt: skip
    d.update(disclosures)
    return _agent(
        consumer_facing=True, disclosures={k: v for k, v in d.items() if v is not _DROP}
    )


def test_T29_consumer_agent_without_disclosures_fails(tmp_path):
    """T29: consumer-facing agent, no disclosures -> FAIL(no_disclosures)."""
    a = _agent(consumer_facing=True)
    row = _row(_manifest(a), 5, _repo(tmp_path))
    assert "no_disclosures" in _f(row)


def test_T30_limits_of_advice_false_fails(tmp_path):
    """T30: limits_of_advice false -> FAIL(limits_of_advice_missing)."""
    row = _row(_manifest(_consumer(limits_of_advice=False)), 5, _repo(tmp_path))
    assert "limits_of_advice_missing" in _f(row)


def test_T32_human_route_missing_warns(tmp_path):
    """T32: human_route missing -> WARN(human_route_missing)."""
    row = _row(_manifest(_consumer(human_route=_DROP)), 5, _repo(tmp_path))
    assert "human_route_missing" in _w(row)
    assert not _f(row)


@pytest.mark.parametrize(("fixture", "text"), [("T32c", ""), ("T32c-ws", " \n\t")])
def test_T32c_empty_disclosure_evidence_warns_not_fails(tmp_path, fixture, text):
    """T32c zero-byte / T32c-ws whitespace disclosure evidence -> WARN(evidence_empty), not FAIL."""
    repo = _repo(tmp_path)
    (repo / NOTICE).write_text(text, encoding="utf-8")
    row = _row(_manifest(_consumer()), 5, repo)
    assert "evidence_empty" in _w(row), fixture
    assert not _f(row), fixture


# --- UKA-08 ------------------------------------------------------------------------


def test_T38_gated_tool_without_log_is_not_evaluated():
    """T38: approval-gated tool, no --agent-log -> Not evaluated, reason
    'no agent decision log supplied'; never a row, never N/A."""
    res = _run(_manifest(_agent()), 8)
    assert res.not_evaluated == "no agent decision log supplied"
    assert res.not_applicable is None


def test_T38b_no_gated_tool_is_not_applicable():
    """T38b: agents, no approval-gated tool, no log -> N/A 'Not applicable: no approval-gated tool'."""
    res = _run(_manifest(_with(["tools", 0, "requires_approval"], False)), 8)
    assert res.not_applicable == "Not applicable: no approval-gated tool"


def test_T38b_log_no_gated_tool_with_log_is_still_not_applicable(tmp_path):
    """T38b-log: no approval-gated tool + a valid log -> still N/A, same reason."""
    log = _log(tmp_path / LOG_REF, [_entry()])
    res = _run(_manifest(_with(["tools", 0, "requires_approval"], False)), 8, log=log)
    assert res.not_applicable == "Not applicable: no approval-gated tool"


def test_T38b_na_no_agents_is_not_applicable():
    """T38b-na: no agents declared -> N/A 'Not applicable: no agents in scope', and the
    gap report lists it under not_applicable, not as a row."""
    from opencomplai_core.frameworks import evaluate_targets

    m = _manifest()
    res = _run(m, 8)
    assert res.not_applicable == "Not applicable: no agents in scope"
    report = evaluate_targets(m, ["UK_AGENTIC"], commit_ref="x", today=TODAY)[
        "UK_AGENTIC"
    ].report
    assert ROW_IDS[7] not in {a.article for a in report.articles}
    assert ROW_IDS[7] in report.not_applicable


@pytest.mark.parametrize(
    "entries",
    [
        [{"outcome": "error"}, {"outcome": "denied"}],  # gated tool, never a success
        [{"tool": "lookup_order"}],  # a success, but not of the gated tool
    ],
)
def test_T38d_log_without_a_successful_gated_run_is_not_evaluated(tmp_path, entries):
    """T38d (Compliance R-01, adopt the engine): a log with no successful run of an
    approval-gated tool -> Not evaluated 'no logged run of an approval-gated tool', not PASS."""
    log = _log(tmp_path / LOG_REF, [_entry(**e) for e in entries])
    res = _run(_manifest(_agent()), 8, log=log)
    assert res.not_evaluated == "no logged run of an approval-gated tool"
    assert res.not_applicable is None


def test_T38c_broken_chain_is_not_evaluated(tmp_path):
    """T38c: broken chain -> UKA-08 Not evaluated 'decision log chain broken; see UKA-02'."""
    log = _break(_log(tmp_path / LOG_REF, [_entry(), _entry()]))
    res = _run(_manifest(_agent()), 8, log=log)
    assert res.not_evaluated == "decision log chain broken; see UKA-02"
    assert res.run_state is None


def test_T39_gated_run_without_approval_ref_warns(tmp_path):
    """T39: a logged gated run with no approval_ref -> WARN(approval_not_evidenced)."""
    log = _log(tmp_path / LOG_REF, [_entry(approval_ref=_DROP)])
    row = to_row(_run(_manifest(_agent()), 8, log=log), fail_capable=False)
    assert _w(row) == ["approval_not_evidenced"]


def test_T40_gated_run_with_approval_ref_passes(tmp_path):
    """T40: approval_ref recorded -> PASS."""
    log = _log(tmp_path / LOG_REF, [_entry(approval_ref="appr-0001")])
    row = to_row(_run(_manifest(_agent()), 8, log=log), fail_capable=False)
    assert not _w(row)
    assert not _f(row)
