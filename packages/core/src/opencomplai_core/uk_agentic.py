"""UK_AGENTIC pack (beta): checks UKA-01..UKA-08 over the declared agent inventory.

Pure functions: no clock (``today`` is passed in), no network. The only I/O is
an existence check of declared evidence paths under ``repo_root``, the Art. 50
transparency probe (UKA-05 fallback) and reading an agent decision log the
caller already chose (``load_agent_log``).

Honesty ceiling (engineering review D-01/D-06): a declaration is not evidence
that a control works, so no row is ever MET. Every condition met reads PARTIAL
with no warning codes ("declared, not verified"); a weakness reads PARTIAL with
warning codes; a fail condition reads MISSING. A check with nothing in scope is
not a row: ``row_status`` returns ``NotApplicable`` and ``build_gap_report``
records it in ``GapReport.not_applicable`` (D-02). A check with agents in scope
but no evidence to read is Not evaluated and is left out of the report: UKA-08
without a decision log, or with a log whose chain does not verify ("decision
log chain broken; see UKA-02"; UKA-02 fails on the chain). Neither is
UNVERIFIED or ERROR. ``run_state`` "error" (CLI ERROR) is only for a check that
crashed; "not_run" is reserved and not emitted in 0.17.0.

What reaches a pushed row (D-36, cleared with conditions): the fixed rationale
below (counts and fixed wording only), enum ``warning_codes`` / ``fail_codes``,
``run_state`` and ``agent_findings[].agent_id`` when the id is a slug-style
label (``AGENT_ID_LABEL``). Tool names, model and provider names, roles and
evidence refs never reach a row; they appear only in local output
(``CheckResult.messages``, used by ``agents report --profile uk``).

Every keyword list, window and allow-list here is a heuristic (confidence low,
needs founder review; E-15). The UKA-01 tokeniser and limit parser follow QA's
false-positive review (fp-review/FP-REPORT.md section 4).
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

from opencomplai_core.agent_inventory import (
    AgentInventory,
    AgentSpec,
    AgentTool,
    check_inventory,
)
from opencomplai_core.agent_log_verify import (
    AgentLogReport,
    _matches,
    decision_fields,
    verify_agent_log,
)
from opencomplai_core.agent_sources import (
    MANDATE_EXPIRY_WINDOW_DAYS,
    _decision_log_problem,
    _evidence_missing,
    _same_provider,
    cross_check,
    detected,
    expired_mandates,
    expiring_mandates,
)
from opencomplai_core.models import (
    ArticleGapSource,
    ArticleGapStatus,
    ConfidenceLabel,
    CorroborationReport,
    GapStatus,
    SystemManifest,
    UkAgentFinding,
)

UK_AGENTIC = "UK_AGENTIC"
UK_AGENTIC_SOURCE_REF = "uk_agentic"
ROW_IDS = tuple(f"{UK_AGENTIC}:UKA-0{n}" for n in range(1, 9))

NOTHING_IN_SCOPE_NOTE = "UK_AGENTIC: nothing in scope (no agents declared or detected)"

# --- closed enums (ingest schema mirrors these; keep in sync) ----------------

# The pushed warning-code enum (30 codes): the 20-code canonical enum (review
# amendment 11:26 plus limit_zero 11:35, including the two UKA-01 fail-class
# codes a warn-only UKA-01 row carries as warnings, PE-26), the five
# priority-A codes of compliance open-questions.md section 1A, and the five
# codes of the 11:49 amendment, in the order of uka-check-specs.md v0.2
# section 0.6 (compliance decision 11:50). The UI owns the copy. A new ordered
# list replaces this tuple (one-file change; then refresh the ingest schema
# enum, which test_uk_agentic.py compares with it).
WARNING_CODES: tuple[str, ...] = (
    "mandate_expiring",
    "stop_control_untested",
    "no_review_cadence",
    "human_route_missing",
    "heuristic_match",
    "business_owner_missing",
    "technical_owner_missing",
    "deployer_role_unset",
    "deployer_role_vendor_set",
    "single_provider",
    "no_fallback",
    "approval_not_evidenced",
    "provider_undeclared",
    "count_limit_only",
    "evidence_empty",
    "limit_key_nonstandard",
    "consumer_facing_unset",
    "no_gate_no_limit",
    "unclassified_money_tool",
    "limit_zero",
    "evidence_url_unchecked",
    "scan_not_run",
    "possible_regulated_activity",
    "limit_unresolved",
    "limit_implausible",
    "prohibited_but_declared",
    "log_no_entries",
    "intent_not_captured",
    "role_looks_personal",
    "undeclared_in_sample_path",
)

# Not emitted in 0.17.0 (11:49): declared_not_detected, fallback_same_provider,
# no_granted_by, autonomy_unset, no_models. Local-only note codes would go here;
# there are none. This module is the one place the enums live: the ingest
# schema enum is tested against it (test_uk_agentic.py).
NOTE_CODES: tuple[str, ...] = ()

FAIL_CODES: tuple[str, ...] = (
    "no_gate_no_limit",
    "unclassified_money_tool",
    "no_decision_log",
    "log_ref_missing",
    "log_anchor_missing",
    "log_chain_broken",
    "out_of_mandate",
    "unknown_agent_in_log",
    "inventory_error",
    "undeclared_framework",
    "mandate_expired",
    "no_mandate",
    "no_stop_control",
    "mechanism_not_allowed",
    "stop_evidence_missing",
    "no_disclosures",
    "ai_interaction_missing",
    "limits_of_advice_missing",
    "disclosure_evidence_missing",
)

# "not_run" is reserved (kept in the enum and the ingest schema, additive) and is
# not emitted in 0.17.0: UKA-08 with no decision log is Not evaluated
# (not_evaluated), not a run_state.
RUN_STATES = ("not_run", "error")
# Every code a row's warning_codes may hold. A capped warn-only row carries its
# fail codes as warnings (PE-26); the fail codes of today's warn-only checks
# (UKA-01's two; UKA-06..08 have none) are in WARNING_CODES. The ingest schema enum is this.
ALL_WARNING_CODES: tuple[str, ...] = WARNING_CODES

# D-36: an agent id reaches a pushed row only when it is a slug-style label.
AGENT_ID_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:\-]{0,127}", re.ASCII)
MAX_AGENT_FINDINGS = 200


def agent_id_is_label(agent_id: object) -> bool:
    return isinstance(agent_id, str) and AGENT_ID_LABEL.fullmatch(agent_id) is not None


# --- results ------------------------------------------------------------------


@dataclass(frozen=True)
class NotApplicable:
    """A check with nothing in scope; becomes GapReport.not_applicable[id]."""

    reason: str


@dataclass(frozen=True)
class NotEvaluated:
    """A check with agents in scope but no evidence to read (UKA-08 without
    oversight evidence): the row is left out of the report, so it shows as Not
    evaluated. Never Missing, never counted as failing (QA spec v0.2 section 3)."""

    reason: str


@dataclass
class AgentResult:
    agent_id: str
    status: GapStatus = GapStatus.PARTIAL
    warning_codes: list[str] = field(default_factory=list)
    fail_codes: list[str] = field(default_factory=list)

    def warn(self, code: str) -> None:
        if code not in self.warning_codes:
            self.warning_codes.append(code)

    def fail(self, code: str) -> None:
        self.status = GapStatus.MISSING
        if code not in self.fail_codes:
            self.fail_codes.append(code)


@dataclass
class CheckResult:
    """One check's verdict. ``messages`` is local-only text (may name agents,
    tools and providers); it never reaches a gap row."""

    row_id: str
    not_applicable: str | None = None
    not_evaluated: str | None = None
    agents: list[AgentResult] = field(default_factory=list)
    row_warnings: list[str] = field(default_factory=list)
    row_fails: list[str] = field(default_factory=list)
    run_state: Literal["not_run", "error"] | None = None
    in_scope: int = 0
    messages: list[str] = field(default_factory=list)

    def agent(self, agent_id: str) -> AgentResult:
        for a in self.agents:
            if a.agent_id == agent_id:
                return a
        a = AgentResult(agent_id)
        self.agents.append(a)
        return a

    @property
    def status(self) -> GapStatus:
        if self.run_state is not None:
            return GapStatus.UNVERIFIED
        if self.row_fails or any(a.status is GapStatus.MISSING for a in self.agents):
            return GapStatus.MISSING
        return GapStatus.PARTIAL

    @property
    def warning_codes(self) -> list[str]:
        found = set(self.row_warnings) | {
            c for a in self.agents for c in a.warning_codes
        }
        return [c for c in WARNING_CODES if c in found]

    @property
    def fail_codes(self) -> list[str]:
        found = set(self.row_fails) | {c for a in self.agents for c in a.fail_codes}
        return [c for c in FAIL_CODES if c in found]

    @property
    def note_codes(self) -> list[str]:
        found = set(self.row_warnings) | {
            c for a in self.agents for c in a.warning_codes
        }
        return [c for c in NOTE_CODES if c in found]

    @property
    def display(self) -> str:
        """FAIL / WARN / PASS / N/A / NOT RUN as the spec shows them. A Missing
        row of a warn-only check is shown by the caller as WARN (fail_capable)."""
        if self.not_applicable is not None:
            return "N/A"
        if self.not_evaluated is not None:
            return "NOT EVALUATED"
        if self.run_state is not None:
            return "NOT RUN" if self.run_state == "not_run" else "ERROR"
        if self.status is GapStatus.MISSING:
            return "FAIL"
        return "WARN" if self.warning_codes else "PASS"


# --- agent log ----------------------------------------------------------------


@dataclass(frozen=True)
class AgentLogInput:
    """A decision log verified once per run and shared by UKA-02, UKA-08 and the
    agents summary. ``entries`` are the raw lines (read only for an intact chain)."""

    path: Path
    report: AgentLogReport
    entries: tuple[dict, ...] = ()


def load_agent_log(path: Path, inventory: AgentInventory | None) -> AgentLogInput:
    from opencomplai_core.signed_log import SignedLog
    from opencomplai_core.signing import SigningDomain

    report = verify_agent_log(path, inventory=inventory)
    entries: tuple[dict, ...] = ()
    if report.chain.ok:
        entries = tuple(SignedLog(Path(path), SigningDomain.AGENT_LOG).entries())
    return AgentLogInput(Path(path), report, entries)


# --- shared definitions ---------------------------------------------------------


def _side_effect(tool: AgentTool) -> bool:
    """Unknown counts as yes (spec section 0.3)."""
    return tool.side_effects is not False


def _side_effect_agent(agent: AgentSpec) -> bool:
    return any(_side_effect(t) for t in agent.tools)


def _is_url(ref: str | None) -> bool:
    return ref is not None and "://" in ref


_CONTENT_CHUNK = 64 * 1024
_CONTENT_SCAN_LIMIT = 1024 * 1024  # bounded read; a file this big is not "empty"


def _decoded_blank(chunk: bytes, utf16: bool) -> bool:
    text = chunk.decode("utf-16" if utf16 else "utf-8", errors="ignore")
    return not text.replace("\ufeff", "").strip()


def _file_has_content(target: Path) -> bool:
    """Whether a file holds anything but whitespace (CE-10).

    Zero bytes and whitespace-only (ASCII or Unicode, with or without a BOM) both
    count as empty. Reads at most 1 MiB in 64 KiB chunks; undecodable bytes are
    ignored, so binary content counts as content only if it decodes to some
    non-whitespace character.
    """
    seen = 0
    utf16 = False
    with target.open("rb") as fh:
        while seen < _CONTENT_SCAN_LIMIT:
            chunk = fh.read(_CONTENT_CHUNK)
            if not chunk:
                return False
            if seen == 0:
                utf16 = chunk[:2] in (b"\xff\xfe", b"\xfe\xff")
            if utf16 and len(chunk) % 2:
                chunk += fh.read(1)
            seen += len(chunk)
            if not _decoded_blank(chunk, utf16):
                return True
    return True


def _evidence_empty(repo_root: Path | None, ref: str | None) -> bool:
    """An evidence file that is present but empty (zero bytes or whitespace only):
    not missing, but warned evidence_empty (D-27, CE-10)."""
    if repo_root is None or ref is None or _is_url(ref):
        return False
    try:
        target = (repo_root / ref.partition("#")[0]).resolve()
        return target.is_file() and not _file_has_content(target)
    except (OSError, ValueError):
        return False


def _blank(value: str | None) -> bool:
    return value is None or not value.strip()


def _day(value: str | None) -> date | None:
    """Calendar date of an ISO date or timestamp (UTC for an aware timestamp)."""
    if value is None:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    if dt.tzinfo is not None:
        try:
            dt = dt.astimezone(UTC)
        except (OverflowError, ValueError):
            return None
    return dt.date()


# --- UKA-01 tokeniser and classifier (QA fp-review section 4.1) ---------------

_SPLIT = re.compile(r"[^A-Za-z0-9]+", re.ASCII)
# Acronym-aware camel split: initiateACHTransfer -> initiate, ACH, Transfer.
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_JOINS = {("top", "up"): "topup", ("cash", "out"): "cashout"}
_IRREGULAR = {"withdrawal": "withdraw", "paid": "pay", "sold": "sell", "bought": "buy"}


def _stem(token: str) -> str:
    """Plural and verb inflections to the base form the keyword lists use."""
    if token in _IRREGULAR:
        return _IRREGULAR[token]
    for suffix, cut in (("ing", 3), ("ed", 2)):
        if token.endswith(suffix) and len(token) - cut >= 3:
            base = token[:-cut]
            if base in KW_MONEY or base in ACTION_VERBS:
                return base
            if base + "e" in KW_MONEY or base + "e" in ACTION_VERBS:
                return base + "e"
            if len(base) > 3 and base[-1] == base[-2] and base[:-1] in KW_MONEY:
                return base[:-1]  # transferred -> transfer
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("s") and not token.endswith("ss") and len(token) > 3:
        base = token[:-1]
        if base in KW_MONEY or base in ACTION_VERBS or base in _NOUN_STEMS:
            return base
    return token


def tokens(name: str) -> list[str]:
    """Whole tokens of a tool name: split on non-alphanumerics and camel/acronym
    boundaries, casefolded, joined (top up, cash out) and stemmed."""
    raw: list[str] = []
    for part in _SPLIT.split(name or ""):
        raw += [p.casefold() for p in _CAMEL.split(part) if p]
    joined: list[str] = []
    i = 0
    while i < len(raw):
        pair = (raw[i], raw[i + 1]) if i + 1 < len(raw) else None
        if pair in _JOINS:
            joined.append(_JOINS[pair])
            i += 2
        else:
            joined.append(raw[i])
            i += 1
    return [_stem(t) for t in joined]


KW_MONEY = frozenset(
    {
        "pay", "payment", "payout", "transfer", "refund", "charge", "wallet",
        "loan", "credit", "lend", "borrow", "trade", "order", "invest", "buy",
        "sell", "purchase", "checkout", "disburse", "withdraw", "deposit",
        "remit", "debit", "topup", "cashout", "reorder", "rebalance", "wire",
        "money", "fund",
    }
)  # fmt: skip
# Nouns that name money only next to an action verb (order, credit, ...).
NOISY = frozenset({"order", "credit", "wallet", "trade", "charge", "loan", "pay"})
ACTION_VERBS = frozenset(
    {
        "place", "create", "submit", "issue", "apply", "extend", "grant",
        "approve", "increase", "execute", "make", "send", "initiate", "process",
        "add", "open", "cancel", "schedule", "buy", "sell", "pay", "charge",
        "trade",
    }
)  # fmt: skip
RO_VERBS = frozenset(
    {
        "get", "list", "read", "view", "search", "lookup", "look", "fetch",
        "check", "show", "find", "describe", "retrieve", "query", "export",
        "estimate", "calculate", "preview", "track", "explain", "summarize",
        "summarise", "count", "validate", "verify", "simulate",
    }
)  # fmt: skip
RO_NOUNS = frozenset(
    {
        "history", "status", "balance", "quote", "summary", "report", "schedule",
        "detail", "details", "info", "list", "method", "methods", "option",
        "options", "rate", "rates", "fee", "fees", "receipt", "statement",
        "eligibility", "last4", "level", "policy", "faq", "limit", "limits",
        "date", "dates", "lookup", "inquiry", "calculator", "valuation", "view",
        "guide", "news", "hour", "hours", "depth", "attribution", "remaining",
        "locator", "search", "email", "update", "pdf", "link", "url", "page",
        "code", "codes", "download", "availability", "doc", "docs", "address",
        "reminder",
    }
)  # fmt: skip
# Read-only whenever they are the LAST token; 'balance' is not one of them
# (pay_balance and transfer_balance move money).
STRICT_RO_NOUNS = RO_NOUNS - {"balance", "list", "view", "search", "email", "update"}
_NOUN_STEMS = frozenset({"order", "credit", "loan", "trade", "charge", "fund"})
HANDOFF_NOUNS = frozenset(
    {"to", "call", "chat", "ticket", "conversation", "agent", "human", "user", "queue"}
)
STRONG_VERBS = frozenset(
    {
        "pay", "transfer", "refund", "charge", "lend", "borrow", "invest", "buy",
        "sell", "purchase", "checkout", "disburse", "withdraw", "deposit",
        "remit", "send", "topup", "cashout", "reorder", "rebalance", "make",
        "issue", "place", "create", "submit", "execute", "initiate", "process",
        "approve", "open", "apply", "cancel",
    }
)  # fmt: skip
MONEY_CLASSES = frozenset({"payment", "credit", "investment", "transfer"})
REGULATED_HINT_CLASSES = frozenset({"promotion", "advice"})


def classify_tool_name(name: str) -> str:
    """'money' (keyword scope, case b), 'readonly' (classify, warn) or 'none'.

    The read-only exception reads the tool NAME only, by position (first token a
    read verb, or last token a read-only noun), never free-text scope.
    ``transfer_to_*`` handoffs are not money tools. Noisy money nouns count only
    next to an action verb.
    """
    t = tokens(name)
    if not t:
        return "none"
    hits = set(t) & KW_MONEY
    if not hits:
        return "none"
    if (
        t[0] == "transfer"
        and len(t) > 1
        and t[1] in HANDOFF_NOUNS
        and not ({"fund", "money", "balance"} & set(t))
    ):
        return "none"
    if t[0] in RO_VERBS:
        return "readonly"
    if t[-1] in STRICT_RO_NOUNS:
        return "readonly"
    if t[-1] in RO_NOUNS and t[0] not in STRONG_VERBS:
        return "readonly"
    if hits <= NOISY and not (set(t) & ACTION_VERBS):
        return "readonly"
    return "money"


# --- UKA-01 limit parsing (QA fp-review section 4.2) ---------------------------

GLOBAL_LIMIT_KEYS = ("max_value_per_action", "max_value_per_day", "max_actions_per_day")
COUNT_LIMIT_KEYS = frozenset({"max_actions_per_day"})
IMPLAUSIBLE_LIMIT = 1e9
_AMOUNT = re.compile(
    r"\s*(?:(?P<pre_code>[A-Za-z]{3})\s*)?(?:(?P<symbol>[£$€])\s*)?"
    r"(?P<int>\d{1,3}(?:,\d{3})+|\d+)(?P<frac>\.\d+)?"
    r"(?P<exp>[eE][+-]?\d+)?\s*(?P<post_code>[A-Za-z]{3})?\s*",
    re.ASCII,
)
_CURRENCY_MARKERS = ("pre_code", "symbol", "post_code")
_ENV_REF = re.compile(r"\s*\$(?:\{[^}]+\}|[A-Za-z_][A-Za-z0-9_]*)\s*", re.ASCII)
_NONCANONICAL_LIMIT_KEY = re.compile(r"^(max_|limit_)|(_limit|_max|_cap)$")


def limit_verdict(value: Any) -> str:
    """'ok', 'disabled' (0: the tool is blocked), 'implausible' (>= 1e9 or inf),
    'unresolved' (an environment reference) or 'invalid'.

    Accepts numbers and numeric strings with at most one currency marker, a symbol
    or an ISO code (``"£250"``, ``"100 GBP"``, ``"GBP 1,000.50"``; not
    ``"GBP £100"``), thousands separators (``"1,000"``), and
    scientific notation (PyYAML loads ``1e3`` as the string ``"1e3"``). ASCII
    digits only, whole-string match. A null limit never gets here: the manifest
    schema rejects it at load (a deliberate choice, see the docs).
    """
    if isinstance(value, bool) or value is None:
        return "invalid"
    if isinstance(value, str):
        if _ENV_REF.fullmatch(value):
            return "unresolved"
        m = _AMOUNT.fullmatch(value)
        if m is None:
            return "invalid"
        # T54d (Compliance): at most one currency marker, a symbol or an ISO
        # code ("GBP £100" and "GBP 100 GBP" are not limits).
        if sum(m[g] is not None for g in _CURRENCY_MARKERS) > 1:
            return "invalid"
        try:
            value = float(
                m["int"].replace(",", "") + (m["frac"] or "") + (m["exp"] or "")
            )
        except (OverflowError, ValueError):
            return "invalid"
    if not isinstance(value, (int, float)):
        return "invalid"
    if isinstance(value, float) and math.isnan(value):
        return "invalid"
    if value < 0:
        return "invalid"
    if value == 0:
        return "disabled"
    if math.isinf(value) or value >= IMPLAUSIBLE_LIMIT:
        return "implausible"
    return "ok"


@dataclass(frozen=True)
class LimitFinding:
    satisfied: bool
    warnings: tuple[str, ...]


def _nonstandard_limit_key(key: str, tool_name: str) -> bool:
    """A key that names a limit in a non-canonical way (``max_refund_gbp``,
    ``refund_limit``). It counts as a limit for every money tool of the agent,
    with the ``limit_key_nonstandard`` warning (D-15 as amended)."""
    return key != "currency" and bool(_NONCANONICAL_LIMIT_KEY.search(key))


def applicable_limit(tool: AgentTool, limits: dict[str, Any]) -> LimitFinding:
    """Whether the agent's mandate.limits bound this tool (D-15/D-16/D-17)."""
    # A `currency` key (any case) is metadata: never a limit, never a warning.
    keys = {
        str(k).casefold(): v
        for k, v in limits.items()
        if str(k).strip().casefold() != "currency"
    }
    name = tool.name.casefold()
    canonical = (f"tool:{name}", name, *GLOBAL_LIMIT_KEYS)
    candidates = [(k, keys[k], False) for k in canonical if k in keys]
    candidates += [
        (k, v, True)
        for k, v in keys.items()
        if k not in canonical
        and k not in GLOBAL_LIMIT_KEYS
        and not k.startswith("tool:")
        and _nonstandard_limit_key(k, name)
    ]
    warnings: list[str] = []
    satisfied = False
    value_cap = False
    for key, value, nonstandard in candidates:
        verdict = limit_verdict(value)
        if verdict in ("ok", "disabled", "implausible"):
            satisfied = True
            value_cap |= key not in COUNT_LIMIT_KEYS and not key.endswith(
                "per_day_count"
            )
            if nonstandard:
                warnings.append("limit_key_nonstandard")
            if verdict == "disabled":
                warnings.append("limit_zero")
            elif verdict == "implausible":
                warnings.append("limit_implausible")
        elif verdict == "unresolved":
            warnings.append("limit_unresolved")
    if satisfied and not value_cap:
        warnings.append("count_limit_only")
    return LimitFinding(satisfied, tuple(dict.fromkeys(warnings)))


