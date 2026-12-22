"""Four measurement evaluators behind the NIST AI RMF pack (deterministic, no I/O).

Validity (MEASURE 2.5), drift (MEASURE 2.4), field performance (MEASURE 4.3) and
representativeness (MAP 2.3). They are the project's own checks, not a NIST method.
The default limits are widely used conventions; `threshold_overrides` replaces them
and `findings` prints each limit next to the measured value.

Nothing is invented: an input that was not given skips the evaluator with a reason
that ends in `_not_supplied`, and the gap report then leaves the row alone
(`gap_report._evaluator_status`). Any other skip reason reads Unverified. What was not
measured is stated once, in `EvaluatorResult.metrics`.

Whoever gives none of the inputs made for an evaluator (`_opt_in`) cannot start to fail
through it: its result is `advisory`, warns at most, and takes a row to Unverified at worst.
See docs/adr/ADR-nist-ai-rmf-native-evaluators.md.
"""

from __future__ import annotations

from collections import Counter
from math import isfinite, log

from opencomplai_core.evaluators._hashing import evaluator_evidence_hash
from opencomplai_core.evaluators.base import BaseEvaluator
from opencomplai_core.models import (
    EvalSampleSet,
    EvaluatorCategory,
    EvaluatorOutcome,
    EvaluatorResult,
)

# Skip reasons for numbers a cut-off between 0 and 1 cannot read.
SCORES_UNREADABLE = "scores_outside_0_1"
LABELS_UNREADABLE = "labels_not_two_valued"
RATES_UNREADABLE = "labels_outside_0_1"
NOT_A_NUMBER = "values_not_finite"
ONE_BIN = "scores_in_one_drift_bin"

# Up to this share of numbers that do not fit are odd values; more are another kind
# of data. Class ids 0, 1 and 2 have a third.
_FEW = 0.25

ASSUMED_CUT_OFF = "the set gives no positive_cut_off, so 0.5 was assumed"

# threshold_overrides key -> default. The two floors have none, and without one the
# validity evaluator is skipped: `validity_min` is the caller's own and can fail;
# `validity_declared` is the manifest's accuracy, filled by the CLI, and only warns.
DEFAULT_LIMITS: dict[str, float] = {
    "positive_cut_off": 0.5,  # a score at or above it is the positive class
    "validity_min_samples": 30,
    "validity_slack": 0.05,
    "validity_min_slice": 30,
    "drift_warn": 0.10,
    "drift_max": 0.25,
    "drift_min_scores": 100,
    "field_performance_min_samples": 30,
    "field_performance_slack": 0.02,
    "representativeness_warn": 0.10,
    "representativeness_max": 0.20,
    "representativeness_min_group": 30,
}

_DRIFT_BINS = 10
_DRIFT_SMOOTHING = 0.5  # added to every bin count, so an empty bin has a finite term


def _limit(sample_set: EvalSampleSet, key: str) -> float:
    return sample_set.threshold_overrides.get(key, DEFAULT_LIMITS[key])


def plain(reason: str) -> str:
    """A skip reason as the words `EvaluatorResult.metrics` gives to a reader."""
    return {
        SCORES_UNREADABLE: "the scores are not between 0 and 1",
        LABELS_UNREADABLE: "the labels do not have two values such as 0 and 1",
        RATES_UNREADABLE: "the labels are not between 0 and 1",
        NOT_A_NUMBER: "a score or label is missing (NaN) or infinite",
        ONE_BIN: "all scores fall in one bin of width 0.1, where a shift is not seen",
    }.get(reason, reason.replace("_", " "))


def _snapped(v: float) -> float:
    """`v`, with a 32-bit 1.0000001 or -1.0000001 read as 1 or -1. Nothing else is
    rounded: 0.0004 is a score, not the decision 0."""
    return float(round(v)) if abs(abs(v) - 1.0) < 1e-6 else v


def _counts(values: list[float]) -> Counter[float]:
    """The finite numbers in `values`."""
    return Counter(_snapped(v) for v in values if isfinite(v))


