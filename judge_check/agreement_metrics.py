# pattern: Functional Core
"""Agreement, calibration, and bias statistics for judge-vs-human codes.

Everything here takes plain Python sequences and returns plain numbers or
dicts; nothing reads a file or a log. Implemented by hand rather than via
scikit-learn so the arithmetic is visible and the dependency list stays
short — these are small, well-defined formulas and n is ten.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from statistics import mean, median
from typing import Hashable, Sequence

Label = Hashable
Pair = tuple[Label, Label]  # (human, judge)


def paired_values(human: Sequence[Label | None], judge: Sequence[Label | None]) -> tuple[list[Pair], int]:
    """Zip two label sequences, dropping positions where either is None.

    Returns the usable pairs and the count dropped, so the report can say how
    many comparisons each statistic rests on.
    """
    if len(human) != len(judge):
        raise ValueError(f"length mismatch: {len(human)} human vs {len(judge)} judge labels")
    pairs = [(h, j) for h, j in zip(human, judge) if h is not None and j is not None]
    return pairs, len(human) - len(pairs)


def percent_agreement(pairs: Sequence[Pair]) -> float | None:
    if not pairs:
        return None
    return sum(1 for h, j in pairs if h == j) / len(pairs)


def within_k_agreement(pairs: Sequence[Pair], k: int) -> float | None:
    """Share of numeric pairs within ``k`` of each other (exact when k=0)."""
    if k < 0:
        raise ValueError("k must be non-negative")
    if not pairs:
        return None
    return sum(1 for h, j in pairs if abs(int(h) - int(j)) <= k) / len(pairs)  # type: ignore[call-overload]


def cohen_kappa(pairs: Sequence[Pair]) -> float | None:
    """Unweighted Cohen's kappa over whatever categories appear in the pairs.

    Returns None when chance agreement is 1 (both coders used a single
    category), where kappa is undefined — not 0, which would misreport a
    degenerate case as "no better than chance".
    """
    if not pairs:
        return None
    n = len(pairs)
    po = percent_agreement(pairs) or 0.0
    human_counts = Counter(h for h, _ in pairs)
    judge_counts = Counter(j for _, j in pairs)
    categories = set(human_counts) | set(judge_counts)
    pe = sum(human_counts[c] / n * judge_counts[c] / n for c in categories)
    if pe >= 1.0:
        return None
    return (po - pe) / (1.0 - pe)


def weighted_kappa(pairs: Sequence[Pair], ordered_categories: Sequence[Label], weights: str = "quadratic") -> float | None:
    """Weighted kappa for ordinal labels (Cohen 1968), quadratic or linear weights."""
    if weights not in {"quadratic", "linear"}:
        raise ValueError(f"unknown weights {weights!r}; use 'quadratic' or 'linear'")
    if not pairs:
        return None
    index = {c: i for i, c in enumerate(ordered_categories)}
    unknown = [p for p in pairs if p[0] not in index or p[1] not in index]
    if unknown:
        raise ValueError(f"labels outside ordered_categories: {unknown[:3]}")
    k = len(ordered_categories)
    if k < 2:
        return None
    n = len(pairs)
    observed = [[0.0] * k for _ in range(k)]
    for h, j in pairs:
        observed[index[h]][index[j]] += 1.0 / n
    row = [sum(observed[i]) for i in range(k)]
    col = [sum(observed[i][j] for i in range(k)) for j in range(k)]

    def w(i: int, j: int) -> float:
        d = abs(i - j) / (k - 1)
        return d * d if weights == "quadratic" else d

    disagreement_obs = sum(w(i, j) * observed[i][j] for i in range(k) for j in range(k))
    disagreement_exp = sum(w(i, j) * row[i] * col[j] for i in range(k) for j in range(k))
    if disagreement_exp == 0.0:
        return None
    return 1.0 - disagreement_obs / disagreement_exp


def mean_signed_difference(pairs: Sequence[Pair]) -> float | None:
    """Mean of (judge − human) for numeric labels: the direction of bias."""
    if not pairs:
        return None
    return mean(int(j) - int(h) for h, j in pairs)  # type: ignore[call-overload]


def confusion(pairs: Sequence[Pair]) -> dict[str, int]:
    """Counts of ``"human->judge"`` transitions, disagreements only, most common first."""
    counts = Counter(f"{h}->{j}" for h, j in pairs if h != j)
    return dict(counts.most_common())


@dataclass(frozen=True)
class CalibrationBin:
    label: str
    n: int
    mean_confidence: float
    accuracy: float


@dataclass(frozen=True)
class Calibration:
    n: int
    mean_confidence: float
    accuracy: float
    brier: float
    bins: tuple[CalibrationBin, ...]


def calibration(items: Sequence[tuple[float, bool]]) -> Calibration | None:
    """Confidence against correctness: overall gap, Brier score, and a two-bin split.

    ``items`` are (stated confidence in [0,1], judge agreed with human). Two
    bins at the median confidence are all n=10 supports; the report says so.
    """
    if not items:
        return None
    for conf, _ in items:
        if not 0.0 <= conf <= 1.0:
            raise ValueError(f"confidence {conf} outside [0, 1]")
    confs = [c for c, _ in items]
    corrects = [1.0 if ok else 0.0 for _, ok in items]
    split = median(confs)
    low = [(c, ok) for c, ok in items if c <= split]
    high = [(c, ok) for c, ok in items if c > split]
    bins = []
    for label, group in (("confidence <= median", low), ("confidence > median", high)):
        if group:
            bins.append(CalibrationBin(label, len(group), mean(c for c, _ in group), mean(1.0 if ok else 0.0 for _, ok in group)))
    return Calibration(
        n=len(items),
        mean_confidence=mean(confs),
        accuracy=mean(corrects),
        brier=mean((c - ok) ** 2 for c, ok in zip(confs, corrects)),
        bins=tuple(bins),
    )


def modal_label(labels: Sequence[Label | None]) -> Label | None:
    """Most common non-None label across repeated judge runs; ties go to the first seen."""
    present = [x for x in labels if x is not None]
    if not present:
        return None
    return Counter(present).most_common(1)[0][0]


def self_consistency(runs: Sequence[Sequence[Label | None]]) -> float | None:
    """Mean share of runs agreeing with the modal label, per item, across items.

    ``runs[item]`` is that item's label from each epoch. A judge that cannot
    agree with itself cannot be checked against a human, so this is reported
    beside the human agreement.
    """
    shares = []
    for labels in runs:
        present = [x for x in labels if x is not None]
        if len(present) < 2:
            continue
        mode = modal_label(present)
        shares.append(sum(1 for x in present if x == mode) / len(present))
    return mean(shares) if shares else None