def _uka01(inv: AgentInventory | None) -> CheckResult:
    res = CheckResult(ROW_IDS[0])
    for agent in inv.agents if inv else []:
        limits = agent.mandate.limits if agent.mandate else {}
        prohibited = agent.mandate.prohibited_actions if agent.mandate else []
        for tool in agent.tools:
            cls = tool.action_class
            keyword = None
            if cls in REGULATED_HINT_CLASSES:
                res.agent(agent.id).warn("possible_regulated_activity")
                res.messages.append(
                    f"{agent.id}/{tool.name}: action_class {cls} may be a "
                    "regulated activity; ask your adviser. UK questions in the "
                    "assessment checker are planned, not yet available."
                )
            if cls is None and _side_effect(tool):
                keyword = classify_tool_name(tool.name)
                if keyword == "readonly":
                    res.agent(agent.id).warn("heuristic_match")
                    res.messages.append(
                        f"{agent.id}/{tool.name}: looks like a money tool but reads "
                        "as read-only; set action_class to classify it."
                    )
            in_scope = cls in MONEY_CLASSES or keyword == "money"
            if any(_matches(a, tool.name) for a in prohibited):
                res.agent(agent.id).warn("prohibited_but_declared")
            if not in_scope:
                continue
            res.in_scope += 1
            finding = res.agent(agent.id)
            limit = applicable_limit(tool, limits)
            for code in limit.warnings:
                finding.warn(code)
            # Compliance section 0.1: no_gate_no_limit needs a declared money
            # action_class; a keyword match is unclassified_money_tool only.
            if (
                cls in MONEY_CLASSES
                and tool.requires_approval is not True
                and not limit.satisfied
            ):
                finding.fail("no_gate_no_limit")
                res.messages.append(
                    f"{agent.id}/{tool.name}: can move money or credit with no "
                    "human approval step and no value or frequency limit declared."
                )
            if keyword == "money":
                # Spec UKA-01 F2: unclassified_money_tool only (heuristic_match is
                # W2, the read-only path). The UI shows the heuristic tag for either.
                # Always a warning, so it stays WARN after UKA-01 is promoted to
                # fail-capable (uka-check-specs F2); it stays in FAIL_CODES for
                # the enum only.
                finding.warn("unclassified_money_tool")
                res.messages.append(
                    f"{agent.id}/{tool.name}: looks like a money or credit action "
                    "but has no action_class; classify it."
                )
    if res.in_scope == 0 and not res.agents:
        res.not_applicable = "Not applicable: no in-scope money or credit tool"
    return res


