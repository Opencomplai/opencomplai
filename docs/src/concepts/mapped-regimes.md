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

Every row carries `confidence: "low"` and `needs_founder_review: true`, plus a `source`. The identifiers
(chapter and article ranges, EBA guideline numbers) were written from general knowledge and have not been checked
against the primary texts; confirm them before relying on a row. A row that cannot be defended is left out rather
than guessed.

## Rows

| EU AI Act article | DORA | EBA |
|---|---|---|
| Art. 9 | Chapter II (ICT risk management) | |
| Art. 10 | | EBA/GL/2020/06 (loan origination and monitoring) |
| Art. 12 | Chapter III (ICT-related incident management) | |
| Art. 15 | Chapter IV (resilience testing) | |
| Art. 17 | Chapter II (ICT risk management) | |
| Art. 25 | Chapter V (ICT third-party risk) | EBA/GL/2019/02 (outsourcing arrangements) |

## Not covered

- Art. 47 and Art. 48: no counterpart identified.
- Art. 15 and EBA: the guideline on ICT and security risk management (EBA/GL/2019/04) lost its sections 3.1-3.7
  when EBA/GL/2025/02 took effect, because DORA now covers them, so the DORA column is the only counterpart.
- Post-market monitoring and serious-incident reporting (Arts 72/73): in the control catalog, but no DORA
  incident-reporting row is mapped to them yet; DORA Chapter III is a likely counterpart, pending review.

The data lives in `mapped_regimes.json`, separate from `framework_crosswalk.json`. This page is not legal advice.
