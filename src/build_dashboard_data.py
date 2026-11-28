"""Step 5: build tidy tables for Power BI from the clean + flagged data."""
from pathlib import Path

import pandas as pd

from doa_policy import required_level

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "dashboard"

req = pd.read_csv(ROOT / "data" / "clean" / "approval_requests.csv",
                  parse_dates=["submitted_at", "completed_at"])
stp = pd.read_csv(ROOT / "data" / "clean" / "approval_steps.csv",
                  parse_dates=["assigned_at", "decision_at"])
flags = pd.read_csv(ROOT / "data" / "flagged" / "flagged_requests.csv")
appr = pd.read_csv(ROOT / "data" / "flagged" / "approver_performance.csv")

# One row per request, with cycle time and anomaly labels
req["cycle_time_days"] = (req["completed_at"] - req["submitted_at"]).dt.total_seconds() / 86400
req["submitted_month"] = req["submitted_at"].dt.to_period("M").dt.to_timestamp().dt.date
req["required_level"] = req["amount"].apply(required_level)
labels = flags.groupby("request_id")["anomaly_type"].agg(lambda s: ", ".join(sorted(set(s))))
req["anomaly_type"] = req["request_id"].map(labels).fillna("None")
req["is_flagged"] = (req["anomaly_type"] != "None").astype(int)

# One row per approval step, with wait time and the request's department
stp["wait_hours"] = (stp["decision_at"] - stp["assigned_at"]).dt.total_seconds() / 3600
stp = stp.merge(req[["request_id", "department"]], on="request_id", how="left")

OUT.mkdir(parents=True, exist_ok=True)
req.to_csv(OUT / "requests.csv", index=False)
stp.to_csv(OUT / "steps.csv", index=False)
appr.to_csv(OUT / "approvers.csv", index=False)
print(f"requests: {len(req)}  steps: {len(stp)}  approvers: {len(appr)}")
print("flagged requests:", int(req['is_flagged'].sum()))