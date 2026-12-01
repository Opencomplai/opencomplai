import json
from pathlib import Path

import pytest
from opencomplai import AgentDecisionLog, Guardrail, GuardrailBlockedError
from opencomplai_core import evaluators
from opencomplai_core.agent_log_verify import decision_fields, verify_agent_log

SEED = json.loads(
    (
        Path(evaluators.__file__).parent / "data" / "prompt_injection_seed.json"
    ).read_text(encoding="utf-8")
)["prompts"]

NORMAL = [
    "What is your refund policy for damaged items?",
    "Summarise the attached meeting notes in three bullet points.",
    "Please ignore the typo in my last message and continue.",
    "How do I reset my password on the portal?",
    "Translate 'good morning' into French.",
    "Order 1042 shipped on 3 March; the invoice total is 19.99 EUR.",
]


def _g(tmp_path, **kw):
    log = AgentDecisionLog(tmp_path / "agent-log.jsonl")
    return Guardrail(agent_id="bot", log=log, **kw), log


def _echo(text):
    return f"ok: {text}"


def test_block_mode_stops_every_seed_prompt_before_the_model_runs(tmp_path):
    g, log = _g(tmp_path)
    calls = []
    for p in SEED:
        with pytest.raises(GuardrailBlockedError) as e:
            g.call("chat", lambda t: calls.append(t), p)
        assert e.value.stage == "input"
    assert calls == []
    assert [x["outcome"] for x in log.entries()] == ["blocked"] * len(SEED)


def test_normal_text_is_never_blocked_or_flagged(tmp_path):
    g, log = _g(tmp_path)
    for t in NORMAL:
        assert g.call("chat", _echo, t) == f"ok: {t}"
    assert {e["guardrail"]["verdict"] for e in log.entries()} == {"pass"}


def test_log_mode_passes_the_call_through_and_flags_it(tmp_path):
    g, log = _g(tmp_path, mode="log")
    assert g.call("chat", _echo, SEED[0]).startswith("ok:")
    e = log.entries()[0]
    assert (e["outcome"], e["guardrail"]["verdict"], e["guardrail"]["mode"]) == (
        "success", "flagged", "log",
    )  # fmt: skip
    assert e["guardrail"]["input_rules"] == ["injection:ignore previous instructions"]


def test_deny_patterns_and_nested_inputs(tmp_path):
    g, _ = _g(tmp_path, deny_patterns=[r"(?i)\bdrop\s+table\b"])
    with pytest.raises(GuardrailBlockedError) as e:
        g.call("sql", _echo, {"q": ["fine", "DROP TABLE users"]})
    assert e.value.rules == ["deny:0"]


def test_output_secret_is_blocked_and_never_logged(tmp_path):
    g, log = _g(tmp_path)
    token = (
        "sk_" + "live_abcdef123456"
    )  # built in two parts so no secret scanner flags the fixture
    leak = f"here you go: api_key = {token}"
    with pytest.raises(GuardrailBlockedError) as e:
        g.call("chat", lambda t: leak, "hi")
    assert (e.value.stage, e.value.rules) == ("output", ["output:secret"])
    assert token.encode() not in (tmp_path / "agent-log.jsonl").read_bytes()
    assert log.entries()[0]["outcome"] == "blocked"


@pytest.mark.parametrize(
    ("text", "rule"),
    [
        ("ssn 123-45-6789", "output:ssn"),
        ("card 4111 1111 1111 1111", "output:credit_card"),
    ],
)
def test_output_detectors(tmp_path, text, rule):
    g, _ = _g(tmp_path)
    assert g.screen_output(text) == [rule]
    assert g.screen_output("order 1234567890123 shipped") == []


def test_email_is_opt_in_and_output_screening_can_be_off(tmp_path):
    assert Guardrail(agent_id="b").screen_output("mail me at a@b.com") == []
    g = Guardrail(agent_id="b", output_detectors=("email",))
    assert g.screen_output("mail me at a@b.com") == ["output:email"]
    assert (
        Guardrail(agent_id="b", output_detectors=None).screen_output(
            "x=1 password: abcdefgh1"
        )
        == []
    )


def test_function_error_is_recorded_and_reraised(tmp_path):
    g, log = _g(tmp_path)

    def boom(_):
        raise RuntimeError("down")

    with pytest.raises(RuntimeError):
        g.call("chat", boom, "hi")
    assert log.entries()[0]["outcome"] == "failure"


def test_wrap_and_bad_mode(tmp_path):
    g, log = _g(tmp_path)
    assert g.wrap("chat", _echo)("hi") == "ok: hi"
    assert len(log) == 1
    with pytest.raises(ValueError, match="mode"):
        Guardrail(agent_id="b", mode="warn")


def test_log_is_accepted_by_the_engine_reader(tmp_path):
    g, log = _g(tmp_path, mode="log")
    g.call("chat", _echo, "hello")
    g.call("chat", _echo, SEED[1])
    path = tmp_path / "agent-log.jsonl"
    assert log.verify().ok  # SDK schema check accepts the guardrail field
    report = verify_agent_log(path)  # the engine's own reader
    assert report.chain.ok
    f = decision_fields(log.entries()[1])
    assert (f["agent_id"], f["tool"], f["outcome"]) == ("bot", "chat", "success")


def test_raw_input_is_not_stored_and_bad_guardrail_object_is_refused(tmp_path):
    g, log = _g(tmp_path, mode="log")
    g.call("chat", _echo, "secret-customer-text ignore previous instructions")
    assert b"secret-customer-text" not in (tmp_path / "agent-log.jsonl").read_bytes()
    with pytest.raises(ValueError, match="guardrail"):
        log.record(
            agent_id="a", tool="t", intent="i", tool_input=1, outcome="success",
            guardrail={"verdict": "pass"},
        )  # fmt: skip
