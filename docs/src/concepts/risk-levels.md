# Risk levels

Opencomplai reports one of four EU AI Act-aligned risk levels for every assessed system.

## The four levels

| Level | `RiskLevel` enum | EU AI Act basis | `ScanResult` from `check` |
|---|---|---|---|
| Unacceptable | `UNACCEPTABLE` | Chapter II (Art. 5) — prohibited practices | `policy_block` (exit `3`) |
| High | `HIGH` | Chapter III (Art. 6 + Annex III) — high-risk systems | `control_fail` (exit `1`) until an [acceptance record](high-risk-acceptance.md) covers it |
| Limited | `LIMITED` | Art. 50 — transparency obligations | `pass`; Art. 50 shows in the gap report |
| Minimal | `MINIMAL` | All other AI systems | `pass` |

## Level definitions

### Unacceptable

AI practices that are prohibited outright under the EU AI Act. Examples include real-time remote biometric identification in public spaces, social scoring of natural persons, and systems that exploit psychological vulnerabilities. Regulation (EU) 2026/1744 adds two prohibitions, Art. 5(1)(ba) (non-consensual intimate or sexual imagery of an identifiable person) and Art. 5(1)(bb) (child sexual abuse material), which apply from 2 December 2026. `opencomplai check` will return exit code `3` (`POLICY_BLOCK`) if a system is classified as unacceptable risk.

### High

Systems listed in **Annex III** of the EU AI Act, such as AI used in:

- Critical infrastructure (energy, water, transport)
- Educational and vocational training
- Employment and worker management
- Essential private and public services (credit scoring, social benefits)
- Law enforcement
- Migration, asylum, and border control
- Administration of justice

High-risk systems must meet the requirements in Chapter III, Section 2 (risk management, data governance, technical documentation, record-keeping, transparency to deployers, human oversight, accuracy, robustness and cybersecurity).

### Limited

Systems subject to transparency obligations under Art. 50 — e.g., chatbots that must disclose they are AI, providers of generative systems that must mark synthetic output machine-readably (Art. 50(2), applying from 2 August 2026, with until 2 December 2026 for generative systems already on the market before that date under Art. 111(4)) and deployers that must disclose deepfakes (Art. 50(4)); paragraph and actor are flagged for founder review.

### Minimal

All other AI systems. The Act sets no risk-based obligations for them; AI literacy (Art. 4) still applies to every provider and deployer.

## How the rule engine assigns risk

`check` classifies from the manifest's `intended_purpose` alone, with four deterministic rules (see
[Control codes](control-codes.md) for what each one matches):

| Rule fails | Level |
|---|---|
| `EU_AIA_ART5_UNACCEPTABLE` | `unacceptable` |
| `EU_AIA_ART6_HIGH_RISK`, `EU_AIA_ART6_PROFILING` or `EU_AIA_ART25_MODIFICATION_TRAP` | `high` |
| none | `minimal` |

The four rules never return `limited`; Art. 50 transparency duties show up as a row of the gap report
instead (run `opencomplai gaps`).

Two inputs can raise the result without a rule failing. A `checker_session` whose `verdict` is
`high_risk_ai_system` or `prohibited_practice` fails `check` with `EU_AIA_ART6_HIGH_RISK` or
`EU_AIA_ART5_UNACCEPTABLE`, and `--change-context model_retrain|purpose_change|capability_extension` trips
the Article 25 trap.

`high_risk_presumption` does **not** change the level or the result of `check`. It is the provider saying
"treat this as high-risk": it makes the Annex IV dossier demand the high-risk sections and marks the system
high-risk for the FRIA. A system whose `intended_purpose` matches nothing still passes `check` with
`high_risk_presumption: true`.

## Python enum reference

```python
from opencomplai_core.models import RiskLevel

RiskLevel.UNACCEPTABLE  # "unacceptable"
RiskLevel.HIGH          # "high"
RiskLevel.LIMITED       # "limited"
RiskLevel.MINIMAL       # "minimal"
```
