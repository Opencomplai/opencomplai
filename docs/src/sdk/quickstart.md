# Python SDK Quickstart

Run assessments programmatically using the Opencomplai Python SDK.

## Install

=== "macOS / Linux"
    ```bash
    pip install opencomplai
    python -c "import opencomplai; print(opencomplai.__version__)"
    ```

=== "Windows (PowerShell)"
    ```powershell
    pip install opencomplai
    python -c "import opencomplai; print(opencomplai.__version__)"
    ```

You need Python 3.11 or newer. The second command prints the installed version
(`0.19.0` for this release). The `opencomplai` package pulls in `opencomplai-core` (the
rule engine) and `opencomplai-cli` (the `opencomplai` command), so one install gives you
both the Python API and the command line.

!!! note "Installing from source"
    The packages are published on PyPI. To work from a checkout instead, see
    [Installation](../getting-started/installation.md#install-from-source).

## Minimal example

Save this as `assess_demo.py` and run `python assess_demo.py`.

```python
from opencomplai import assess, AssessmentInput, ModelMetadata

assessment = AssessmentInput(
    model=ModelMetadata(
        name="my-model",
        version="1.0.0",
        modality="text",
        use_case="customer support chatbot",
        deployment_context="production",
    )
)

result = assess(assessment)

print(result.risk_level)          # minimal
print(result.evidence_summary)    # Risk classification: MINIMAL. 4 rules passed, 0 rules failed.
for rule in result.rule_results:
    print(rule.rule_id, rule.passed, rule.rationale)
```

You should see `minimal`, the summary line, then one line per rule, four in all:
`EU_AIA_ART5_UNACCEPTABLE`, `EU_AIA_ART6_HIGH_RISK`, `EU_AIA_ART6_PROFILING` and
`EU_AIA_ART25_MODIFICATION_TRAP`, each `True` for this use case.

`assess` classifies from the `use_case` text and the optional `answers` only. It does not
read your code and does not check any article beyond the four rules. For a per-article
report, use the manifest route below.

## A high-risk example

```python
from opencomplai import assess, AssessmentInput, ModelMetadata

result = assess(AssessmentInput(
    model=ModelMetadata(
        name="loan-decision-model",
        version="2.3.1",
        modality="text",
        use_case="automated credit scoring for retail lending",
        deployment_context="production",
    )
))

print(f"Risk level: {result.risk_level}")
print(f"Rules evaluated: {result.rules_evaluated}")
print(f"Rules passed: {result.rules_passed}")
print(f"Rules failed: {result.rules_failed}")
print(f"Evidence: {result.evidence_summary}")
print()
for r in result.rule_results:
    status = "PASS" if r.passed else "FAIL"
    print(f"{status} [{r.rule_id}] {r.rule_name}")
    print(f"   Rationale: {r.rationale}")
    print(f"   Reference: {r.reference}")
```

The output starts `Risk level: high`, then `Rules evaluated: 4`, `Rules passed: 2` and
`Rules failed: 2`. The two failing rules are `EU_AIA_ART6_HIGH_RISK` (the use case matches an
Annex III area, so the high-risk obligations apply) and `EU_AIA_ART6_PROFILING` (scoring
people is profiling, so the Art. 6(3) derogation cannot apply). A failed rule is a
classification, not a bug: the system is high-risk, and the next step is to find out which
obligations are still open.

## Next: the per-article gap report

`assess` gives a risk level. To see which articles are Met, Partial, Missing or Unverified
for a real system, describe it in a manifest and evaluate it. With the manifest written by
`opencomplai init` in the current folder:

```python
from pathlib import Path

from opencomplai import (
    AssessmentInput,
    ModelMetadata,
    SystemManifest,
    assess,
    evaluate_targets,
    resolve_targets,
)

manifest = SystemManifest.model_validate_json(Path("system-manifest.json").read_text())
risk = assess(AssessmentInput(model=ModelMetadata(
    name=manifest.system_id,
    version="HEAD",
    modality="text",
    use_case=manifest.intended_purpose,
    deployment_context="local",
)))
reports = evaluate_targets(
    manifest, resolve_targets(manifest), commit_ref="HEAD", risk_result=risk, repo_root=Path(".")
)
for row in reports["EU_AI_ACT"].report.articles:
    print(row.article, row.status.value)
```

It prints one line per EU AI Act article, for example `Art. 6 met`, `Art. 9 missing`. The
same report is what `opencomplai gaps` prints; an article that depends on an input you did
not pass (a code scan, an evaluator run) stays `unverified` rather than guessed. See
[`gaps`](../cli/gaps.md) for how to read the rows and
[`recommend`](../cli/recommend.md) for what to do about them.

To write the signed CI artifact instead, run `opencomplai check` from the command line. In
CI use `--scan --with-gaps`, so the artifact carries the per-article rows, see
[`check`](../cli/check.md).

## API Reference

See [SDK API Reference](api-reference.md) for full type signatures and model documentation.
