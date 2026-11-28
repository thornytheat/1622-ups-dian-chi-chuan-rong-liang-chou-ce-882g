PROJECT_NAME = "UPS 电池串容量抽测"
ROLE = "机房电气值班员"
MODEL_LABEL = "收缩线性判别"
TARGET = "binary"
UNIT = "概率"
ACTION_LABEL = "登记容量抽测"
RESERVE_LABEL = "同供电段抽测席位"
DEFAULT_DAY = 144
DEFAULT_BUDGET = 12
REPORT_LAG = 1
GROUPS = ("A 段双路", "B 段双路", "老楼单路", "新楼 UPS")
SIGNAL_NAMES = ("load_drop", "warm_resistance", "service_age", "thermal_load")
WATCH_FEATURE = "load_drop"
METRIC_LABEL = "Brier 分数"
FIELD_LABELS = {
    "drop_mv": "带载压降 mV",
    "resistance": "组内阻 mΩ",
    "temperature": "柜温 ℃",
    "years": "服役年数",
    "current_pct": "放电负载 %",
    "reserve_pct": "另一供电路径余量 %",
    "dual_path": "双路电源",
}
FIELD_BOUNDS = {
    "drop_mv": (5, 108),
    "resistance": (1, 28),
    "temperature": (18, 38),
    "years": (0, 10),
    "current_pct": (10, 95),
    "reserve_pct": (0, 80),
    "dual_path": (0, 1),
}
CRITICAL_FIELDS = frozenset(("drop_mv", "dual_path", "reserve_pct"))