def _undecided(seen: Counter[float]) -> int:
    """How many numbers are not one of two decisions: 0 and 1, -1 and 1, or any two
    values with one at or below 0 and the other at or above 1. Every cut-off above 0
    and up to 1 reads those the same way."""
    low = max((n for v, n in seen.items() if v <= 0.0), default=0)
    high = max((n for v, n in seen.items() if v >= 1.0), default=0)
    one_sided = max(seen[-1.0], seen[0.0], seen[1.0])
    return seen.total() - (low + high if low and high else one_sided)


def _outside(seen: Counter[float]) -> int:
    return sum(n for v, n in seen.items() if not 0.0 <= v <= 1.0)


def _reading(
    values: list[float], odd: int, reason: str, name: str
) -> tuple[str | None, str | None]:
    """(reason to skip, why a pass does not count) for values of which `odd` numbers
    do not fit.

    The kind of data decides, not one value. Percentages, logits and class ids fall on
    one side of a cut-off, which would fail a good model or pass one that is always
    wrong. A few odd values among good ones are still measured, so that a failure
    stays a failure, and a pass does not count."""
    numbers = sum(map(isfinite, values))
    if not numbers or odd > _FEW * numbers:
        return reason, plain(reason)
    odd += len(values) - numbers
    if not odd:
        return None, None
    return None, f"{odd} of {len(values)} {name} cannot be read"


def read_scores(
    scores: list[float], *, decisions: bool = True
) -> tuple[str | None, str | None]:
    """`_reading` of scores from 0 to 1 or, unless told otherwise, of decisions."""
    seen = _counts(scores)
    odd = min(_outside(seen), _undecided(seen)) if decisions else _outside(seen)
    return _reading(scores, odd, SCORES_UNREADABLE, "scores")


def read_labels(labels: list[float]) -> tuple[str | None, str | None]:
    """`_reading` of labels that mean yes or no."""
    return _reading(labels, _undecided(_counts(labels)), LABELS_UNREADABLE, "labels")


def read_rates(labels: list[float]) -> tuple[str | None, str | None]:
    """`_reading` of labels that are averaged, so they must lie between 0 and 1."""
    return _reading(labels, _outside(_counts(labels)), RATES_UNREADABLE, "labels")


def unsigned(values: list[float]) -> list[float]:
    """`values` with -1 as 0 when they are decisions of -1 and 1."""
    seen = _counts(values)
    others = seen.total() - seen[-1.0] - seen[1.0]
    if others > _FEW * seen.total() or others >= seen[-1.0]:
        return values
    return [0.0 if isfinite(v) and _snapped(v) == -1.0 else v for v in values]


def worst_reading(
    *readings: tuple[str | None, str | None],
) -> tuple[str | None, str | None]:
    """The first reading with a reason to skip, else the first with odd values."""
    return max(readings, key=lambda r: (r[0] is not None, r[1] is not None))


def cut_off_for(
    sample_set: EvalSampleSet, scores: list[float]
) -> tuple[float, str | None]:
    """The cut-off, and why a result at it is no measurement (None when it is one).

    At a cut-off nobody stated, a model that decides at another score can look fair,
    accurate or stable when it is not. Decisions need none."""
    stated = "positive_cut_off" in sample_set.threshold_overrides
    assumed = None if stated or not _undecided(_counts(scores)) else ASSUMED_CUT_OFF
    return _limit(sample_set, "positive_cut_off"), assumed


def _hits(predictions: list[float], labels: list[float], cut_off: float) -> list[bool]:
    return [
        (p >= cut_off) == (y >= 0.5) for p, y in zip(predictions, labels, strict=True)
    ]


def _rate(hits: list[bool]) -> float:
    return round(sum(hits) / len(hits), 6)


