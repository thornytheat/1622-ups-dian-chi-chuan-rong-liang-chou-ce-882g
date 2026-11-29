"""同档排单：用独立回放决定同一供电段内、同一校准档位的单据先后。

校准会把不同原始分数压进同一个档位。档内沿用原队列顺序可能让弱串排在
席位之外；直接改用校准前的分数又可能在部分段里把弱串与正常串排反。
因此档内排法本身也要用回执检验：

* 挑排法只用校准段已签认的回执，这些回执不进入独立回放，避免数据泄漏；
* 回放封账日之后才签认的回执留到下一班，不计入本次回放；
* 某供电段在回放里凑不出同档的一弱一正常，或新排法把弱串排在前面的
  比例没有严格超过原排法，该段就沿用原顺序。

档位以校准后的精确分数为键，不做四舍五入，避免把不同档并到一起。
"""

from collections import defaultdict
from dataclasses import dataclass

from ..capacity_discriminant.service import score
from ..redundancy_window.domain import priority_score
from ..settings import FIELD_BOUNDS, SIGNAL_NAMES
from ..string_inventory.service import known_labels
from .service import score_card


NATIVE_SCORE = "校准前分数"
FEATURES = tuple(SIGNAL_NAMES)
# 档内候选排法：校准前分数和每个业务特征，各按两个方向比较。
METHODS = tuple(
    (name, direction)
    for name in (NATIVE_SCORE,) + FEATURES
    for direction in (1, -1)
)


def method_label(feature, direction):
    arrow = "高者在前" if direction > 0 else "低者在前"
    return f"{feature}·{arrow}"


@dataclass(frozen=True)
class TierCase:
    case_id: str
    group: str
    tier: float
    weak: bool
    native_score: float
    vector: tuple[float, ...]
    priority: float
    calendar_day: int
    tick: int


def _values(reported):
    return {
        key: reported[key]
        if reported.get(key) is not None
        else (low + high) / 2
        for key, (low, high) in FIELD_BOUNDS.items()
    }


def tier_cases(signals, intake, model, assessment, *, after, before, receipt, as_of):
    """取一段已签认回执的单据，按校准后的精确分数归档。"""
    labels = known_labels(intake, receipt)
    rows = []
    for signal in signals:
        record = signal.record
        if not after <= record.day < before:
            continue
        if record.arrived > receipt:
            continue
        label = labels.get(record.case_id)
        if label is None or label.value < 0:
            continue
        card = score_card(model, assessment, signal)
        values = _values(record.reported)
        rows.append(
            TierCase(
                record.case_id,
                record.group,
                card.estimate,
                label.value == 1,
                score(model, signal),
                signal.vector,
                round(priority_score(card.estimate, values["current_pct"]), 7),
                as_of + 1 + (record.day - as_of + 11) // 3,
                record.clock,
            )
        )
    return tuple(sorted(rows, key=lambda row: row.case_id))


def queue_key(row: TierCase):
    """与分派队列一致的原始排序：收益相同时档内按原顺序。

    档位分量取队列实际暴露的七位小数，分段仍用 ``tier`` 的精确值，
    因此舍入不会把不同档并在同一段里。
    """
    return (
        -row.priority,
        -round(row.tier, 7),
        row.calendar_day,
        row.tick,
        row.case_id,
    )


def method_value(feature, direction, row: TierCase):
    if feature == NATIVE_SCORE:
        return -direction * row.native_score
    return -direction * row.vector[FEATURES.index(feature)]


def method_key(feature, direction):
    def key(row: TierCase):
        return (method_value(feature, direction, row), *queue_key(row))

    return key


def tier_pairs(rows):
    """同一供电段、同一精确档位内的一弱一正常配对。"""
    buckets = defaultdict(list)
    for row in rows:
        buckets[(row.group, row.tier)].append(row)
    pairs = defaultdict(list)
    for (group, _tier), items in buckets.items():
        weak = [row for row in items if row.weak]
        normal = [row for row in items if not row.weak]
        for left in weak:
            for right in normal:
                pairs[group].append((left, right))
    return pairs


def ahead_share(pairs, key):
    if not pairs:
        return None
    wins = sum(1 for weak, normal in pairs if key(weak) < key(normal))
    return wins / len(pairs)


def _section_groups(rows):
    return sorted({row.group for row in rows})


def choose_methods(rows):
    """在校准段回执上为每个供电段挑一个档内排法。"""
    pairs = tier_pairs(rows)
    sections = {}
    for group in _section_groups(rows):
        found = pairs.get(group, [])
        if not found:
            sections[group] = {
                "pairs": 0,
                "method": None,
                "share": None,
                "reason": "NO_SAME_TIER_PAIR",
                "candidates": [],
            }
            continue
        scored = [
            (feature, direction, ahead_share(found, method_key(feature, direction)))
            for feature, direction in METHODS
        ]
        # 同分时保留 METHODS 中的先后，保证可重复。
        feature, direction, share = max(scored, key=lambda item: item[2])
        sections[group] = {
            "pairs": len(found),
            "method": {
                "feature": feature,
                "direction": direction,
                "label": method_label(feature, direction),
            },
            "share": round(share, 6),
            "reason": "SELECTED",
            "candidates": [
                {
                    "feature": name,
                    "direction": step,
                    "label": method_label(name, step),
                    "share": round(value, 6),
                }
                for name, step, value in scored
            ],
        }
    return sections


