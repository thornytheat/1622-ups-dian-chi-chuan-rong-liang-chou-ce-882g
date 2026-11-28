from collections import defaultdict
from math import isfinite

REVIEW_NAME = "抽测冗余与供电差额"
IMPACT_NAME = "带载压降折算/mV"
HEADROOM_NAME = "冗余许可余量/%"
OVERRIDE_NOTE = "柜温偏高，必须留下额外供电余量"


def operational_check(readings, estimate):
    """压降先归一到参考负载，再由替代供电路径和柜温决定能否离线。"""
    drop_mv = readings["drop_mv"]
    resistance = readings["resistance"]
    temperature = readings["temperature"]
    current_pct = readings["current_pct"]
    reserve_pct = readings["reserve_pct"]
    impact = drop_mv / max(current_pct / 100, 0.1) + 0.8 * resistance
    headroom = reserve_pct - 35 - 6 * int(temperature > 30)
    override = bool(reserve_pct < 41 and temperature > 30)
    if not isfinite(impact) or not isfinite(headroom):
        raise ValueError("业务复核的观测量超出计算范围")
    return {
        "name": REVIEW_NAME,
        "impact_label": IMPACT_NAME,
        "headroom_label": HEADROOM_NAME,
        "impact": round(impact, 6),
        "headroom": round(headroom, 6),
        "requires_operator": override,
        "reason": OVERRIDE_NOTE if override else "",
    }


def summarize_workload(actions, evidence):
    distribution = defaultdict(
        lambda: {
            "selected_impact": 0.0,
            "selected": 0,
            "tight_window": 0,
            "needs_operator": 0,
        }
    )
    for action in actions:
        branch = distribution[action.cohort]
        current = evidence[action.case_id]["operational_check"]
        if action.status == "allocated":
            branch["selected"] += 1
            branch["selected_impact"] += current["impact"]
            if current["headroom"] < 0:
                branch["tight_window"] += 1
        if current["requires_operator"]:
            branch["needs_operator"] += 1
    return {
        name: {**data, "selected_impact": round(data["selected_impact"], 4)}
        for name, data in sorted(distribution.items())
    }