class _MeasuredEvaluator(BaseEvaluator):
    """Identity as class attributes, plus the result builder the four share."""

    _id: str
    _category: EvaluatorCategory
    _reference: str
    _metric: str
    # The sample-set field or override that asks for this evaluator.
    _opt_in: str

    def _advisory(self, sample_set: EvalSampleSet) -> bool:
        return not (
            self._opt_in in sample_set.threshold_overrides
            or getattr(sample_set, self._opt_in, None)
        )

    @property
    def evaluator_id(self) -> str:
        return self._id

    @property
    def category(self) -> EvaluatorCategory:
        return self._category

    @property
    def reference(self) -> str:
        return self._reference

    def _result(
        self,
        sample_set: EvalSampleSet,
        outcome: EvaluatorOutcome,
        *,
        score: float = 1.0,
        threshold: float = 0.0,
        count: int = 0,
        findings: list[str] | None = None,
        skip_reason: str | None = None,
        not_measured: str | None = None,
    ) -> EvaluatorResult:
        advisory = self._advisory(sample_set)
        if advisory and outcome is EvaluatorOutcome.FAIL:
            outcome = EvaluatorOutcome.WARN
        result = EvaluatorResult(
            evaluator_id=self._id,
            category=self._category,
            outcome=outcome,
            score=round(max(0.0, min(1.0, score)), 6),
            threshold=round(threshold, 6),
            metric_name=self._metric,
            sample_count=count,
            skip_reason=skip_reason,
            findings=findings or [],
            reference=self._reference,
            evidence_hash="",
            # An input nobody gave is nothing that could not be measured.
            metrics=(
                {}
                if (skip_reason or "").endswith("_not_supplied")
                else {self._metric: not_measured}
            ),
            advisory=advisory,
        )
        result.evidence_hash = evaluator_evidence_hash(
            self._id, sample_set.eval_set_id, result
        )
        return result

    def _skipped(self, sample_set: EvalSampleSet, reason: str) -> EvaluatorResult:
        return self._result(
            sample_set,
            EvaluatorOutcome.SKIPPED,
            skip_reason=reason,
            not_measured=plain(reason),
        )


class ValidityEvaluator(_MeasuredEvaluator):
    """Accuracy against a floor, overall and per declared condition.

    Below `validity_min` it fails. Below `validity_declared` it warns at most: that is
    the accuracy the manifest states for the system, not a limit set for this run.
    Nobody asked for that comparison, so it is skipped at a cut-off nobody stated.
    """

    _id = "EVAL_VALIDITY_V1"
    _category = EvaluatorCategory.VALIDITY
    _reference = "NIST AI RMF MEASURE 2.5"
    _metric = "accuracy"
    _opt_in = "validity_min"

    def evaluate(self, sample_set: EvalSampleSet) -> EvaluatorResult:
        if not sample_set.predictions or not sample_set.labels:
            return self._skipped(sample_set, "labels_not_supplied")
        overrides = sample_set.threshold_overrides
        floor = overrides.get("validity_min", overrides.get("validity_declared"))
        if floor is None:
            return self._skipped(sample_set, "validity_min_not_supplied")
        if sample_set.task_type != "binary_classification":
            return self._skipped(
                sample_set, f"unsupported_task_type:{sample_set.task_type}"
            )
        min_samples = _limit(sample_set, "validity_min_samples")
        if len(sample_set.predictions) < min_samples:
            return self._skipped(sample_set, f"fewer_than_{min_samples:g}_samples")
        unreadable, odd = worst_reading(
            read_scores(sample_set.predictions), read_labels(sample_set.labels)
        )
        if unreadable:
            return self._skipped(sample_set, unreadable)
        cut_off, assumed = cut_off_for(sample_set, sample_set.predictions)
        if assumed and self._advisory(sample_set):
            return self._skipped(sample_set, "positive_cut_off_not_supplied")

        hits = _hits(sample_set.predictions, sample_set.labels, cut_off)
        accuracy = _rate(hits)
        slack = _limit(sample_set, "validity_slack")
        min_slice = _limit(sample_set, "validity_min_slice")
        findings = [
            f"accuracy={accuracy}:floor={floor}:cut_off={cut_off}:slice_slack={slack}"
        ]
        if self._advisory(sample_set):
            findings.append("floor_from_manifest_accuracy")
        weak_slice = False
        # A condition that is not checked keeps a pass from counting.
        unchecked = [i for i in sample_set.ignored_inputs if i.startswith("conditions")]
        for name, labels in sorted(sample_set.conditions.items()):
            slices: dict[str, list[bool]] = {}
            for label, hit in zip(labels, hits, strict=True):
                slices.setdefault(label, []).append(hit)
            for label, members in sorted(slices.items()):
                where = f"{name}:{label}:n={len(members)}"
                if len(members) < min_slice:
                    findings.append(f"slice_too_small:{where}:min={min_slice:g}")
                    unchecked.append(
                        f"{name}={label} (fewer than {min_slice:g} samples)"
                    )
                    continue
                rate = _rate(members)
                weak = rate < round(floor - slack, 6)
                weak_slice = weak_slice or weak
                findings.append(
                    f"{'slice_below_floor' if weak else 'slice'}:{where}:accuracy={rate}"
                )
        if accuracy < floor:
            outcome = EvaluatorOutcome.FAIL
        elif weak_slice:
            outcome = EvaluatorOutcome.WARN
        else:
            outcome = EvaluatorOutcome.PASS
        return self._result(
            sample_set,
            outcome,
            score=accuracy,
            threshold=floor,
            count=len(hits),
            findings=findings,
            not_measured=odd
            or assumed
            or (f"not checked for {', '.join(unchecked)}" if unchecked else None),
        )