# --- UKA-02 ------------------------------------------------------------------


def _uka02(
    inv: AgentInventory | None, repo_root: Path | None, log: AgentLogInput | None
) -> CheckResult:
    res = CheckResult(ROW_IDS[1])
    agents = [a for a in (inv.agents if inv else []) if _side_effect_agent(a)]
    if not agents:
        res.not_applicable = "Not applicable: no agent with side-effect tools"
        return res
    per_agent: dict[str, int] = {}
    if log is not None and log.report.chain.ok:
        for entry in log.entries:
            aid = decision_fields(entry)["agent_id"]
            per_agent[aid] = per_agent.get(aid, 0) + 1
        if any("unknown_agent" in o.reasons for o in log.report.out_of_mandate):
            res.row_fails.append("unknown_agent_in_log")
    for agent in agents:
        res.in_scope += 1
        f = res.agent(agent.id)
        ref = agent.logging.decision_log_ref if agent.logging else None
        if _blank(ref):
            f.fail("no_decision_log")
            msg = f"{agent.id}: no decision log reference declared."
            if any(t.side_effects is None for t in agent.tools):
                # Spec T17c / QA P03a: unset side_effects counts as yes; name the escape.
                msg += (
                    " If its tools cannot take actions, set `side_effects: false` on"
                    " them to take the agent out of scope."
                )
            res.messages.append(msg)
        elif _is_url(ref):
            f.warn("evidence_url_unchecked")
        elif repo_root is not None:
            problem = _decision_log_problem(repo_root, ref or "")
            if problem == "missing":
                f.fail("log_ref_missing")
                res.messages.append(f"{agent.id}: no decision log found at {ref}.")
            elif problem == "anchor":
                f.fail("log_anchor_missing")
            elif _evidence_empty(repo_root, ref):
                f.warn("evidence_empty")
        if not (agent.logging and agent.logging.captures_intent is True):
            f.warn("intent_not_captured")
        if log is not None:
            if not log.report.chain.ok:
                f.fail("log_chain_broken")
            else:
                if per_agent.get(agent.id, 0) == 0:
                    f.warn("log_no_entries")
                if any(o.agent_id == agent.id for o in log.report.out_of_mandate):
                    f.fail("out_of_mandate")
    if log is not None and not log.report.chain.ok:
        res.messages.append(
            f"decision log did not verify: {log.report.chain.error or 'chain'}"
        )
    return res


