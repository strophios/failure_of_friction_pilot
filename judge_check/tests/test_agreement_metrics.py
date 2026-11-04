import pytest

from judge_check.agreement_metrics import (
    calibration,
    cohen_kappa,
    confusion,
    mean_signed_difference,
    modal_label,
    paired_values,
    percent_agreement,
    self_consistency,
    weighted_kappa,
    within_k_agreement,
)


def test_paired_values_drops_missing_and_counts_them():
    pairs, dropped = paired_values([1, None, 3, 4], [1, 2, None, 5])
    assert pairs == [(1, 1), (4, 5)]
    assert dropped == 2


def test_paired_values_rejects_length_mismatch():
    with pytest.raises(ValueError, match="length mismatch"):
        paired_values([1, 2], [1])


def test_percent_agreement_and_within_k():
    pairs = [(1, 1), (2, 3), (5, 2), (4, 4)]
    assert percent_agreement(pairs) == 0.5
    assert within_k_agreement(pairs, 1) == 0.75
    assert within_k_agreement(pairs, 0) == 0.5


def test_cohen_kappa_textbook_example():
    # 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no -> po=0.70, pe=0.50, kappa=0.40
    pairs = [("y", "y")] * 20 + [("y", "n")] * 5 + [("n", "y")] * 10 + [("n", "n")] * 15
    assert cohen_kappa(pairs) == pytest.approx(0.4)


def test_cohen_kappa_perfect_and_degenerate():
    assert cohen_kappa([("a", "a"), ("b", "b"), ("c", "c")]) == pytest.approx(1.0)
    assert cohen_kappa([("a", "a"), ("a", "a")]) is None  # chance agreement is 1
    assert cohen_kappa([]) is None


def test_weighted_kappa_quadratic_known_value():
    # Perfect agreement on an ordinal scale is 1; a constant one-step offset is penalized less than random.
    cats = (1, 2, 3, 4, 5)
    assert weighted_kappa([(1, 1), (3, 3), (5, 5), (2, 2)], cats) == pytest.approx(1.0)
    offset = [(1, 2), (2, 3), (3, 4), (4, 5), (2, 3), (3, 4)]
    swapped = [(1, 5), (5, 1), (2, 4), (4, 2), (1, 5), (5, 1)]
    assert weighted_kappa(offset, cats) > weighted_kappa(swapped, cats)


def test_weighted_kappa_rejects_unknown_labels_and_bad_weights():
    with pytest.raises(ValueError, match="outside ordered_categories"):
        weighted_kappa([(1, 9)], (1, 2, 3))
    with pytest.raises(ValueError, match="unknown weights"):
        weighted_kappa([(1, 1)], (1, 2), weights="cubic")


def test_mean_signed_difference_direction_is_judge_minus_human():
    assert mean_signed_difference([(2, 4), (3, 3)]) == pytest.approx(1.0)
    assert mean_signed_difference([(4, 2)]) == pytest.approx(-2.0)


def test_confusion_lists_disagreements_only():
    assert confusion([("a", "a"), ("a", "b"), ("a", "b"), ("c", "a")]) == {"a->b": 2, "c->a": 1}


def test_calibration_two_bins_and_brier():
    items = [(0.9, True), (0.9, True), (0.6, False), (0.5, False)]
    cal = calibration(items)
    assert cal.n == 4
    assert cal.accuracy == pytest.approx(0.5)
    assert cal.mean_confidence == pytest.approx(0.725)
    assert cal.brier == pytest.approx((0.01 + 0.01 + 0.36 + 0.25) / 4)
    labels = {b.label: b for b in cal.bins}
    assert labels["confidence <= median"].accuracy == 0.0
    assert labels["confidence > median"].accuracy == 1.0


def test_calibration_rejects_out_of_range_confidence():
    with pytest.raises(ValueError, match="outside"):
        calibration([(1.5, True)])


def test_modal_label_and_self_consistency():
    assert modal_label([3, 3, 4, None]) == 3
    assert modal_label([None, None]) is None
    runs = [[3, 3, 3], [2, 3, 3], [None, 1, 2]]
    assert self_consistency(runs) == pytest.approx((1.0 + 2 / 3 + 0.5) / 3)
    assert self_consistency([[1], [None, 2]]) is None
