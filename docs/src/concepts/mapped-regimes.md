# Mapped-only regimes (DORA and EBA)

`opencomplai gaps --map-to DORA|EBA` adds one column per regime to the EU AI Act gap table, and a
`mapped_regimes` block to the JSON output. Each cell is a **citation**: the DORA chapter or EBA guideline
that covers similar subject matter to that EU AI Act article.

## What "mapped only" means

- It is a pointer, not a verdict. No Met, Partial, Missing or Unverified status is computed for DORA or EBA, and
  the statuses of the EU AI Act rows are identical with and without `--map-to`.
- The `--map-to` columns are citations only. DORA and EBA each have their own pack, evaluated as a target:
  see [DORA](../frameworks/dora.md) and [EBA](../frameworks/eba.md). No probe, evaluator or control is attached
  to the mapped rows on this page.
- Without `--map-to` the output is byte-identical to before.

## The review flag

Every row carries `confidence: "low"` and `needs_founder_review: true`, plus a `source`. The DORA
chapter and article ranges were checked against the Regulation on 22 December 2026, and the match is by topic only. The
EBA guideline numbers for Art. 10 and Art. 25 were written from general knowledge; confirm them before relying on a row. A row that cannot be defended is left out rather
than guessed.

## Rows

| EU AI Act article | DORA | EBA |
|---|---|---|
| Art. 9 | Chapter II (ICT risk management) | |
| Art. 10 | | EBA/GL/2020/06 (loan origination and monitoring) |
| Art. 12 | Art. 10 (detection of anomalous activities) | |
| Art. 15 | Chapter IV (resilience testing); Arts 7 and 9-12 (protection, detection, response, recovery and backup) | EBA/GL/2020/06, Sections 4.3.3 and 4.3.4 (credit models only) |
| Art. 17 | Chapter II (ICT risk management) | |
| Art. 25 | Chapter V (ICT third-party risk) | EBA/GL/2019/02 (outsourcing arrangements) |
| Art. 73 | Chapter III (ICT-related incident management and reporting) | |

## Not covered

- Art. 47 and Art. 48: no counterpart identified.
- Art. 15 and EBA, beyond credit models: the guideline on ICT and security risk management (EBA/GL/2019/04) lost its sections 3.1-3.7
  when EBA/GL/2025/02 took effect, because DORA now covers them, so the DORA column is the general counterpart.
- Post-market monitoring (Art. 72): no DORA or EBA row is mapped.

The data lives in `mapped_regimes.json`, separate from `framework_crosswalk.json`. This page is not legal advice.
