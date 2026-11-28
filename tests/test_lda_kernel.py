from math import isfinite

from stringproof.capacity_discriminant.estimator import infer


def test_prior_and_shrinkage_are_calculated_for_two_classes(learning):
    *_, signals, _, model = learning
    fit = model.state
    assert fit["positive"] + fit["negative"] == model.support
    assert fit["positive"] > 0 and fit["negative"] > 0 and fit["regularizer"] > 0
    assert all(isfinite(value) for value in fit["axis"])
    assert all(0 <= infer(fit, row) <= 1 for row in signals[-10:])