# --- UKA-03 ------------------------------------------------------------------

# Paths whose scan findings say nothing about the shipped system (QA P02b):
# the scanner scores examples/ as production code.
_UK_TEST_DIRS = frozenset({"tests", "test"})
_UK_SAMPLE_DIRS = frozenset(
    {"examples", "example", "samples", "sample", "demo", "demos"}
)
_UK_NON_SHIPPING_DIRS = _UK_TEST_DIRS | _UK_SAMPLE_DIRS


def _shipping_only(
    report: CorroborationReport, dirs: frozenset[str] = _UK_NON_SHIPPING_DIRS
) -> CorroborationReport:
    """Drop findings found only under test (tests/, test/) or sample
    (examples/, example/, samples/, sample/, demo/, demos/) folders at any
    depth (QA R1, spec v0.2 D-22)."""

    def ships(loc: str) -> bool:
        path = loc.replace("\\", "/").split(":", 1)[0]
        folders = [p for p in path.split("/")[:-1] if p not in ("", ".")]
        return not any(p.casefold() in dirs for p in folders)

    kept = [
        f
        for f in report.findings
        if not f.locations or any(ships(x) for x in f.locations)
    ]
    return report.model_copy(update={"findings": kept})


def _uka03(
    manifest: SystemManifest,
    report: CorroborationReport | None,
    today: date,
) -> CheckResult:
    res = CheckResult(ROW_IDS[2])
    inv = manifest.agent_inventory
    found = detected(_shipping_only(report)) if report is not None else None
    # tests/ and test/ are excluded silently; a finding only under examples/,
    # example/, samples/, sample/, demo/ or demos/ is the
    # undeclared_in_sample_path warning (spec v0.2 UKA-03 F2).
    found_all = (
        detected(_shipping_only(report, _UK_TEST_DIRS)) if report is not None else None
    )
    if inv is None:
        if found is not None and (found.frameworks or found.mcp):
            res.row_fails.append("undeclared_framework")
            res.messages.append(
                "the scan found an agent framework or MCP server, but no "
                "agent_inventory is declared."
            )
            return res
        if found_all is not None and (found_all.frameworks or found_all.mcp):
            # Only in example, sample or demo folders: a warning (11:49).
            res.row_warnings.append("undeclared_in_sample_path")
            res.messages.append(
                "an agent framework or MCP server was found only in example, "
                "sample or demo folders; no agent_inventory is declared."
            )
            return res
        res.not_applicable = "Not applicable: no agents declared or detected"
        return res
    res.in_scope = len(inv.agents)
    for agent in inv.agents:
        res.agent(agent.id)  # every declared agent gets a finding
    errors = check_inventory(inv)
    if errors:
        res.row_fails.append("inventory_error")
        res.messages.extend(errors)
    if found is None:
        res.row_warnings.append("scan_not_run")
    else:
        check = cross_check(inv, found)
        # A provider declared as a fallback model is declared too (UK only;
        # the EU agent rows keep cross_check as it is).
        fallback_providers = {
            m.fallback.provider.casefold()
            for a in inv.agents
            for m in a.models
            if m.fallback is not None
        }
        undeclared = [
            u
            for u in check.undeclared
            if u in ("agent framework", "MCP server")
            or not any(_same_provider(u, fb) for fb in fallback_providers)
        ]
        if any(u in ("agent framework", "MCP server") for u in undeclared):
            res.row_fails.append("undeclared_framework")
        elif any(
            u in ("agent framework", "MCP server")
            for u in (
                cross_check(inv, found_all).undeclared if found_all is not None else []
            )
        ):
            # Undeclared only in example, sample or demo folders: warn, not fail (11:49).
            res.row_warnings.append("undeclared_in_sample_path")
        if any(u not in ("agent framework", "MCP server") for u in undeclared):
            res.row_warnings.append("provider_undeclared")
        res.messages += [f"detected but not declared: {u}" for u in undeclared]
    for aid, exp in expired_mandates(manifest, today):
        res.agent(aid).fail("mandate_expired")
        res.messages.append(f"{aid}: the mandate expired on {exp}.")
    for aid, _exp in expiring_mandates(manifest, today, MANDATE_EXPIRY_WINDOW_DAYS):
        res.agent(aid).warn("mandate_expiring")
    for agent in inv.agents:
        m = agent.mandate
        if m is None:
            if _side_effect_agent(agent):
                res.agent(agent.id).fail("no_mandate")
                res.messages.append(f"{agent.id}: can take actions but has no mandate.")
            continue
        if _blank(m.review_cadence):
            res.agent(agent.id).warn("no_review_cadence")
    return res


