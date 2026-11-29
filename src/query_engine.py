"""Safe, constrained query engine. The LLM may only choose from this menu."""
from pathlib import Path
from typing import Literal, Optional, Union

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "dashboard"

# metric -> (table, column, aggregation, description for the LLM)
METRICS = {
    "request_count": ("requests", "request_id", "count", "number of purchase requests"),
    "total_amount": ("requests", "amount", "sum", "total value of requests in USD"),
    "avg_cycle_time_days": ("requests", "cycle_time_days", "mean", "average days from submission to completion"),
    "median_cycle_time_days": ("requests", "cycle_time_days", "median", "median days from submission to completion"),
    "rejection_rate": ("requests", "is_rejected", "mean", "share of requests rejected (0 to 1)"),
    "flagged_count": ("requests", "is_flagged", "sum", "number of requests flagged as anomalies"),
    "step_count": ("steps", "request_id", "count", "number of approval steps"),
    "avg_step_wait_hours": ("steps", "wait_hours", "mean", "average hours an approver took to decide"),
    "median_step_wait_hours": ("steps", "wait_hours", "median", "median hours an approver took to decide"),
    "peer_wait_ratio": ("approvers", "ratio", "max",
                        "approver's median wait divided by the median of peers at the same level "
                        "(above about 2 means a bottleneck)"),
}

GROUP_FIELDS = {
    "requests": ["department", "category", "vendor", "requester_id", "submitted_month",
                 "final_status", "anomaly_type", "required_level"],
    "steps": ["department", "approver_id", "approver_level", "decision"],
    "approvers": ["approver_id", "approver_level"],
}
FILTER_FIELDS = {
    "requests": GROUP_FIELDS["requests"] + ["amount", "is_flagged"],
    "steps": GROUP_FIELDS["steps"],
    "approvers": GROUP_FIELDS["approvers"],
}


class Filter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str
    op: Literal["eq", "gte", "lte", "contains"]
    value: Union[str, int, float, bool]


class QuerySpec(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown keys are rejected
    metric: str
    group_by: Optional[str] = None
    filters: list[Filter] = Field(default_factory=list, max_length=5)
    sort: Literal["asc", "desc"] = "desc"
    limit: int = Field(default=10, ge=1, le=20)


def load_tables(data_dir=DATA_DIR):
    req = pd.read_csv(data_dir / "requests.csv")
    req["is_rejected"] = (req["final_status"] == "Rejected").astype(int)
    return {
        "requests": req,
        "steps": pd.read_csv(data_dir / "steps.csv"),
        "approvers": pd.read_csv(data_dir / "approvers.csv"),
    }


def describe_menu(tables):
    """Text menu shown to the LLM, built from the same config the engine enforces."""
    lines = ["METRICS (choose exactly one):"]
    for name, (table, _, _, desc) in METRICS.items():
        lines.append(f"- {name} [{table} table]: {desc}")
    lines.append("\nGROUP_BY fields (optional, must belong to the metric's table):")
    lines += [f"- {t}: {', '.join(f)}" for t, f in GROUP_FIELDS.items()]
    lines.append("\nFILTER fields per table:")
    lines += [f"- {t}: {', '.join(f)}" for t, f in FILTER_FIELDS.items()]
    req = tables["requests"]
    lines.append("\nVALUES:")
    lines.append(f"- department: {', '.join(sorted(req['department'].unique()))}")
    lines.append(f"- category: {', '.join(sorted(req['category'].unique()))}")
    lines.append("- final_status: Approved, Rejected")
    lines.append("- anomaly_type: None, split_purchase, skipped_level "
                 "(a request can have both, so use op 'contains' for it)")
    lines.append("- submitted_month: first day of the month, e.g. 2026-03-01 (data covers 2025-11 to 2026-10)")
    lines.append("- is_flagged: 1 = flagged, 0 = not flagged")
    return "\n".join(lines)


def _apply_filter(df, f, table):
    if f.field not in FILTER_FIELDS[table]:
        raise ValueError(f"cannot filter {table} data by '{f.field}'")
    col = df[f.field]
    if pd.api.types.is_numeric_dtype(col):
        if f.op == "contains":
            raise ValueError("'contains' only works on text fields")
        try:
            value = float(f.value)
        except (TypeError, ValueError):
            raise ValueError(f"'{f.field}' needs a numeric value")
        return df[{"eq": col == value, "gte": col >= value, "lte": col <= value}[f.op]]
    text, value = col.astype(str).str.lower(), str(f.value).lower()
    if f.op == "eq":
        return df[text == value]
    if f.op == "contains":
        return df[text.str.contains(value, regex=False)]
    return df[text >= value] if f.op == "gte" else df[text <= value]


def _plain(x):
    return x.item() if hasattr(x, "item") else x


def _number(v):
    v = float(v)
    return int(v) if v.is_integer() else round(v, 3)


def run_query(spec: QuerySpec, tables):
    if spec.metric not in METRICS:
        raise ValueError(f"unknown metric '{spec.metric}'")
    table, column, agg, _ = METRICS[spec.metric]
    if spec.group_by is not None and spec.group_by not in GROUP_FIELDS[table]:
        raise ValueError(f"metric '{spec.metric}' cannot be grouped by '{spec.group_by}'")

    df = tables[table]
    for f in spec.filters:
        df = _apply_filter(df, f, table)

    result = {"metric": spec.metric, "group_by": spec.group_by}
    if df.empty:
        return {**result, "rows": []}
    if spec.group_by is None:
        return {**result, "rows": [{"group": None, "value": _number(df[column].agg(agg))}]}

    s = df.groupby(spec.group_by)[column].agg(agg)
    if spec.group_by == "submitted_month":
        s = s.sort_index()                       # trends read oldest to newest
    else:
        s = s.sort_values(ascending=(spec.sort == "asc"))
    s = s.head(spec.limit)
    return {**result, "rows": [{"group": _plain(k), "value": _number(v)} for k, v in s.items()]}