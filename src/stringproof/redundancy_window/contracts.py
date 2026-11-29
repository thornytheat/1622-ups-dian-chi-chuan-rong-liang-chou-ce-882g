from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    case_id: str
    cohort: str
    calendar_day: int
    tick: int
    resource: str
    units: int
    estimate: float
    low: float | None
    high: float | None
    priority: float
    source: str
    status: str
    reason: str
    details: tuple[str, ...]
    next_step: str
    # 校准后的精确档位；None 表示不参与档内重排。
    tier: float | None = None
    # 回放确认的档内排法给出的比较值；越小越靠前。
    tier_key: float | None = None


@dataclass(frozen=True)
class Allocation:
    capacity: int
    used: int
    resource_use: dict[str, int]
    decisions: tuple[Request, ...]