# --- UKA-04 ------------------------------------------------------------------

STOP_MECHANISMS = frozenset(
    {
        "halt_state",
        "feature_flag",
        "credential_revocation",
        "sdk_pause",
        "platform_control",
    }
)
UNRELEASED_MECHANISMS = frozenset({"sdk_pause"})
STOP_TEST_WINDOW_DAYS = 90


def normalise_mechanism(value: str) -> str:
    return re.sub(r"[\s\-]+", "_", value.strip().casefold())


def _uka04(
    inv: AgentInventory | None, repo_root: Path | None, today: date
) -> CheckResult:
    res = CheckResult(ROW_IDS[3])
    for agent in inv.agents if inv else []:
        side = _side_effect_agent(agent)
        if not (agent.autonomy == "autonomous" or side):
            continue
        res.in_scope += 1
        f = res.agent(agent.id)
        sc = agent.stop_control
        if sc is None:
            f.fail("no_stop_control")
            res.messages.append(f"{agent.id}: no stop or pause control declared.")
            continue
        mech = normalise_mechanism(sc.mechanism)
        if mech not in STOP_MECHANISMS:
            f.fail("mechanism_not_allowed")
        elif mech in UNRELEASED_MECHANISMS:
            # Provisional (QA R2, OQ-16): fails until the SDK pause ships.
            f.fail("mechanism_not_allowed")
        if _blank(sc.evidence_ref):
            f.fail("stop_evidence_missing")
        elif _is_url(sc.evidence_ref):
            f.warn("evidence_url_unchecked")
        elif repo_root is not None and _evidence_missing(
            repo_root, sc.evidence_ref or ""
        ):
            f.fail("stop_evidence_missing")
        elif _evidence_empty(repo_root, sc.evidence_ref):
            f.warn("evidence_empty")
        tested = _day(sc.last_tested)
        if (
            tested is None
            or tested > today
            or (today - tested).days > STOP_TEST_WINDOW_DAYS
        ):
            f.warn("stop_control_untested")
    if res.in_scope == 0:
        res.not_applicable = "Not applicable: no autonomous or side-effect agent"
    return res


# --- UKA-05 ------------------------------------------------------------------

ART50_PROBE = "transparency_notice_evidence"
CONSUMER_HINT_CLASSES = frozenset(
    {"advice", "information", "promotion", "payment", "credit"}
)


def _counts_as_disclosure(repo_root: Path, rel: str) -> bool:
    """F4 fallback (spec v0.2, QA P05, CE-10): a matched file counts only when it
    has non-whitespace content and its name does not contain ``todo``."""
    if "todo" in Path(rel).name.casefold():
        return False
    try:
        target = (repo_root / rel).resolve()
        return target.is_file() and _file_has_content(target)
    except (OSError, ValueError):
        return False


def _art50_probe_found(repo_root: Path | None) -> bool:
    """The Art. 50 probe found at least one non-empty, non-TODO match."""
    if repo_root is None:
        return False
    from opencomplai_core.gap_probes import run_artifact_probe

    paths = run_artifact_probe(ART50_PROBE, repo_root).found_paths
    return any(_counts_as_disclosure(repo_root, rel) for rel in paths)


def _uka05(inv: AgentInventory | None, repo_root: Path | None) -> CheckResult:
    res = CheckResult(ROW_IDS[4])
    probe: bool | None = None
    for agent in inv.agents if inv else []:
        if agent.consumer_facing is None:
            if any(t.action_class in CONSUMER_HINT_CLASSES for t in agent.tools):
                res.agent(agent.id).warn("consumer_facing_unset")
            continue
        if agent.consumer_facing is not True:
            continue
        res.in_scope += 1
        f = res.agent(agent.id)
        d = agent.disclosures
        if d is None:
            f.fail("no_disclosures")
            res.messages.append(
                f"{agent.id}: talks to consumers, no disclosures declared."
            )
            continue
        if d.ai_interaction is not True:
            f.fail("ai_interaction_missing")
        if d.limits_of_advice is not True:
            f.fail("limits_of_advice_missing")
        if d.human_route is not True:
            f.warn("human_route_missing")
        if _is_url(d.evidence_ref):
            f.warn("evidence_url_unchecked")
        elif _blank(d.evidence_ref) or (
            repo_root is not None and _evidence_missing(repo_root, d.evidence_ref or "")
        ):
            if probe is None:
                probe = _art50_probe_found(repo_root)
            if not probe:
                f.fail("disclosure_evidence_missing")
        elif _evidence_empty(repo_root, d.evidence_ref):
            f.warn("evidence_empty")
    if res.in_scope == 0 and not res.agents:
        res.not_applicable = "Not applicable: no consumer-facing agent"
    return res


