# Adding Rules

Rules are the core extensibility point of Opencomplai. Each rule is a deterministic check that maps an `AssessmentInput` to a `RuleResult`.

## File locations

| File | Purpose |
|---|---|
| `packages/core/src/opencomplai_core/rules.py` | All rule implementations and `RULE_REGISTRY` |
| `packages/core/tests/test_engine.py` | Engine tests (add your rule's tests here) |
| `packages/core/src/opencomplai_core/data/ruleset_history.json` | One entry per `RULE_SET_VERSION`; add yours (see [Step 4](#step-4-bump-the-rule-set-version)) |
| `packages/cli/tests/golden/` | CLI output snapshots. Every new rule changes some of them (see [Step 6](#step-6-run-the-tests-and-the-cli)) |
| `docs/src/concepts/rules.md`, `docs/src/concepts/control-codes.md` | The pages that list every rule id (see [Step 7](#step-7-update-the-docs)) |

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

Append an instance to `RULE_REGISTRY` at the bottom of `rules.py`. Your class must be defined above
the list:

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

Add tests at the end of `packages/core/tests/test_engine.py`. The file already imports `assess` and
defines a `_make_input(use_case, answers=None)` helper, so add only the test functions. A second copy
of the imports or the helper fails `ruff check`.

```python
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

## Step 6: Run the tests and the CLI

Start with the quick ones: the engine, the version history and the CLI snapshots.

=== "macOS / Linux"
    ```bash
    uv run pytest packages/core/tests/test_engine.py packages/core/tests/test_ruleset_history.py packages/cli/tests/test_golden_eu_output.py -q
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv run pytest packages/core/tests/test_engine.py packages/core/tests/test_ruleset_history.py packages/cli/tests/test_golden_eu_output.py -q
    ```

Expect `... drifted` failures in `test_golden_eu_output.py`, even if your rule passes on every input
there. The snapshots hold the rule-set version and `rationale_hash`, a hash of the line "N rules
passed, M rules failed", and the HTML report prints one row per rule. Update the snapshots:

=== "macOS / Linux"
    ```bash
    OPENCOMPLAI_UPDATE_GOLDEN=1 uv run pytest packages/cli/tests/test_golden_eu_output.py -q
    git diff packages/cli/tests/golden
    ```

=== "Windows (PowerShell)"
    ```powershell
    $env:OPENCOMPLAI_UPDATE_GOLDEN = "1"
    uv run pytest packages/cli/tests/test_golden_eu_output.py -q
    Remove-Item Env:OPENCOMPLAI_UPDATE_GOLDEN
    git diff packages/cli/tests/golden
    ```

Read the diff before you commit it. For a rule that passes on the snapshot inputs, only
`rationale_hash`, the rule-set version and one new row in `report.html` change. If `result` or
`failed_controls` changed too, your rule fails an input it should not, or the change needs a reason
in the pull request.

Some snapshots, and `data/gap_article_map.json`, are also listed with their checksums in
`tools/packs/eu_freeze.sha256` and `tools/packs/nist_freeze.sha256`. No test compares them, so name the
files you changed in the pull request and a maintainer updates the lists.

Then see your rule in a real result:

```bash
uv run opencomplai risk classify --system-id demo --intended-purpose "a purpose your rule should catch" --output json
```

Your `rule_id` is in `rule_results` with its `rationale`. The human output gives only the counts.

Last, run the linter and the three suites:

=== "macOS / Linux"
    ```bash
    uv run ruff check . && uv run ruff format --check .
    uv run pytest packages/core packages/cli packages/sdk-python -q
    ```

=== "Windows (PowerShell)"
    ```powershell
    uv run ruff check .; uv run ruff format --check .
    uv run pytest packages/core packages/cli packages/sdk-python -q
    ```

All existing tests must still pass. New tests must pass. No regressions. Run the CLI and SDK
suites too, not only `test_engine.py`: they hold the golden outputs that a new rule changes. They take
many minutes. On Windows, run the same suites once before your change: a few tests start shell scripts and
fail without Git Bash, and that is not your rule.

## Step 7: Update the docs

- Add the `rule_id` to the table in [Rules](../concepts/rules.md#rule-id-naming-convention).
- Add a section and a quick-reference row to [Control codes](../concepts/control-codes.md), which lists
  every code the tool can emit.
- If the rule reads a key of `answers`, add it to the table in
  [Using `answers`](../examples/advanced-patterns.md#using-answers-for-rule-customisation).
- Add a line under `[Unreleased]` in `CHANGELOG.md`.

## What a new rule changes

- **`check` fails on any failed rule.** In local mode `opencomplai check` turns every failed
  rule into `control_fail` (exit `1`) and lists its `rule_id` in `failed_controls`. A failed
  rule that is not one of the four built-in ones makes the overall `risk_level` `limited`, because
  `_classify_risk` in `engine.py` only knows the built-in ids. Decide whether your rule should
  fail a build, and if it needs its own risk level, change `_classify_risk` and the matching
  tests.
- **The CLI cannot set your `answers` key.** `check` fills `answers` from `--change-context` only, and only
  with `substantial_modification` (`_answers_from_change_context` in
  `packages/cli/src/opencomplai_cli/commands/check.py`). `risk classify` passes no answers. So a rule that
  fails until `answers["..."]` is set, like the example above, can be satisfied from Python but fails every
  matching CLI run. Either add a way to declare the answer, or make the rule pass when the answer is missing.
- **The gap report does not use it.** `opencomplai gaps` decides an article row from the sources in
  `packages/core/src/opencomplai_core/data/gap_article_map.json`. A new rule changes no row until you add
  `{ "kind": "rule", "ref": "<your rule_id>" }` there. A rule source reads Met when the rule passes, so add
  it only if passing the rule is real evidence for the article. After an edit, run
  `python scripts/generate_principle_docs.py`.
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
- **Use `answers` for signals you cannot infer:** if a determination requires human input (e.g. "has the system undergone a conformity assessment?"), key it in `AssessmentInput.answers` and document the key (see [Step 7](#step-7-update-the-docs)). Read [What a new rule changes](#what-a-new-rule-changes) first: the CLI does not pass new keys.
