from math import exp, fsum, log
from statistics import mean

from .linear_math import dot, solve


def _coordinates(signal):
    thermal, warm, age, load = signal.normalized
    return thermal, warm, age, load, min(thermal, warm)


def train(rows):
    strata = {0: [], 1: []}
    for entry in rows:
        strata[int(entry.y)].append(_coordinates(entry.signal))
    means = {k: tuple(mean(column) for column in zip(*xs)) for k, xs in strata.items()}
    deviations = [
        [p - m for p, m in zip(point, means[k])]
        for k, xs in strata.items()
        for point in xs
    ]
    basis = list(zip(*deviations))
    dof = max(1, len(deviations) - 2)
    covariance = [
        [fsum(a * b for a, b in zip(x, y)) / dof for y in basis] for x in basis
    ]
    average_var = max(0.08, mean(covariance[i][i] for i in range(len(basis))))
    for i, row in enumerate(covariance):
        for j, value in enumerate(row):
            covariance[i][j] = value * 0.74 + (0.26 * average_var if i == j else 0.0)
    difference = tuple(x - y for x, y in zip(means[1], means[0]))
    discriminant = solve(covariance, difference)
    prior_odds = log((len(strata[1]) + 0.5) / (len(strata[0]) + 0.5))
    center = tuple((a + b) / 2 for a, b in zip(means[1], means[0]))
    return {
        "axis": discriminant,
        "intercept": prior_odds - dot(center, discriminant),
        "positive": len(strata[1]),
        "negative": len(strata[0]),
        "regularizer": 0.26 * average_var,
        "normal_centroid": means[0],
        "reserve_loss_centroid": means[1],
    }


def infer(state, signal):
    odds = max(
        -45.0, min(45.0, state["intercept"] + dot(state["axis"], _coordinates(signal)))
    )
    return 1 / (1 + exp(-odds))


def explain(state):
    return state