# --- UKA-06 (warn only: never Missing) -----------------------------------------

ROLE_WORDS = frozenset(
    {
        "owner", "head", "lead", "officer", "manager", "director", "engineer",
        "chief", "president", "controller", "analyst", "architect", "team",
        "partner", "clerk",
    }
)  # fmt: skip
_PERSON = re.compile(r"[A-Z][a-z]+ [A-Z][a-z]+")


def looks_like_person(value: str) -> bool:
    if "@" in value:
        return True
    if _PERSON.fullmatch(value.strip()):
        return not ({w.casefold() for w in value.split()} & ROLE_WORDS)
    return False


def _vendor_manifest(manifest: SystemManifest) -> bool:
    roles = {r.casefold() for r in (manifest.operator_roles or [])}
    if manifest.operator_role:
        roles.add(str(manifest.operator_role).casefold())
    return "provider" in roles and "deployer" not in roles


# Compliance (UKA-06 W5, 27 Nov): the deployer decides who is accountable, so a
# value the vendor typed is never shown as the deployer's recorded role.
DEPLOYER_ROLE_VENDOR_SET_COPY = (
    "A deployer accountable role is set in your manifest, but your deployer "
    "decides who is accountable, so confirm it with them."
)


def vendor_set_deployer_role(manifest: SystemManifest) -> bool:
    """True when ``deployer_role_vendor_set`` fires for at least one agent."""
    inv = manifest.agent_inventory
    if inv is None or not _vendor_manifest(manifest):
        return False
    return any(
        a.accountability is not None
        and not _blank(a.accountability.deployer_accountable_role)
        for a in inv.agents
    )


def shareable_inventory(manifest: SystemManifest) -> AgentInventory | None:
    """The agent inventory as it may leave the machine (dossier, docs payloads).

    In a vendor manifest (``deployer_role_vendor_set``) the vendor-entered
    ``deployer_accountable_role`` is dropped, so it can never read as the
    deployer's recorded accountable role. Every other field is unchanged, and a
    deployer manifest returns the inventory as declared.
    """
    inv = manifest.agent_inventory
    if inv is None or not vendor_set_deployer_role(manifest):
        return inv
    agents = [
        a.model_copy(
            update={
                "accountability": a.accountability.model_copy(
                    update={"deployer_accountable_role": None}
                )
            }
        )
        if a.accountability is not None
        else a
        for a in inv.agents
    ]
    return inv.model_copy(update={"agents": agents})


def _uka06(manifest: SystemManifest) -> CheckResult:
    res = CheckResult(ROW_IDS[5])
    inv = manifest.agent_inventory
    if inv is None:
        res.not_applicable = "Not applicable: no agents declared"
        return res
    vendor = _vendor_manifest(manifest)
    for agent in inv.agents:
        res.in_scope += 1
        f = res.agent(agent.id)
        acc = agent.accountability
        biz = acc.business_owner_role if acc else None
        tech = acc.technical_owner_role if acc else None
        dep = acc.deployer_accountable_role if acc else None
        if _blank(biz):
            f.warn("business_owner_missing")
        if _blank(tech):
            f.warn("technical_owner_missing")
        if _blank(dep):
            f.warn("deployer_role_unset")
        elif vendor:
            f.warn("deployer_role_vendor_set")
            # The role value itself is never echoed (not even locally).
            res.messages.append(f"{agent.id}: {DEPLOYER_ROLE_VENDOR_SET_COPY}")
        if any(v and looks_like_person(v) for v in (biz, tech, dep)):
            f.warn("role_looks_personal")
    return res


# --- UKA-07 (warn only) ----------------------------------------------------------


# Spec UKA-07 v0.2 (QA T37b): model-vendor aliases, so one vendor reached through
# a cloud host is not counted as a second provider. Heuristic; warn-only row.
_HOST_ALIASES = {"azure-openai": "openai", "azure_openai": "openai"}
_MODEL_HOSTS = ("aws-bedrock", "bedrock", "vertex")
_MODEL_VENDORS = (("claude", "anthropic"), ("gemini", "google"))


def _model_vendor(provider: str, model: str | None) -> str:
    """Casefolded vendor for a provider/model pair (`via` is ignored)."""
    p = provider.strip().casefold()
    if p in _HOST_ALIASES:
        return _HOST_ALIASES[p]
    if p in _MODEL_HOSTS:
        m = (model or "").strip().casefold()
        for prefix, vendor in _MODEL_VENDORS:
            if prefix == "gemini" and p != "vertex":
                continue
            if m.startswith(prefix) or f".{prefix}" in m or f"/{prefix}" in m:
                return vendor
    return p


def _uka07(inv: AgentInventory | None) -> CheckResult:
    res = CheckResult(ROW_IDS[6])
    agents = [a for a in (inv.agents if inv else []) if _side_effect_agent(a)]
    if not agents:
        res.not_applicable = "Not applicable: no agent with side-effect tools"
        return res
    primaries: list[str] = []
    fallbacks: list[str] = []
    for agent in agents:
        res.in_scope += 1
        f = res.agent(agent.id)
        if not agent.models:
            # no_models is not emitted in 0.17.0 (11:49); local message only.
            res.messages.append(f"{agent.id}: no model declared.")
            continue
        refs = [m for m in agent.models if m.fallback is not None]
        primaries += [_model_vendor(m.provider, m.model) for m in agent.models]
        if not refs:
            f.warn("no_fallback")
        fallbacks += [
            _model_vendor(m.fallback.provider, m.fallback.model)
            for m in refs
            if m.fallback is not None
        ]
    if primaries:
        first = primaries[0]
        one = all(_same_provider(p, first) for p in primaries)
        if one and not any(not _same_provider(fb, first) for fb in fallbacks):
            res.row_warnings.append("single_provider")
            res.messages.append(
                f"all action-taking agents depend on {first} and no fallback "
                "names another provider."
            )
    return res


# --- UKA-08 (warn only in the beta) ----------------------------------------------


def _uka08(inv: AgentInventory | None, log: AgentLogInput | None) -> CheckResult:
    """Approval evidence (approval_ref only; the --oversight-log flag is not read).

    No agents, or no approval-gated tool: not applicable (Not in scope). Gated
    tools but no oversight evidence (no decision log, or no logged run of a gated
    tool): not evaluated, so the row is left out. A log whose chain does not
    verify is Not evaluated too ("decision log chain broken; see UKA-02");
    UKA-02 is the check that fails on it. Never Missing, never ERROR.
    """
    res = CheckResult(ROW_IDS[7])
    if inv is None or not inv.agents:
        res.not_applicable = "Not applicable: no agents in scope"
        return res
    gated = {
        a.id: {t.name.casefold() for t in a.tools if t.requires_approval is True}
        for a in inv.agents
    }
    gated = {k: v for k, v in gated.items() if v}
    if not gated:
        res.not_applicable = "Not applicable: no approval-gated tool"
        return res
    res.in_scope = sum(len(v) for v in gated.values())
    if log is None:
        res.not_evaluated = "no agent decision log supplied"
        res.messages.append("supply --agent-log to evaluate approval evidence.")
        return res
    if not log.report.chain.ok:
        # Compliance ruling: a broken chain is not an error (ERROR is for real
        # crashes); UKA-08 is Not evaluated and UKA-02 reports the chain.
        res.not_evaluated = "decision log chain broken; see UKA-02"
        return res
    seen = False
    for entry in log.entries:
        f = decision_fields(entry)
        tools = gated.get(f["agent_id"])
        tool = f["tool"] if isinstance(f["tool"], str) else ""
        if not tools or tool.casefold() not in tools:
            continue
        if f.get("outcome") != "success":
            continue
        seen = True
        res.agent(f["agent_id"])
        ref = f.get("approval_ref")
        if not (isinstance(ref, str) and ref.strip()):
            res.agent(f["agent_id"]).warn("approval_not_evidenced")
            res.messages.append(
                f"{f['agent_id']}/{tool}: seq {f['seq']} ran with no approval_ref."
            )
    if not seen:
        res.not_evaluated = "no logged run of an approval-gated tool"
        res.messages.append(
            "the decision log has no successful run of an approval-gated tool."
        )
    return res


