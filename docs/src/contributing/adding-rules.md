# Adding Rules

Rules are the core extensibility point of Opencomplai. Each rule is a deterministic check that maps an `AssessmentInput` to a `RuleResult`.

## File locations

| File | Purpose |
|---|---|
| `packages/core/src/opencomplai_core/rules.py` | All rule implementations and `RULE_REGISTRY` |
| `packages/core/tests/test_engine.py` | Engine tests (add your rule's tests here) |
| `packages/core/src/opencomplai_core/data/ruleset_history.json` | One entry per `RULE_SET_VERSION`; add yours (see [Step 4](#step-4-bump-the-rule-set-version)) |

## Step 1: Understand `BaseRule`

```python
from abc import ABC, abstractmethod
from opencomplai_core.models import AssessmentInput, RuleResult

class BaseRule(ABC):
    @property
    @abstractmethod
    def rule_id(self) -> str: ...       # e.g. "EU_AIA_ART6_HIGH_RISK"

    @property
    @abstractmethod
    def rule_name(self) -> str: ...     # Human-readable name

    @property
    @abstractmethod
    def reference(self) -> str: ...     # EU AI Act article reference

    @abstractmethod
    def evaluate(self, input: AssessmentInput) -> RuleResult: ...
```

## Step 2: Write your rule

Add a new class to `rules.py`. Use the naming convention `EU_AIA_<ARTICLE>_<DESCRIPTION>` for the `rule_id`. The rule below is only an illustration of the shape: Article 50 is not an assessed rule today, and registering it as written would make every chatbot fail `check` (see [What a new rule changes](#what-a-new-rule-changes)).

```python
class TransparencyObligationRule(BaseRule):
    rule_id = "EU_AIA_ART50_TRANSPARENCY"
    rule_name = "Transparency Obligation (Article 50)"
    reference = "EU AI Act, Article 50"

    CHATBOT_SIGNALS: frozenset[str] = frozenset([
        "chatbot", "conversational", "virtual assistant",
        "chat assistant", "dialogue system",
    ])

    def evaluate(self, input: AssessmentInput) -> RuleResult:
        use_case = input.model.use_case.lower()
        is_chatbot = any(signal in use_case for signal in self.CHATBOT_SIGNALS)
        disclosure_present = input.answers.get("chatbot_disclosure", False)

        if is_chatbot and not disclosure_present:
            return RuleResult(
                rule_id=self.rule_id,
                rule_name=self.rule_name,
                passed=False,
                rationale=(
                    f"Use case '{input.model.use_case}' indicates a chatbot / conversational "
                    "system. Article 50 requires disclosure to users that they are interacting "
                    "with an AI. Set answers['chatbot_disclosure'] = True to confirm compliance."
                ),
                reference=self.reference,
            )

        return RuleResult(
            rule_id=self.rule_id,
            rule_name=self.rule_name,
            passed=True,
            rationale="Transparency obligation satisfied or not applicable.",
            reference=self.reference,
        )
```

## Step 3: Register the rule

Append an instance to `RULE_REGISTRY` at the bottom of `rules.py`:

```python
RULE_REGISTRY: list[BaseRule] = [
    UnacceptableRiskRule(),
    AnnexIIIClassifierRule(),
    ProfilingDetectionRule(),
    SubstantialModificationRule(),
    TransparencyObligationRule(),   # add here
]
```

The engine iterates `RULE_REGISTRY` on every `assess()` call. The rule then runs in the SDK, in
`opencomplai check` and in the risk-engine service. Registering it is not the whole change: do
Step 4 as well, and read [What a new rule changes](#what-a-new-rule-changes).

## Step 4: Bump the rule-set version

`RULE_SET_VERSION` in `rules.py` is "bumped when any rule logic, keyword list, or reference
changes", and every generated dossier cites it. Raise it (for example `1.6.0` to `1.7.0`) and add a
matching last entry to `data/ruleset_history.json`, with `version`, `summary`, `changes` (a list),
`source`, `confidence` and `needs_founder_review`. `test_ruleset_history.py` fails if the last
entry does not equal `RULE_SET_VERSION`, or if an entry lacks any of those fields.

## Step 5: Write tests

Add tests to `packages/core/tests/test_engine.py`:

```python
from opencomplai_core.engine import assess
from opencomplai_core.models import AssessmentInput, ModelMetadata


def _make_input(use_case: str, answers: dict | None = None) -> AssessmentInput:
    return AssessmentInput(
        model=ModelMetadata(
            name="test-model",
            version="1.0",
            modality="text",
            use_case=use_case,
            deployment_context="test",
        ),
        answers=answers or {},
    )


def test_transparency_chatbot_without_disclosure():
    result = assess(_make_input("customer support chatbot"))
    rule = next(r for r in result.rule_results if r.rule_id == "EU_AIA_ART50_TRANSPARENCY")
    assert not rule.passed


def test_transparency_chatbot_with_disclosure():
    result = assess(_make_input("customer support chatbot", {"chatbot_disclosure": True}))
    rule = next(r for r in result.rule_results if r.rule_id == "EU_AIA_ART50_TRANSPARENCY")
    assert rule.passed


def test_transparency_non_chatbot():
    result = assess(_make_input("image classifier for quality control"))
    rule = next(r for r in result.rule_results if r.rule_id == "EU_AIA_ART50_TRANSPARENCY")
    assert rule.passed
```

## Step 6: Run the tests

=== "macOS / Linux"
    ```bash
    uv run pytest packages/core packages/cli packages/sdk-python -q
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv run pytest packages/core packages/cli packages/sdk-python -q
    ```

All existing tests must still pass. New tests must pass. No regressions. Run the CLI and SDK
suites too, not only `test_engine.py`: they hold the golden outputs that a new rule can change.

## What a new rule changes

- **`check` fails on any failed rule.** In local mode `opencomplai check` turns every failed
  rule into `control_fail` (exit `1`) and lists its `rule_id` in `failed_controls`. A failed
  rule that is not one of the four built-in ones makes the overall `risk_level` `limited`, because
  `_classify_risk` in `engine.py` only knows the built-in ids. Decide whether your rule should
  fail a build, and if it needs its own risk level, change `_classify_risk` and the matching
  tests.
- **Counts and goldens move.** `assess()` reports `rules_evaluated`, so the docs that say "four
  rules" (the [SDK quickstart](../sdk/quickstart.md), for example) and tests that assert it change.
  A rule that fails for an input an existing test uses changes that test's result. When we added
  the Article 50 example above to a clean checkout, the engine test for a customer support
  chatbot, the gold set and the CLI golden snapshots all failed, because the chatbot now fails a
  rule. Fix the cause. Regenerate a golden snapshot only when the change is the intended one, and
  say so in the pull request.
- **The service path ignores it.** In service-backed mode the CLI derives failed controls from
  the risk engine's three flags (trap, profiling, high risk), so a new rule's id does not appear
  in `failed_controls` there until that mapping is extended.

## Rule design guidelines

- **Deterministic:** same input same output, always.
- **No side effects:** rules must not write files, make HTTP calls, or import from `cli`.
- **Informative rationale:** the `rationale` field is user-facing. Write it as a sentence a developer will read in the compliance report.
- **Accurate reference:** always cite the specific article or clause of the framework the rule belongs to. Every rule today is an EU AI Act rule, cited by article. To assess another framework, write a [framework pack](adding-framework-packs.md) instead of a rule.
- **Use `answers` for signals you cannot infer:** if a determination requires human input (e.g. "has the system undergone a conformity assessment?"), key it in `AssessmentInput.answers` and document the key in this page.
