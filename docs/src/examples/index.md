# Examples

Working code examples for Opencomplai CLI and Python SDK.

## [Basic Usage](basic-usage.md)

Common workflows:

- CLI: check a minimal-risk system
- CLI: check a high-risk system, then get the gap list with `gaps` and `recommend`
- CLI: JSON output for scripting
- CLI: validate a manifest
- Python SDK: programmatic assessment
- Python SDK: profiling with `answers`
- GitHub Actions compliance gate (the Action, or the plain CLI)
- Docker Compose service-backed check

## [Advanced Patterns](advanced-patterns.md)

Production-ready patterns:

- Batch assessment across multiple systems
- Programmatic CI gate (Python)
- Using `answers` for rule customisation
- Working with `ScanStatusArtifact` in CI
- Service-backed mode with custom gateway URL
- Air-gap check

## [Integrations](integrations.md)

Integrate with CI/CD and tooling:

- GitHub Actions compliance gate
- GitLab CI compliance gate
- Pre-commit hook (quick scan and full gate)
- Python unit tests with `assess`
- Docker Compose + CLI one-command check
- Makefile integration

---

## Quick example

```python
from opencomplai import assess, AssessmentInput, ModelMetadata

result = assess(AssessmentInput(
    model=ModelMetadata(
        name="my-model",
        version="1.0.0",
        modality="text",
        use_case="customer support chatbot",
        deployment_context="production",
    )
))

print(result.risk_level)       # "minimal"
print(result.rules_passed)     # 4
```

The SDK runs the rule engine on the text you give it. For a gap list, a code scan or
a signed artifact, use the CLI: see the [Quick Start](../getting-started/quick-start.md).
