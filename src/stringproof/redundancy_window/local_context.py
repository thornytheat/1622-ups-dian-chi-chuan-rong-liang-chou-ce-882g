from statistics import quantiles


def _consumption(row):
    evidence = row.record.reported
    if evidence["current_pct"] is None or evidence["temperature"] is None:
        return None
    heat_degradation = max(0, evidence["temperature"] - 27) * 1.15
    return evidence["current_pct"] * 0.17 + heat_degradation


def context(current, neighbors, old, score):
    feed = current.record.reported
    if feed["reserve_pct"] is None or feed["dual_path"] is None:
        return {"decision": "", "support": 0, "status": "冗余回执缺项"}
    traces = [_consumption(row) for row in old if row.record.reported["dual_path"] == 1]
    traces = [x for x in traces if x is not None]
    upper = quantiles(traces, n=4, method="inclusive")[-1] if len(traces) >= 8 else 14.0
    at_load = [
        row
        for row in neighbors
        if row.record.day == current.record.day
        and row.record.clock // 8 == current.record.clock // 8
        and row.record.case_id != current.record.case_id
    ]
    at_load_worst = max((_consumption(row) or 0 for row in at_load), default=0)
    reserve = feed["reserve_pct"] - max(upper, at_load_worst)
    return {
        "decision": "同段负载尖峰下冗余不足"
        if feed["dual_path"] and reserve < 26 and score > 0.42
        else "",
        "support": len(traces),
        "reserve_after_load": round(reserve, 3),
        "loss_reference_quartile": round(upper, 3),
        "same_window_load": round(at_load_worst, 3),
    }
