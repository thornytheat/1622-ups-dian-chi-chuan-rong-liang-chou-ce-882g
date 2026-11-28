from math import ceil

from ..settings import ACTION_LABEL, FIELD_BOUNDS
from .contracts import Request


def project_request(card, gate, calendar_day=None) -> Request:
    record = card.signal.record
    values = {
        key: record.reported[key]
        if record.reported.get(key) is not None
        else (lo + hi) / 2
        for key, (lo, hi) in FIELD_BOUNDS.items()
    }
    years = values["years"]
    current_pct = values["current_pct"]
    reserve_pct = values["reserve_pct"]
    dual_path = values["dual_path"]
    score = card.estimate if gate.allowed else card.prior
    blocked = dual_path < 1 or reserve_pct < 35
    priority = max(0, score - 0.19) * (1.7 + current_pct / 100)
    units = 1 + int(years > 6) + int(reserve_pct < 50)
    status = "candidate"
    reason = "RULE_ELIGIBLE"
    details = ()
    if blocked and all(
        record.reported.get(k) is not None for k in ("reserve_pct", "dual_path")
    ):
        status, reason, details = "held", "BUSINESS_LOCK", ("抽测期间供电冗余不足",)
    elif not gate.allowed:
        status, reason, details = "manual", "TRUST_REVIEW", gate.reasons
    elif priority <= 0:
        status, reason, details = "monitor", "BELOW_ACTION", ("预计收益未达到处置阈值",)
    if status == "candidate" and record.clock + units > 96:
        status, reason, details = "held", "CROSS_SHIFT", ("作业跨过本班日边界",)
    return Request(
        record.case_id,
        record.group,
        record.day if calendar_day is None else calendar_day,
        record.clock,
        record.group,
        units,
        round(score, 7),
        card.lower if gate.allowed else None,
        card.upper if gate.allowed else None,
        round(priority, 7),
        gate.source,
        status,
        reason,
        details,
        ACTION_LABEL,
    )


def resource_limit(day_budget: int) -> int:
    return max(1, day_budget // 3)