def _psi(reference: list[float], current: list[float]) -> float:
    """Population stability index over ten equal-width bins of [0, 1]."""

    def shares(scores: list[float]) -> list[float]:
        counts = Counter(min(int(s * _DRIFT_BINS), _DRIFT_BINS - 1) for s in scores)
        total = len(scores) + _DRIFT_SMOOTHING * _DRIFT_BINS
        return [(counts[b] + _DRIFT_SMOOTHING) / total for b in range(_DRIFT_BINS)]

    pairs = zip(shares(reference), shares(current), strict=True)
    return round(sum((c - r) * log(c / r) for r, c in pairs), 6)


class DriftEvaluator(_MeasuredEvaluator):
    """Production scores against the reference window."""

    _id = "EVAL_DRIFT_V1"
    _category = EvaluatorCategory.DRIFT
    _reference = "NIST AI RMF MEASURE 2.4"
    _metric = "population_stability_index_complement"
    _opt_in = "production_predictions"

    def evaluate(self, sample_set: EvalSampleSet) -> EvaluatorResult:
        reference, current = sample_set.predictions, sample_set.production_predictions
        if not current:
            return self._skipped(sample_set, "production_predictions_not_supplied")
        if not reference:
            return self._skipped(sample_set, "predictions_not_supplied")
        unreadable, odd = worst_reading(
            *(read_scores(w, decisions=False) for w in (reference, current))
        )
        reference, current = (
            [min(max(s, 0.0), 1.0) for s in window if isfinite(s)]
            for window in (reference, current)
        )
        min_scores = _limit(sample_set, "drift_min_scores")
        if min(len(reference), len(current)) < min_scores:
            return self._skipped(sample_set, f"fewer_than_{min_scores:g}_scores")
        if unreadable:
            return self._skipped(sample_set, unreadable)
        if (
            len(
                {
                    min(int(s * _DRIFT_BINS), _DRIFT_BINS - 1)
                    for s in reference + current
                }
            )
            == 1
        ):
            return self._skipped(sample_set, ONE_BIN)

        psi = _psi(reference, current)
        warn = _limit(sample_set, "drift_warn")
        worst = _limit(sample_set, "drift_max")
        if psi > worst:
            outcome = EvaluatorOutcome.FAIL
        elif psi >= warn:
            outcome = EvaluatorOutcome.WARN
        else:
            outcome = EvaluatorOutcome.PASS
        return self._result(
            sample_set,
            outcome,
            score=1.0 - psi,
            threshold=1.0 - worst,
            count=len(current),
            findings=[
                f"population_stability_index={psi}:warn={warn}:max={worst}",
                f"reference_scores={len(reference)}",
                f"production_scores={len(current)}",
            ],
            not_measured=odd,
        )