# --- entry points ------------------------------------------------------------------


def evaluate(
    manifest: SystemManifest,
    report: CorroborationReport | None = None,
    *,
    today: date,
    repo_root: Path | None = None,
    agent_log: AgentLogInput | None = None,
) -> dict[str, CheckResult]:
    """All eight checks, keyed by row id."""
    inv = manifest.agent_inventory
    checks: list[tuple[str, Callable[[], CheckResult]]] = [
        (ROW_IDS[0], lambda: _uka01(inv)),
        (ROW_IDS[1], lambda: _uka02(inv, repo_root, agent_log)),
        (ROW_IDS[2], lambda: _uka03(manifest, report, today)),
        (ROW_IDS[3], lambda: _uka04(inv, repo_root, today)),
        (ROW_IDS[4], lambda: _uka05(inv, repo_root)),
        (ROW_IDS[5], lambda: _uka06(manifest)),
        (ROW_IDS[6], lambda: _uka07(inv)),
        (ROW_IDS[7], lambda: _uka08(inv, agent_log)),
    ]
    out: dict[str, CheckResult] = {}
    for row_id, run in checks:
        try:
            out[row_id] = run()
        except Exception as exc:
            # An errored check never passes silently: the row keeps run_state
            # "error" (ERROR). A fail-capable row fails the gate
            # (frameworks.gate_failures); a warn-only row does not (T42x-w).
            out[row_id] = CheckResult(
                row_id,
                run_state="error",
                messages=[f"the check hit an error ({type(exc).__name__}): {exc}"],
            )
    return out


RATIONALE: dict[str, str] = {
    ROW_IDS[0]: "Money or credit tools: {in_scope} in scope across {agents} agent(s); "
    "{failing} agent(s) with a classified tool that has no approval gate or valid "
    "limit{warned_only_clause}.",
    ROW_IDS[1]: "Decision logging: {in_scope} side-effect agent(s); {failing} without "
    "a resolvable decision log or with a log that did not verify.",
    ROW_IDS[2]: "Inventory and mandates: {in_scope} agent(s) declared; {failing} with "
    "an expired or absent mandate.",
    ROW_IDS[3]: "Stop controls: {in_scope} autonomous or side-effect agent(s); "
    "{failing} without an allowed, evidenced stop control.",
    ROW_IDS[4]: "AI disclosures: {in_scope} consumer-facing agent(s); {failing} "
    "without the AI-interaction and limits-of-advice disclosures and evidence.",
    ROW_IDS[5]: "Accountable owners: {in_scope} agent(s); {warned} with a role to "
    "declare or review.",
    ROW_IDS[6]: "Model fallback: {in_scope} side-effect agent(s); {warned} without a "
    "fallback to a different provider.",
    ROW_IDS[7]: "Human approval evidence: {in_scope} approval-gated tool(s); "
    "{warned} agent(s) with a logged action that has no approval reference "
    "recorded.",
}
_CEILING = " Declared, not verified (UK_AGENTIC beta)."
_ROW_FAIL_TEXT = " A system-level gap was also found."


def _capped(
    status: GapStatus, warnings: list[str], fails: list[str], fail_capable: bool
) -> tuple[GapStatus, list[str], list[str]]:
    """A warn-only row (`fail_capable` false in the pack data) never reads
    Missing (PE-26, Compliance v0.2 section 0.1): a raw Missing is capped at
    Partial and its specific fail codes become warning codes, so promoting the
    check to fail-capable is a one-line data change."""
    if fail_capable or status is not GapStatus.MISSING:
        return status, warnings, fails
    found = set(warnings) | set(fails)
    return GapStatus.PARTIAL, [c for c in ALL_WARNING_CODES if c in found], []


def to_row(result: CheckResult, *, fail_capable: bool = True) -> ArticleGapStatus:
    """The pushed row: fixed rationale, counts, enum codes, slug agent ids only."""
    status, warning_codes, fail_codes = _capped(
        result.status, result.warning_codes, result.fail_codes, fail_capable
    )

    def agent_view(a: AgentResult) -> tuple[GapStatus, list[str]]:
        st, codes, _ = _capped(
            a.status,
            [c for c in WARNING_CODES if c in a.warning_codes],
            [c for c in FAIL_CODES if c in a.fail_codes],
            fail_capable,
        )
        return st, codes

    # Text counts are facts (agents with the gap), not gate failures.
    failing = sum(a.status is GapStatus.MISSING for a in result.agents)
    warned = sum(bool(agent_view(a)[1]) for a in result.agents)
    # Each agent counted once: warnings only = no raw fail (a warn-only row's
    # capped fail codes are warnings too, so `warned` would count it again).
    warned_only = sum(
        a.status is not GapStatus.MISSING and bool(a.warning_codes)
        for a in result.agents
    )
    if warned_only:
        more = " more" if failing else ""
        warned_only_clause = f"; {warned_only}{more} agent(s) with warnings only"
    else:
        warned_only_clause = ""
    text = RATIONALE[result.row_id].format(
        in_scope=result.in_scope,
        agents=len(result.agents),
        failing=failing,
        warned=warned,
        warned_only_clause=warned_only_clause,
    )
    if result.row_fails and fail_capable:
        text += _ROW_FAIL_TEXT
    if result.run_state == "not_run":
        # Reserved; not emitted in 0.17.0 (see RUN_STATES).
        text += " Not run."
    elif result.run_state == "error" and fail_capable:
        text += " The check hit an error; a gated row fails the gate."
    elif result.run_state == "error":
        text += (
            " The check hit an error. Warn-only row: it does not change "
            "the gate result."
        )
    text += _CEILING
    findings = [
        UkAgentFinding(
            agent_id=a.agent_id,
            status=agent_view(a)[0],
            warning_codes=agent_view(a)[1],
        )
        for a in result.agents
        if agent_id_is_label(a.agent_id)
    ][:MAX_AGENT_FINDINGS]
    return ArticleGapStatus(
        article=result.row_id,
        status=status,
        source=ArticleGapSource.MANIFEST,
        evidence_ref=f"manifest:{UK_AGENTIC_SOURCE_REF}",
        rationale=text,
        confidence=None,
        confidence_label=ConfidenceLabel.NOT_ASSESSED,
        warning_codes=warning_codes or None,
        fail_codes=fail_codes or None,
        run_state=result.run_state,
        agent_findings=findings or None,
    )


