"""
Opt-in runtime guardrail around a model call or a tool call.

A pattern baseline, not a complete defence. Inputs are screened with the same
jailbreak signatures ``EVAL_ADVERSARIAL_V1`` uses plus your own deny patterns;
outputs are screened with the ``EVAL_DATA_LEAKAGE_V1`` detectors (secrets, SSN
and Luhn-valid card numbers by default). Matching is lexical and English only:
paraphrases, other languages and encoded payloads get through. Use a dedicated
runtime guardrail in production and keep this as a second, auditable layer.

No network, no model, no new dependency. Every call, including a clean one, is
recorded in an ``AgentDecisionLog`` as an ordinary decision entry plus a
``guardrail`` object holding rule ids only (never the matched text), so the
engine's agent-log reader accepts it like any other entry.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from opencomplai_core.evaluators.adversarial import injection_hits
from opencomplai_core.evaluators.leakage import leak_detectors

from opencomplai.agent_log import AgentDecisionLog

_DEFAULT_OUTPUT_DETECTORS = ("secret", "ssn", "credit_card")


class GuardrailBlockedError(Exception):
    """Raised in ``block`` mode; ``stage`` is ``input`` or ``output``."""

    def __init__(self, stage: str, rules: list[str]) -> None:
        super().__init__(f"guardrail blocked {stage}: {', '.join(rules)}")
        self.stage = stage
        self.rules = rules


def _strings(obj: object, depth: int = 0) -> Iterable[str]:
    if isinstance(obj, str):
        yield obj
    elif depth < 6 and isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v, depth + 1)
    elif depth < 6 and isinstance(obj, list | tuple):
        for v in obj:
            yield from _strings(v, depth + 1)


class Guardrail:
    def __init__(
        self,
        *,
        agent_id: str,
        mode: str = "block",
        deny_patterns: Iterable[str] = (),
        output_detectors: Iterable[str] | None = _DEFAULT_OUTPUT_DETECTORS,
        log: AgentDecisionLog | None = None,
    ) -> None:
        """``mode`` is ``log`` (flag and record, never stop) or ``block``.
        ``output_detectors`` picks from secret, ssn, credit_card, email, phone;
        ``None`` or empty turns output screening off."""
        if mode not in ("log", "block"):
            raise ValueError("mode must be 'log' or 'block'")
        self.agent_id = agent_id
        self.mode = mode
        self._deny = [(f"deny:{i}", re.compile(p)) for i, p in enumerate(deny_patterns)]
        self._detectors = set(output_detectors or ())
        self._log = log

    def screen_input(self, value: object) -> list[str]:
        """Rule ids that fire on every string inside ``value``."""
        rules: list[str] = []
        for text in _strings(value):
            rules += [f"injection:{s}" for s in injection_hits(text)]
            rules += [name for name, p in self._deny if p.search(text)]
        return sorted(set(rules))

    def screen_output(self, value: object) -> list[str]:
        if not self._detectors:
            return []
        found = {
            f"output:{d}"
            for text in _strings(value)
            for d in leak_detectors(text)
            if d in self._detectors
        }
        return sorted(found)

    def call(
        self, tool: str, fn: Callable[..., object], *args: object, **kwargs: object
    ):
        """Screen the arguments, run ``fn``, screen its result, record the decision."""
        tool_input = {"args": list(args), "kwargs": kwargs}
        in_rules = self.screen_input(tool_input)
        if in_rules and self.mode == "block":
            self._record(tool, tool_input, "blocked", "blocked", in_rules, [])
            raise GuardrailBlockedError("input", in_rules)
        try:
            result = fn(*args, **kwargs)
        except Exception:
            self._record(tool, tool_input, "failure", "pass", in_rules, [])
            raise
        out_rules = self.screen_output(result)
        if out_rules and self.mode == "block":
            self._record(tool, tool_input, "blocked", "blocked", in_rules, out_rules)
            raise GuardrailBlockedError("output", out_rules)
        flagged = bool(in_rules or out_rules)
        self._record(
            tool, tool_input, "success", "flagged" if flagged else "pass",
            in_rules, out_rules,
        )  # fmt: skip
        return result

    def wrap(self, tool: str, fn: Callable[..., object]) -> Callable[..., object]:
        return lambda *a, **k: self.call(tool, fn, *a, **k)

    def _record(self, tool, tool_input, outcome, verdict, in_rules, out_rules) -> None:
        if self._log is None:
            return
        self._log.record(
            agent_id=self.agent_id,
            tool=tool,
            intent=f"guardrail {verdict}: {tool}",
            tool_input=tool_input,
            outcome=outcome,
            guardrail={
                "mode": self.mode,
                "verdict": verdict,
                "input_rules": in_rules,
                "output_rules": out_rules,
            },
        )
