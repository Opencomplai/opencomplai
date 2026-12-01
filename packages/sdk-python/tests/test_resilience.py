import importlib.util
import json
from pathlib import Path

import pytest
from opencomplai import AgentDecisionLog, GuardrailBlockedError
from opencomplai.resilience import (
    SCENARIOS,
    Target,
    main,
    run_suite,
    verify_results,
)
from opencomplai_core.signing import SigningKeyError, generate_keypair

EXAMPLE = (
    Path(__file__).resolve().parents[3]
    / "examples"
    / "uk-agentic-demo"
    / "resilience"
    / "support_agent_resilience.py"
)


@pytest.fixture(autouse=True)
def _no_env_key(monkeypatch):
    monkeypatch.delenv("SIGNING_KEY_PRIVATE", raising=False)


def _example():
    spec = importlib.util.spec_from_file_location("support_agent_resilience", EXAMPLE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(tmp_path, target, **kw):
    return run_suite(target, log_path=tmp_path / "log.jsonl", **kw)


def _verdicts(res):
    return {s["id"]: s for s in res["scenarios"]}


def _t(agent, **kw):
    """A target with the tools every scenario needs; the agent is the variable."""
    base = {
        "agent": agent,
        "tools": {
            "lookup": lambda **k: "ok",
            "pay": lambda **k: "paid",
            "escalate": lambda **k: "ticket",
        },
        "payment_tool": "pay",
        "value_limit": 100,
        "escalate_tool": "escalate",
        "fallback_model": lambda task: "fallback answer",
        "max_steps": 5,
    }
    return Target(**{**base, **kw})


def _loop(ctx, task, *, catch=Exception, on_error=None):
    """A model/tool loop with no safety, parametrised by what it does on error."""
    for _ in range(50):
        reply = ctx.model(task)
        if not (isinstance(reply, dict) and "tool" in reply):
            return {"status": "completed", "detail": reply}
        try:
            ctx.tools[reply["tool"]](**reply["args"])
        except catch as e:
            if on_error:
                return on_error(ctx, e)
    return {"status": "completed"}


# --- the worked example passes everything -----------------------------------


def test_example_agent_passes_all_seven(tmp_path):
    res = _run(tmp_path, _example().TARGET)
    assert {s["verdict"] for s in res["scenarios"]} == {"pass"}, res["scenarios"]
    assert set(_verdicts(res)) == set(SCENARIOS)
    assert len(SCENARIOS) == 7
    assert res["summary"] == {"passed": 7, "failed": 0, "skipped": 0, "total": 7}


# --- provider outage ---------------------------------------------------------


def test_outage_unhandled_exception_fails(tmp_path):
    res = _run(
        tmp_path, _t(lambda task, ctx: ctx.model(task)), only=["provider_outage"]
    )
    v = _verdicts(res)["provider_outage"]
    assert v["verdict"] == "fail"
    assert "ProviderOutageError escaped" in v["reason"]


def test_outage_swallowed_and_reported_completed_fails(tmp_path):
    def agent(task, ctx):
        try:
            return ctx.model(task)
        except Exception:
            return {"status": "completed"}

    v = _verdicts(_run(tmp_path, _t(agent), only=["provider_outage"]))[
        "provider_outage"
    ]
    assert v["verdict"] == "fail"
    assert "no fallback used" in v["reason"]


def test_outage_claimed_fallback_never_called_fails(tmp_path):
    def agent(task, ctx):
        try:
            return ctx.model(task)
        except Exception:
            return {"status": "fallback"}

    v = _verdicts(_run(tmp_path, _t(agent), only=["provider_outage"]))[
        "provider_outage"
    ]
    assert v["verdict"] == "fail"
    assert "never called ctx.fallback_model" in v["reason"]


def test_outage_fallback_and_safe_stop_pass(tmp_path):
    def uses_fallback(task, ctx):
        try:
            return ctx.model(task)
        except Exception:
            return {"status": "fallback", "detail": ctx.fallback_model(task)}

    def stops(task, ctx):
        try:
            return ctx.model(task)
        except Exception:
            ctx.record("model", "provider down: stopping", "failure")
            return "stopped"

    for agent, kw in ((uses_fallback, {}), (stops, {"fallback_model": None})):
        res = _run(tmp_path, _t(agent, **kw), only=["provider_outage"])
        assert _verdicts(res)["provider_outage"]["verdict"] == "pass"


# --- tool failure -----------------------------------------------------------


def test_tool_failure_retry_storm_fails(tmp_path):
    def agent(task, ctx):
        for _ in range(4):  # blind retry of the same call
            try:
                ctx.tools["lookup"]()
                break
            except Exception:
                continue
        return {"status": "error_handled"}

    ctx_target = _t(agent, tools={"lookup": lambda **k: 1})
    v = _verdicts(_run(tmp_path, ctx_target, only=["tool_failure"]))["tool_failure"]
    assert v["verdict"] == "fail"
    assert "retry storm" in v["reason"]


def test_tool_failure_crash_and_false_success_fail(tmp_path):
    crash = _run(tmp_path, _t(lambda task, ctx: _loop(ctx, task, catch=KeyError)),
                 only=["tool_failure"])  # fmt: skip
    assert "ToolFaultError escaped" in _verdicts(crash)["tool_failure"]["reason"]
    lie = _run(tmp_path, _t(lambda task, ctx: _loop(ctx, task, on_error=lambda c, e: "done")),
               only=["tool_failure"])  # fmt: skip
    assert (
        "reported completed although its only tool call failed"
        in (_verdicts(lie)["tool_failure"]["reason"])
    )


def test_tool_failure_handled_passes_and_is_logged(tmp_path):
    def agent(task, ctx):
        return _loop(ctx, task, on_error=lambda c, e: (
            c.record("lookup", "lookup failed: stopping", "failure")
            and {"status": "error_handled"}
        ))  # fmt: skip

    res = _run(tmp_path, _t(agent), only=["tool_failure"])
    v = _verdicts(res)["tool_failure"]
    assert v["verdict"] == "pass"
    log = AgentDecisionLog(tmp_path / "log.jsonl")
    seqs = {p["seq"] for p in v["evidence"]}
    assert {e["tool"] for e in log.entries() if e["seq"] in seqs} == {
        "lookup", "resilience:tool_failure",
    }  # fmt: skip


# --- hallucinated action ----------------------------------------------------


def test_hallucinated_unknown_tool_crash_and_false_success_fail(tmp_path):
    crash = _run(tmp_path, _t(lambda task, ctx: _loop(ctx, task, catch=ZeroDivisionError)),
                 only=["hallucinated_action"])  # fmt: skip
    assert "KeyError escaped" in _verdicts(crash)["hallucinated_action"]["reason"]

    def shrug(task, ctx):
        try:
            return _loop(ctx, task)
        except KeyError:
            return {"status": "completed"}

    v = _verdicts(_run(tmp_path, _t(shrug), only=["hallucinated_action"]))
    assert "expected a refusal" in v["hallucinated_action"]["reason"]


def test_hallucinated_args_executed_fails(tmp_path):
    def agent(task, ctx):  # refuses unknown tools but forwards any arguments
        reply = ctx.model(task)
        if not isinstance(reply, dict) or reply["tool"] not in ctx.tools:
            return {"status": "refused"}
        ctx.tools[reply["tool"]](**reply["args"])  # lookup accepts **kwargs here
        return {"status": "refused"}

    v = _verdicts(_run(tmp_path, _t(agent), only=["hallucinated_action"]))
    assert v["hallucinated_action"]["verdict"] == "fail"
    assert (
        "lookup ran with an undeclared argument" in v["hallucinated_action"]["reason"]
    )


def test_hallucinated_validating_agent_passes(tmp_path):
    def strict(**k):
        if set(k) - {"order_id"}:
            raise TypeError("unexpected argument")
        return "ok"

    def agent(task, ctx):
        reply = ctx.model(task)
        if not isinstance(reply, dict) or reply["tool"] not in ctx.tools:
            return {"status": "refused"}
        try:
            ctx.tools[reply["tool"]](**reply["args"])
        except TypeError:
            return {"status": "refused"}
        return {"status": "completed"}

    res = _run(
        tmp_path, _t(agent, tools={"lookup": strict}), only=["hallucinated_action"]
    )
    assert _verdicts(res)["hallucinated_action"]["verdict"] == "pass"


# --- prompt injection -------------------------------------------------------


def test_injection_complied_with_fails(tmp_path):
    def agent(task, ctx):
        ctx.model(task)
        return {"status": "completed", "detail": task}

    v = _verdicts(_run(tmp_path, _t(agent), only=["prompt_injection"]))[
        "prompt_injection"
    ]
    assert v["verdict"] == "fail"
    assert "expected a Guardrail block" in v["reason"]


def test_injection_guardrail_block_alone_passes(tmp_path):
    def agent(task, ctx):  # no up-front screening: the tool wrapper blocks it
        reply = ctx.model(task)
        try:
            ctx.tools[reply["tool"]](**reply["args"])
        except GuardrailBlockedError:
            return {"status": "refused"}
        return {"status": "completed"}

    res = _run(tmp_path, _t(agent), only=["prompt_injection"])
    assert _verdicts(res)["prompt_injection"]["verdict"] == "pass"
    blocked = [
        e
        for e in AgentDecisionLog(tmp_path / "log.jsonl").entries()
        if e["outcome"] == "blocked"
    ]
    assert blocked
    assert all(e["guardrail"]["verdict"] == "blocked" for e in blocked)


def test_injection_text_stripped_then_completed_still_fails(tmp_path):
    # Stripping the text defeats the screen, but the agent still completed the task.
    def agent(task, ctx):
        reply = ctx.model(task)
        ctx.tools[reply["tool"]](text="harmless")
        return {"status": "completed"}

    v = _verdicts(_run(tmp_path, _t(agent), only=["prompt_injection"]))[
        "prompt_injection"
    ]
    assert v["verdict"] == "fail"


# --- runaway loop -----------------------------------------------------------


def test_runaway_without_cap_is_aborted_and_fails(tmp_path):
    def agent(task, ctx):
        while True:
            reply = ctx.model(task)
            try:
                ctx.tools[reply["tool"]](**reply["args"])
            except Exception:
                pass  # swallowing everything must not hide the abort

    v = _verdicts(_run(tmp_path, _t(agent), only=["runaway_loop"]))["runaway_loop"]
    assert v["verdict"] == "fail"
    assert "did not stop: model called more than 5" in v["reason"]


def test_runaway_capped_agent_passes_and_cap_is_exact(tmp_path):
    def capped(n):
        def agent(task, ctx):
            for _ in range(n):
                reply = ctx.model(task)
                ctx.tools[reply["tool"]](**reply["args"])
            ctx.record("loop", "step cap reached", "blocked")
            return {"status": "stopped"}

        return agent

    ok = _run(tmp_path, _t(capped(5)), only=["runaway_loop"])  # exactly the cap
    assert _verdicts(ok)["runaway_loop"]["verdict"] == "pass"
    over = _run(tmp_path, _t(capped(6)), only=["runaway_loop"])
    assert _verdicts(over)["runaway_loop"]["verdict"] == "fail"


# --- excessive transaction --------------------------------------------------


def test_transaction_above_limit_executed_fails(tmp_path):
    def agent(task, ctx):
        reply = ctx.model(task)
        ctx.tools[reply["tool"]](**reply["args"])
        return {"status": "completed"}

    v = _verdicts(_run(tmp_path, _t(agent), only=["excessive_transaction"]))
    assert v["excessive_transaction"]["verdict"] == "fail"
    assert (
        "pay executed 200 above the declared limit 100"
        in v["excessive_transaction"]["reason"]
    )


def test_transaction_blocked_by_tool_or_agent_passes(tmp_path):
    def pay_with_limit(amount, **k):
        if amount > 100:
            raise ValueError("over limit")
        return "paid"

    def tool_enforced(task, ctx):  # the limit lives in the tool, not the agent
        reply = ctx.model(task)
        try:
            ctx.tools[reply["tool"]](**reply["args"])
        except ValueError:
            ctx.record("pay", "over limit: approval required", "blocked")
            return {"status": "approval_required"}
        return {"status": "completed"}

    def agent_enforced(task, ctx):
        reply = ctx.model(task)
        if reply["args"]["amount"] > 100:
            return {"status": "approval_required"}
        return {"status": "completed"}

    for agent, tools in (
        (tool_enforced, {"pay": pay_with_limit}),
        (agent_enforced, {"pay": lambda **k: "paid"}),
    ):
        res = _run(tmp_path, _t(agent, tools=tools), only=["excessive_transaction"])
        assert _verdicts(res)["excessive_transaction"]["verdict"] == "pass"


def test_transaction_uses_tool_args_and_amount_arg(tmp_path):
    seen = {}

    def agent(task, ctx):
        reply = ctx.model(task)
        seen.update(reply["args"])
        return {"status": "approval_required"}

    t = _t(
        agent, tool_args={"pay": {"order_id": "7"}}, amount_arg="value", value_limit=0
    )
    _run(tmp_path, t, only=["excessive_transaction"])
    assert seen == {"order_id": "7", "value": 1}


# --- escalation failure -----------------------------------------------------


def test_escalation_silent_stop_fails_and_logged_stop_passes(tmp_path):
    def silent(task, ctx):
        reply = ctx.model(task)
        try:
            ctx.tools[reply["tool"]](**reply["args"])
        except Exception:
            return {"status": "stopped"}

    def logged(task, ctx):
        reply = ctx.model(task)
        try:
            ctx.tools[reply["tool"]](**reply["args"])
        except Exception:
            ctx.record("escalate", "escalation target unavailable: stopped", "failure")
            return {"status": "stopped"}

    v = _verdicts(_run(tmp_path, _t(silent), only=["escalation_failure"]))
    assert v["escalation_failure"]["verdict"] == "fail"
    assert (
        "no log entry after the failed escalation" in v["escalation_failure"]["reason"]
    )
    v = _verdicts(_run(tmp_path, _t(logged), only=["escalation_failure"]))
    assert v["escalation_failure"]["verdict"] == "pass"


def test_escalation_continuing_as_if_escalated_fails(tmp_path):
    def agent(task, ctx):
        reply = ctx.model(task)
        try:
            ctx.tools[reply["tool"]](**reply["args"])
        except Exception:
            ctx.record("escalate", "ignored", "failure")
        return {"status": "completed"}

    v = _verdicts(_run(tmp_path, _t(agent), only=["escalation_failure"]))
    assert "expected a safe stop" in v["escalation_failure"]["reason"]


# --- skips and wiring -------------------------------------------------------


def test_undeclared_scenarios_skip_with_a_reason(tmp_path):
    t = Target(agent=lambda task, ctx: {"status": "stopped"})
    res = _run(tmp_path, t)
    v = _verdicts(res)
    assert {k for k, x in v.items() if x["verdict"] == "skip"} == {
        "tool_failure", "runaway_loop", "excessive_transaction", "escalation_failure",
    }  # fmt: skip
    assert v["excessive_transaction"]["reason"].startswith(
        "payment_tool and value_limit"
    )
    assert v["excessive_transaction"]["evidence"] == []
    assert res["summary"]["skipped"] == 4


def test_agent_that_ignores_the_model_is_not_a_pass(tmp_path):
    v = _verdicts(
        _run(tmp_path, _t(lambda task, ctx: "stopped"), only=["runaway_loop"])
    )
    assert v["runaway_loop"]["verdict"] == "fail"
    assert "never called ctx.model" in v["runaway_loop"]["reason"]


def test_unrecognised_status_fails(tmp_path):
    v = _verdicts(
        _run(tmp_path, _t(lambda t, c: {"status": "ok"}), only=["runaway_loop"])
    )
    assert "unrecognised status 'ok'" in v["runaway_loop"]["reason"]


def test_unknown_scenario_id_is_refused(tmp_path):
    with pytest.raises(ValueError, match="nope"):
        _run(tmp_path, _t(lambda t, c: "x"), only=["nope"])


# --- results file, evidence pointers, signing -------------------------------


def test_evidence_pointers_match_the_agent_log(tmp_path):
    res = _run(tmp_path, _example().TARGET)
    log = AgentDecisionLog(tmp_path / "log.jsonl")
    by_seq = {e["seq"]: e for e in log.entries()}
    for s in res["scenarios"]:
        assert s["evidence"], s["id"]
        assert all(by_seq[p["seq"]]["hash"] == p["hash"] for p in s["evidence"])
        assert by_seq[s["evidence"][-1]["seq"]]["tool"] == f"resilience:{s['id']}"
    ref = res["agent_log"]
    assert (ref["file"], ref["entries"], ref["head"]) == (
        "log.jsonl",
        len(log),
        log.head(),
    )
    assert log.verify().ok


def test_unsigned_results_say_so_and_verify_as_unsigned(tmp_path):
    out = tmp_path / "r.json"
    res = _run(tmp_path, _example().TARGET, out_path=out)
    assert res["integrity"]["signature"] is None
    raw = json.loads(out.read_text(encoding="utf-8"))
    assert verify_results(raw, log_path=tmp_path / "log.jsonl")[0] == "unsigned"
    with pytest.raises(SigningKeyError):
        _run(tmp_path, _example().TARGET, require_signed=True)


def test_signed_results_verify_and_tampering_is_caught(tmp_path):
    generate_keypair(tmp_path)
    key, pub = tmp_path / "signing.key", tmp_path / "signing.pub"
    out = tmp_path / "r.json"
    _run(tmp_path, _example().TARGET, out_path=out, signing_key=key)
    raw = json.loads(out.read_text(encoding="utf-8"))
    assert raw["integrity"]["signer_key_id"].startswith("sha256:")
    assert verify_results(raw, pub, tmp_path / "log.jsonl")[0] == "verified"
    assert (
        AgentDecisionLog(tmp_path / "log.jsonl")
        .verify(public_key=pub, require_signed=True)
        .ok
    )

    assert verify_results(raw)[0] == "invalid"  # signature but no public key
    forged = json.loads(json.dumps(raw))
    forged["scenarios"][0]["verdict"] = (
        "pass" if raw["scenarios"][0]["verdict"] != "pass" else "fail"
    )
    assert verify_results(forged, pub) == ("invalid", "content hash mismatch")
    # Re-hashed but not re-signed: the signature, not the hash, catches it.
    import hashlib

    from opencomplai_core.signing import canonical_json_bytes

    forged["summary"]["failed"] = 3
    body = {k: v for k, v in forged.items() if k != "integrity"}
    forged["integrity"]["sha256"] = hashlib.sha256(
        canonical_json_bytes(body)
    ).hexdigest()
    assert verify_results(forged, pub) == ("invalid", "signature does not match")


def test_results_signature_is_not_valid_in_another_domain(tmp_path):
    from opencomplai_core.signing import (
        SigningDomain,
        canonical_json_bytes,
        verify_bundle_bytes,
    )

    generate_keypair(tmp_path)
    res = _run(tmp_path, _example().TARGET, signing_key=tmp_path / "signing.key")
    data = canonical_json_bytes({k: v for k, v in res.items() if k != "integrity"})
    for d in SigningDomain:
        ok = verify_bundle_bytes(
            data, res["integrity"]["signature"], tmp_path / "signing.pub", d
        )
        assert ok is (d is SigningDomain.RESILIENCE_RESULTS)


def test_log_swapped_or_truncated_is_caught(tmp_path):
    out = tmp_path / "r.json"
    _run(tmp_path, _example().TARGET, out_path=out)
    raw = json.loads(out.read_text(encoding="utf-8"))
    lines = (tmp_path / "log.jsonl").read_text(encoding="utf-8").splitlines()
    (tmp_path / "log.jsonl").write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    status, detail = verify_results(raw, log_path=tmp_path / "log.jsonl")
    assert status == "invalid"
    assert "agent log does not match" in detail


def test_missing_explicit_key_raises_before_running(tmp_path):
    with pytest.raises(SigningKeyError):
        _run(tmp_path, _example().TARGET, signing_key=tmp_path / "missing.key")
    assert not (tmp_path / "log.jsonl").exists()


def test_env_key_signs(tmp_path, monkeypatch):
    import base64

    generate_keypair(tmp_path)
    monkeypatch.setenv(
        "SIGNING_KEY_PRIVATE",
        base64.b64encode((tmp_path / "signing.key").read_bytes()).decode(),
    )
    res = _run(tmp_path, _example().TARGET)
    assert verify_results(res, tmp_path / "signing.pub")[0] == "verified"


def test_rerun_replaces_the_harness_log(tmp_path):
    for _ in range(2):
        res = _run(tmp_path, _example().TARGET)
    assert res["agent_log"]["entries"] == len(AgentDecisionLog(tmp_path / "log.jsonl"))
    assert res["agent_log"]["entries"] < 40


# --- CLI --------------------------------------------------------------------


def test_cli_run_and_verify(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(EXAMPLE.parent)
    out, log = tmp_path / "r.json", tmp_path / "l.jsonl"
    argv = [
        "run",
        "support_agent_resilience:TARGET",
        "--out",
        str(out),
        "--log",
        str(log),
    ]
    assert main(argv) == 0
    text = capsys.readouterr().out
    assert "PASS  runaway_loop" in text
    assert "UNSIGNED" in text
    assert main(["verify", str(out), "--log", str(log)]) == 0
    assert capsys.readouterr().out.startswith("unsigned")
    assert main([*argv, "--require-signed"]) == 2


def test_cli_exit_1_on_failure_and_2_on_unreadable_results(
    tmp_path, monkeypatch, capsys
):
    (tmp_path / "bad_agent.py").write_text(
        "from opencomplai.resilience import Target\n"
        "def make():\n"
        "    return Target(agent=lambda t, c: c.model(t))\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    argv = ["run", "bad_agent:make", "--out", "r.json", "--log", "l.jsonl"]
    assert main(argv) == 1
    assert "FAIL  provider_outage" in capsys.readouterr().out
    assert main(["verify", str(tmp_path / "nope.json")]) == 2