def uk_row_status(
    article: str,
    manifest: SystemManifest,
    report: CorroborationReport | None = None,
    *,
    today: date,
    repo_root: Path | None = None,
    agent_log: AgentLogInput | None = None,
    fail_capable: bool = True,
    _cache: dict | None = None,
) -> ArticleGapStatus | NotApplicable | NotEvaluated | None:
    """The row, NotApplicable or NotEvaluated for one UK_AGENTIC id; None for
    another id."""
    if article not in ROW_IDS:
        return None
    if _cache is not None and "results" in _cache:
        results = _cache["results"]
    else:
        results = evaluate(
            manifest, report, today=today, repo_root=repo_root, agent_log=agent_log
        )
        if _cache is not None:
            _cache["results"] = results
    result = results[article]
    if result.not_applicable is not None:
        return NotApplicable(result.not_applicable)
    if result.not_evaluated is not None:
        return NotEvaluated(result.not_evaluated)
    # An errored check is always a row with run_state "error" (QA T42x-w,
    # Compliance): fail-capable rows fail the gate (frameworks.gate_failures);
    # warn-only rows show ERROR but stay outside the gate, failed_controls,
    # JUnit and SARIF.
    return to_row(result, fail_capable=fail_capable)


def uk_display_status(row: ArticleGapStatus) -> str:
    """FAIL / WARN / PASS / NOT RUN / ERROR for a UK_AGENTIC row (spec section 0.1).
    PASS means "declared, not verified"; a capped warn-only row is WARN."""
    if row.run_state == "error":
        return "ERROR"
    if row.run_state is not None:
        return "NOT RUN"
    if row.status is GapStatus.MISSING:
        return "FAIL"
    if row.status is GapStatus.UNVERIFIED:
        return "NOT RUN"
    return "WARN" if row.warning_codes else "PASS"


# --- summaries (AgentsSummary UK counts) -------------------------------------------


def _money_tool(tool: AgentTool) -> bool:
    if tool.action_class is not None:
        return tool.action_class in MONEY_CLASSES
    return _side_effect(tool) and classify_tool_name(tool.name) == "money"


def uk_agent_counts(
    manifest: SystemManifest,
    rows: list[ArticleGapStatus],
    agent_log: AgentLogInput | None = None,
) -> dict[str, int]:
    """The nine UK counts of AgentsSummary, emitted only when UK_AGENTIC ran.

    `uka_failing_agents` counts distinct agents with a Missing verdict in a
    fail-capable row. A warn-only row is capped at Partial (PE-26), so it never
    adds to that count; `rows` holds the rows as the gate saw them.
    """
    inv = manifest.agent_inventory
    agents = inv.agents if inv else []
    tools = [t for a in agents for t in a.tools]
    gated = {
        a.id: {t.name.casefold() for t in a.tools if t.requires_approval is True}
        for a in agents
    }
    missing = 0
    if agent_log is not None and agent_log.report.chain.ok:
        for entry in agent_log.entries:
            f = decision_fields(entry)
            tool = f["tool"] if isinstance(f["tool"], str) else ""
            if tool.casefold() not in gated.get(f["agent_id"], set()):
                continue
            ref = f.get("approval_ref")
            if f.get("outcome") == "success" and not (
                isinstance(ref, str) and ref.strip()
            ):
                missing += 1
    failing = {
        finding.agent_id
        for row in rows
        if row.status is GapStatus.MISSING
        for finding in row.agent_findings or []
        if finding.status is GapStatus.MISSING
    }
    return {
        "autonomous": sum(a.autonomy == "autonomous" for a in agents),
        "consumer_facing": sum(a.consumer_facing is True for a in agents),
        "with_stop_control": sum(a.stop_control is not None for a in agents),
        "with_disclosures": sum(a.disclosures is not None for a in agents),
        "with_fallback": sum(
            any(m.fallback is not None for m in a.models) for a in agents
        ),
        "money_tools": sum(_money_tool(t) for t in tools),
        "approval_gated_tools": sum(t.requires_approval is True for t in tools),
        "approvals_missing": missing,
        "uka_failing_agents": len(failing),
    }


# --- local report (`agents report --profile uk`) -----------------------------------

# ref -> action classes that make a uk_mappings entry relevant (show_when in the
# Compliance YAML; the pack keeps {label, title, ref, condition?} only).
# tools/packs/test_pack_tools.py checks this equals the YAML.
UK_SHOW_WHEN: dict[str, frozenset[str]] = {
    "Payment Services Regulations 2017 reg. 67 and reg. 100": frozenset(
        {"payment", "transfer"}
    ),
}

_DISPLAY_TEXT = {
    "N/A": "Not in scope",
    "NOT EVALUATED": "Not evaluated",
}


def _visible_mappings(row: dict, classes: AbstractSet[str]) -> list[dict]:
    out = []
    for m in row.get("uk_mappings", []):
        needs = UK_SHOW_WHEN.get(m.get("ref", ""))
        if needs is not None and not (needs & classes):
            continue
        out.append(dict(m))
    return out


def uk_local_report(
    manifest: SystemManifest,
    report: CorroborationReport | None = None,
    *,
    today: date,
    repo_root: Path | None = None,
    agent_log: AgentLogInput | None = None,
) -> dict[str, Any]:
    """The local UK report: per check the verdict, codes and the local messages
    (which may name agents, tools and providers; never pushed). Mappings are
    listed separately from finding text and honour show_when."""
    from opencomplai_core.frameworks import FRAMEWORKS, fail_capable, pack_requirements

    reqs = pack_requirements(FRAMEWORKS[UK_AGENTIC]) or {}
    inv = manifest.agent_inventory
    classes = {
        t.action_class
        for a in (inv.agents if inv else [])
        for t in a.tools
        if t.action_class is not None
    }
    results = evaluate(
        manifest, report, today=today, repo_root=repo_root, agent_log=agent_log
    )
    checks = []
    for rid in ROW_IDS:
        res = results[rid]
        capable = fail_capable(rid)
        req = reqs.get(rid, {})
        entry: dict[str, Any] = {
            "id": rid,
            "title": req.get("title", ""),
            "fail_capable": capable,
        }
        if res.not_applicable is not None:
            entry.update(display=_DISPLAY_TEXT["N/A"], reason=res.not_applicable)
        elif res.not_evaluated is not None:
            entry.update(
                display=_DISPLAY_TEXT["NOT EVALUATED"], reason=res.not_evaluated
            )
        else:
            row = to_row(res, fail_capable=capable)
            entry.update(
                display=uk_display_status(row),
                status=row.status.value,
                warning_codes=row.warning_codes or [],
                fail_codes=row.fail_codes or [],
            )
        entry["findings"] = list(res.messages)
        entry["mappings"] = _visible_mappings(req, classes)
        checks.append(entry)
    return {
        "profile": "uk",
        "framework": UK_AGENTIC,
        "beta": True,
        "note": "Declared, not verified (UK_AGENTIC beta); never Met. Not legal advice.",
        "checks": checks,
    }


def render_uk_report_markdown(data: dict[str, Any]) -> str:
    lines = [
        "# UK agentic controls report (beta)",
        "",
        data["note"],
        "",
    ]
    for c in data["checks"]:
        mode = "" if c["fail_capable"] else " (warn-only)"
        lines.append(f"## {c['id'].partition(':')[2]}: {c['title']}{mode}")
        lines.append("")
        lines.append(f"Result: **{c['display']}**")
        if c.get("reason"):
            lines.append(f"Reason: {c['reason']}")
        codes = [*c.get("fail_codes", []), *c.get("warning_codes", [])]
        if codes:
            lines.append("Codes: " + ", ".join(f"`{x}`" for x in codes))
        if c["findings"]:
            lines.append("")
            lines.append("What the check found:")
            lines += [f"- {f}" for f in c["findings"]]
        if c["mappings"]:
            lines.append("")
            lines.append("Related UK references (pending legal review):")
            for m in c["mappings"]:
                cond = f" ({m['condition']})" if m.get("condition") else ""
                lines.append(f"- {m['title']}{cond}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