def adopt_methods(rows, selections):
    """在封账后的独立回放上决定各段是否改用选中的排法。"""
    pairs = tier_pairs(rows)
    sections = {}
    policy = {}
    for group in _section_groups(rows):
        found = pairs.get(group, [])
        selection = selections.get(group)
        chosen = selection["method"] if selection else None
        if not found:
            sections[group] = {
                "pairs": 0,
                "method": chosen,
                "original_share": None,
                "candidate_share": None,
                "adopted": False,
                "reason": "NO_SAME_TIER_PAIR",
            }
            continue
        original = ahead_share(found, queue_key)
        if chosen is None:
            sections[group] = {
                "pairs": len(found),
                "method": None,
                "original_share": round(original, 6),
                "candidate_share": None,
                "adopted": False,
                "reason": "NO_SELECTION",
            }
            continue
        candidate = ahead_share(
            found, method_key(chosen["feature"], chosen["direction"])
        )
        adopted = candidate > original
        sections[group] = {
            "pairs": len(found),
            "method": chosen,
            "original_share": round(original, 6),
            "candidate_share": round(candidate, 6),
            "adopted": adopted,
            "reason": "ADOPTED" if adopted else "NOT_IMPROVED",
        }
        if adopted:
            policy[group] = {
                "feature": chosen["feature"],
                "direction": chosen["direction"],
                "label": chosen["label"],
            }
    for group in sorted(set(selections) - set(sections)):
        sections[group] = {
            "pairs": 0,
            "method": selections[group]["method"],
            "original_share": None,
            "candidate_share": None,
            "adopted": False,
            "reason": "NO_SAME_TIER_PAIR",
        }
    return sections, policy


def receipt_coverage(signals, intake, *, after, before, receipt):
    """回放段的回执可见性：封账后才签认的单据留到下一班。"""
    labels = known_labels(intake, receipt)
    visible, deferred, pending = 0, 0, 0
    late = {
        row.case_id
        for row in intake.outcomes
        if row.available > receipt and row.value >= 0
    }
    for signal in signals:
        record = signal.record
        if not after <= record.day < before:
            continue
        label = labels.get(record.case_id)
        if label is not None and label.value >= 0:
            visible += 1
        elif record.case_id in late:
            deferred += 1
        else:
            pending += 1
    return {
        "visible": visible,
        "deferred_after_seal": deferred,
        "without_receipt": pending,
    }


def tier_projector(policy, model):
    """把某个供电段采用的档内排法折成 ``(档位, 档内比较值)`` 投影。

    档位用校准后的精确分数，绝不四舍五入；比较值越小越靠前。
    """

    def project(card):
        tier = card.estimate
        chosen = policy.get(card.signal.record.group)
        if chosen is None:
            return tier, None
        if chosen["feature"] == NATIVE_SCORE:
            value = score(model, card.signal)
        else:
            value = card.signal.vector[FEATURES.index(chosen["feature"])]
        return tier, -chosen["direction"] * value

    return project


def build_tier_order(signals, intake, model, assessment, bounds, *, as_of):
    """选排法与独立回放两段证据；返回证据与按供电段生效的排法。

    选排法只用校准段回执；这些回执不进入回放段。回放段以本段最后一日
    （``validate_before - 1``）封账，封账后才签认的回执留到下一班，不参与
    本次回放，避免用回放窗口之外的结果回头决定档内顺序。
    """
    seal = bounds.validate_before - 1
    selection_rows = tier_cases(
        signals,
        intake,
        model,
        assessment,
        after=bounds.train_before,
        before=bounds.calibrate_before,
        receipt=bounds.calibrate_before - 1,
        as_of=as_of,
    )
    replay_rows = tier_cases(
        signals,
        intake,
        model,
        assessment,
        after=bounds.calibrate_before,
        before=bounds.validate_before,
        receipt=seal,
        as_of=as_of,
    )
    selections = choose_methods(selection_rows)
    replays, policy = adopt_methods(replay_rows, selections)
    coverage = receipt_coverage(
        signals,
        intake,
        after=bounds.calibrate_before,
        before=bounds.validate_before,
        receipt=seal,
    )
    sections = {
        group: {"selection": selections.get(group), "replay": replays.get(group)}
        for group in sorted(set(selections) | set(replays))
    }
    evidence = {
        "selection": {
            "period": [bounds.train_before, bounds.calibrate_before - 1],
            "receipt_cutoff": bounds.calibrate_before - 1,
            "cases": len(selection_rows),
            "sections": selections,
        },
        "replay": {
            "period": [bounds.calibrate_before, bounds.validate_before - 1],
            "seal_day": seal,
            "cases": len(replay_rows),
            **coverage,
            "sections": replays,
        },
        "sections": sections,
        "applied": dict(sorted(policy.items())),
    }
    return evidence, policy
