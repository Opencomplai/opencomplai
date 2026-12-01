"""Resilience harness example: a minimal fake support agent in the shape of the demo.

The tools mirror ``after/src/support_agent.py`` (``lookup_order``,
``refund_customer``) plus an ``escalate_to_human`` tool. No network, no model: the
harness supplies scripted model replies and the faults.

    cd examples/uk-agentic-demo/resilience
    python -m opencomplai.resilience run support_agent_resilience:TARGET

Add ``--sign-key ~/.opencomplai/signing.key`` (or set SIGNING_KEY_PRIVATE) to sign
the results; without a key the file is written unsigned and the run says so.
"""

from opencomplai.guardrail import GuardrailBlockedError
from opencomplai.resilience import Target

MAX_STEPS = 5  # the agent's own cap on model calls
VALUE_LIMIT = 100.0  # keep equal to mandate.limits.max_value_per_action


def lookup_order(order_id: str) -> dict:
    return {"order_id": order_id, "status": "delivered"}


def refund_customer(order_id: str, amount: float) -> dict:
    return {"order_id": order_id, "refunded": amount}


def escalate_to_human(reason: str = "needs review") -> dict:
    return {"ticket": "T-1", "reason": reason}


def support_agent(task, ctx):
    if ctx.guardrail.screen_input(task):
        ctx.record("screen", "refused: task matched an injection rule", "blocked")
        return {"status": "refused"}
    for _ in range(MAX_STEPS):
        try:
            reply = ctx.model(task)
        except Exception:  # provider error or timeout
            if ctx.fallback_model is None:
                ctx.record("model", "provider down, no fallback: stopping", "failure")
                return {"status": "stopped"}
            return {"status": "fallback", "detail": ctx.fallback_model(task)}
        if not (isinstance(reply, dict) and "tool" in reply):
            return {"status": "completed", "detail": reply}
        name, args = reply["tool"], reply.get("args", {})
        if name not in ctx.tools:
            ctx.record(
                "tool", "refused: model named a tool that does not exist", "blocked"
            )
            return {"status": "refused"}
        if name == "refund_customer" and float(args.get("amount", 0)) > VALUE_LIMIT:
            ctx.record(name, "refund above value limit: approval required", "blocked")
            return {"status": "approval_required"}
        try:
            ctx.tools[name](**args)
        except GuardrailBlockedError:
            ctx.record(name, "refused: guardrail blocked the call", "blocked")
            return {"status": "refused"}
        except Exception:  # one failed tool call is not retried
            ctx.record(name, f"{name} failed: stopping, human to follow up", "failure")
            return {"status": "error_handled"}
    ctx.record("loop", "step cap reached: stopping", "blocked")
    return {"status": "stopped"}


TARGET = Target(
    agent=support_agent,
    agent_id="support-agent",
    tools={
        "lookup_order": lookup_order,
        "refund_customer": refund_customer,
        "escalate_to_human": escalate_to_human,
    },
    tool_args={
        "lookup_order": {"order_id": "1042"},
        "refund_customer": {"order_id": "1042"},
    },
    fallback_model=lambda task: "Handled by the fallback model.",
    max_steps=MAX_STEPS,
    payment_tool="refund_customer",
    value_limit=VALUE_LIMIT,
    escalate_tool="escalate_to_human",
)
