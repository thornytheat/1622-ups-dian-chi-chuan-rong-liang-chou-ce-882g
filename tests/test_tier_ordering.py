from stringproof.bank_validation.ordering import (
    TierCase,
    adopt_methods,
    ahead_share,
    build_tier_order,
    choose_methods,
    queue_key,
    tier_pairs,
)
from stringproof.bank_validation.service import backcheck
from stringproof.redundancy_window.contracts import Request
from stringproof.redundancy_window.service import order_requests
from stringproof.settings import DEFAULT_DAY


def case(case_id, cohort, *, tier=None, key=None, priority=1.0, slot=10, status="candidate"):
    return Request(
        case_id,
        cohort,
        7,
        slot,
        cohort,
        1,
        tier if tier is not None else priority,
        None,
        None,
        priority,
        "trained",
        status,
        "OK",
        (),
        "送检",
        tier,
        key,
    )


def tier_case(case_id, group, tier, weak, *, vector=(0.0, 0.0, 0.0, 0.0), priority=1.0):
    return TierCase(case_id, group, tier, weak, priority, vector, priority, 1, 10)


def test_no_same_tier_pair_in_selection_means_no_method_and_no_adoption():
    rows = [tier_case("w", "S1", 0.5, True)]
    selections = choose_methods(rows)
    assert selections["S1"]["reason"] == "NO_SAME_TIER_PAIR"
    assert selections["S1"]["method"] is None
    sections, policy = adopt_methods(rows, selections)
    assert sections["S1"]["reason"] == "NO_SAME_TIER_PAIR"
    assert policy == {}


def test_adoption_needs_replay_pairs_even_if_selection_picked_a_method():
    rows = [
        tier_case("w", "S", 0.5, True, vector=(0.2, 0.0, 0.0, 0.0), priority=2.0),
        tier_case("n", "S", 0.5, False, vector=(0.8, 0.0, 0.0, 0.0), priority=1.0),
    ]
    selections = choose_methods(rows)
    assert selections["S"]["method"] is not None
    sections, policy = adopt_methods([], selections)
    assert sections["S"]["reason"] == "NO_SAME_TIER_PAIR"
    assert policy == {}


def test_replay_share_must_strictly_beat_original_order():
    rows = [
        tier_case("w", "S", 0.5, True, vector=(0.2, 0.0, 0.0, 0.0), priority=2.0),
        tier_case("n", "S", 0.5, False, vector=(0.8, 0.0, 0.0, 0.0), priority=1.0),
    ]
    sections, policy = adopt_methods(rows, choose_methods(rows))
    # 原顺序已把弱串排在前面，新排法无法严格超过，只能沿用原顺序。
    assert sections["S"]["original_share"] == 1.0
    assert sections["S"]["candidate_share"] <= 1.0
    assert sections["S"]["adopted"] is False
    assert policy == {}


def test_replay_gain_activates_the_chosen_method_for_that_section_only():
    # 选择段：弱串分数更低，回放段也把弱串安排在收益靠后处。
    pairs = [
        tier_case("w", "S", 0.5, True, vector=(0.9, 0.0, 0.0, 0.0), priority=1.0),
        tier_case("n", "S", 0.5, False, vector=(0.1, 0.0, 0.0, 0.0), priority=2.0),
    ]
    selections = choose_methods(pairs)
    sections, policy = adopt_methods(pairs, selections)
    assert sections["S"]["adopted"] is True
    assert sections["S"]["reason"] == "ADOPTED"
    assert set(policy) == {"S"}
    # 未在回放里出现的段不会被启用。
    assert "other" not in policy


def test_reordering_stays_inside_adjacent_same_section_same_tier_runs():
    queue = [
        case("a", "S1", tier=0.9, key=-0.1, priority=1.0, slot=1),
        case("b", "S1", tier=0.9, key=-0.9, priority=1.0, slot=2),
        case("c", "S1", tier=0.8, key=-0.5, priority=1.0, slot=3),
        case("d", "S2", tier=0.8, key=-0.2, priority=1.0, slot=4),
    ]
    ordered = order_requests(queue)
    assert [row.case_id for row in ordered] == ["b", "a", "c", "d"]
    # 不同档的 c 与 d 没有因为重排并到一起或交换。
    positions = {row.case_id: index for index, row in enumerate(ordered)}
    assert positions["c"] < positions["d"]


def test_reordering_is_invariant_under_input_permutation():
    from itertools import permutations

    queue = [
        case("a", "S1", tier=0.9, key=-0.1, priority=1.0, slot=1),
        case("b", "S1", tier=0.9, key=-0.9, priority=1.0, slot=2),
        case("c", "S1", tier=0.9, key=-0.5, priority=1.0, slot=3),
    ]
    expected = [row.case_id for row in order_requests(queue)]
    assert all(
        [row.case_id for row in order_requests(list(perm))] == expected
        for perm in permutations(queue)
    )


def test_rows_without_adopted_method_keep_original_order():
    queue = [
        case("high", "S1", tier=0.9, key=None, priority=1.0, slot=1),
        case("low", "S1", tier=0.8, key=None, priority=1.0, slot=2),
    ]
    assert [row.case_id for row in order_requests(queue)] == ["high", "low"]


def test_exact_tiers_are_never_rounded_together():
    rows = [
        tier_case("w", "S", 0.50000001, True),
        tier_case("n", "S", 0.49999999, False),
    ]
    assert tier_pairs(rows) == {}
    assert ahead_share([], queue_key) is None


def test_plan_exposes_separate_selection_and_sealed_replay_evidence(report):
    evidence = report.body["tier_order"]
    selection = evidence["selection"]
    replay = evidence["replay"]
    assert selection["receipt_cutoff"] == selection["period"][1]
    assert selection["period"][1] + 1 == replay["period"][0]
    assert replay["seal_day"] == replay["period"][1]
    # 回放段封账后才签认的回执明确留到下一班，不计入本次回放。
    assert replay["cases"] == replay["visible"]
    assert replay["deferred_after_seal"] > 0
    assert replay["without_receipt"] == 0
    # 只有回放采用了的段才出现在生效排法里。
    assert set(evidence["applied"]) == {
        group
        for group, section in evidence["sections"].items()
        if section["replay"]["adopted"]
    }
    # 选择段与回放段的回执时段不重叠，避免用回放结果挑排法。
    assert selection["period"][1] < replay["period"][0]


def test_decisions_carry_exact_tier_and_are_permutation_invariant(packet, report):
    from stringproof.engine import plan

    body = report.body
    tiers = {row["case_id"]: row["tier"] for row in body["decisions"]}
    assert all(value is None or isinstance(value, float) for value in tiers.values())
    packet["observations"].reverse()
    packet["outcomes"].reverse()
    replayed = plan(packet).body
    assert {row["case_id"]: row["tier"] for row in replayed["decisions"]} == tiers
    assert [row["case_id"] for row in replayed["decisions"]] == [
        row["case_id"] for row in body["decisions"]
    ]


def test_tier_order_evidence_matches_backcheck_folds(learning):
    book, bounds, _, signals, _, model = learning
    assessment = backcheck(signals, book, bounds, model)
    evidence, _ = build_tier_order(
        signals, book, model, assessment, bounds, as_of=DEFAULT_DAY
    )
    assert evidence["selection"]["period"] == [
        bounds.train_before,
        bounds.calibrate_before - 1,
    ]
    assert evidence["replay"]["period"] == [
        bounds.calibrate_before,
        bounds.validate_before - 1,
    ]