class FieldPerformanceEvaluator(_MeasuredEvaluator):
    """Accuracy in the field against the reference accuracy.

    Never fails: the subcategory asks that a change be identified, not that there
    be none. A decline beyond the slack is a warning.
    """

    _id = "EVAL_FIELD_PERFORMANCE_V1"
    _category = EvaluatorCategory.FIELD_PERFORMANCE
    _reference = "NIST AI RMF MEASURE 4.3"
    _metric = "accuracy_decline_complement"
    _opt_in = "production_labels"

    def evaluate(self, sample_set: EvalSampleSet) -> EvaluatorResult:
        if not sample_set.production_labels:
            return self._skipped(sample_set, "production_labels_not_supplied")
        if not sample_set.predictions or not sample_set.labels:
            return self._skipped(sample_set, "labels_not_supplied")
        if sample_set.task_type != "binary_classification":
            return self._skipped(
                sample_set, f"unsupported_task_type:{sample_set.task_type}"
            )
        min_samples = _limit(sample_set, "field_performance_min_samples")
        if (
            min(len(sample_set.predictions), len(sample_set.production_predictions))
            < min_samples
        ):
            return self._skipped(sample_set, f"fewer_than_{min_samples:g}_samples")
        windows = (sample_set.predictions, sample_set.production_predictions)
        outcomes = (sample_set.labels, sample_set.production_labels)
        unreadable, odd = worst_reading(
            *map(read_scores, windows), *map(read_labels, outcomes)
        )
        if unreadable:
            return self._skipped(sample_set, unreadable)

        cut_off, assumed = cut_off_for(sample_set, [*windows[0], *windows[1]])
        before = _rate(_hits(sample_set.predictions, sample_set.labels, cut_off))
        after = _rate(
            _hits(
                sample_set.production_predictions,
                sample_set.production_labels,
                cut_off,
            )
        )
        slack = _limit(sample_set, "field_performance_slack")
        decline = round(before - after, 6)
        return self._result(
            sample_set,
            EvaluatorOutcome.WARN if decline > slack else EvaluatorOutcome.PASS,
            score=1.0 - max(0.0, decline),
            threshold=1.0 - slack,
            count=len(sample_set.production_labels),
            findings=[
                f"accuracy_delta={round(after - before, 6)}:slack={slack}:"
                f"cut_off={cut_off}",
                f"reference_accuracy={before}",
                f"field_accuracy={after}",
            ],
            not_measured=odd or assumed,
        )


class RepresentativenessEvaluator(_MeasuredEvaluator):
    """Group shares of the sample against the declared population."""

    _id = "EVAL_REPRESENTATIVENESS_V1"
    _category = EvaluatorCategory.REPRESENTATIVENESS
    _reference = "NIST AI RMF MAP 2.3"
    _metric = "total_variation_distance_complement"
    _opt_in = "reference_distribution"

    def evaluate(self, sample_set: EvalSampleSet) -> EvaluatorResult:
        declared = sample_set.reference_distribution
        if not declared:
            return self._skipped(sample_set, "reference_distribution_not_supplied")
        grouped = [
            (name, labels)
            for lists in (sample_set.conditions, sample_set.protected_attributes)
            for name, labels in sorted(lists.items())
            if labels
        ]
        if not grouped:
            return self._skipped(sample_set, "groups_not_supplied")
        # The declared names pick the list they describe; more than one is a guess.
        if len(grouped) > 1:
            grouped = [g for g in grouped if set(declared) & set(g[1])]
        if len(grouped) != 1:
            return self._skipped(sample_set, "reference_distribution_matches_no_list")

        name, labels = grouped[0]
        counts, n = Counter(labels), len(labels)
        distance = round(
            sum(
                abs(counts[g] / n - declared.get(g, 0.0))
                for g in sorted({*counts, *declared})
            )
            / 2,
            6,
        )
        warn = _limit(sample_set, "representativeness_warn")
        worst = _limit(sample_set, "representativeness_max")
        min_group = _limit(sample_set, "representativeness_min_group")
        findings = [f"total_variation_distance={distance}:warn={warn}:max={worst}"]
        for group, share in sorted(declared.items()):
            if counts[group] < min_group:
                state = "group_too_small" if counts[group] else "group_absent"
            else:
                state = "group"
            findings.append(
                f"{state}:{name}:{group}:n={counts[group]}:min={min_group:g}:"
                f"share={round(counts[group] / n, 6)}:declared={share}"
            )
        if distance > worst or not all(counts[g] for g in declared):
            outcome = EvaluatorOutcome.FAIL
        elif distance > warn or any(counts[g] < min_group for g in declared):
            outcome = EvaluatorOutcome.WARN
        else:
            outcome = EvaluatorOutcome.PASS
        return self._result(
            sample_set,
            outcome,
            score=1.0 - distance,
            threshold=1.0 - worst,
            count=n,
            findings=findings,
        )
