"""Step 4a: detect anomalies in the CLEAN data. Never reads ground_truth.csv."""
from pathlib import Path

import numpy as np
import pandas as pd

from doa_policy import DOA_LIMITS

ROOT = Path(__file__).resolve().parents[1]
CLEAN_DIR = ROOT / "data" / "clean"
OUT_DIR = ROOT / "data" / "flagged"

THRESHOLDS = [limit for _, limit in DOA_LIMITS if np.isfinite(limit)]
SPLIT_WINDOW_HOURS = 72   # linked requests must be submitted within this gap
SPLIT_BAND = 0.85         # "just under" = 85%-100% of a threshold
BOTTLENECK_RATIO = 2.0    # approver median wait vs peer median at the same level
MIN_STEPS = 30            # ignore approvers with too little data
MIN_PEERS = 3             # need enough peers for a fair comparison


def detect_split_purchases(req):
    flagged = []
    for t in THRESHOLDS:
        near = req[(req["amount"] >= SPLIT_BAND * t) & (req["amount"] <= t)]
        near = near.sort_values(["requester_id", "vendor", "submitted_at"]).copy()

        # Time gap to the previous request by the same requester to the same vendor
        gap = near.groupby(["requester_id", "vendor"])["submitted_at"].diff()
        starts_new_cluster = gap.isna() | (gap > pd.Timedelta(hours=SPLIT_WINDOW_HOURS))
        near["cluster"] = starts_new_cluster.cumsum()

        # A cluster is suspicious if 2+ requests together exceed the threshold
        stats = near.groupby("cluster")["amount"].agg(["size", "sum"])
        hits = stats[(stats["size"] >= 2) & (stats["sum"] > t)].index
        out = near[near["cluster"].isin(hits)].copy()
        out["threshold"] = t
        flagged.append(out)

    out = pd.concat(flagged, ignore_index=True)
    out["n"] = out.groupby(["threshold", "cluster"])["request_id"].transform("size")
    return pd.DataFrame({
        "request_id": out["request_id"],
        "anomaly_type": "split_purchase",
        "detail": ("near " + out["threshold"].astype(int).astype(str)
                   + " threshold, " + out["n"].astype(str) + " linked requests"),
    })


def detect_bottlenecks(stp):
    stp = stp.copy()
    stp["wait_hours"] = (stp["decision_at"] - stp["assigned_at"]).dt.total_seconds() / 3600

    per = (stp.groupby(["approver_level", "approver_id"])["wait_hours"]
              .agg(median_wait="median", steps="size").reset_index())
    # Compare each approver only with peers at the SAME level
    per["peer_median"] = per.groupby("approver_level")["median_wait"].transform("median")
    per["peers"] = per.groupby("approver_level")["approver_id"].transform("count")
    per["ratio"] = per["median_wait"] / per["peer_median"]
    per["flagged"] = ((per["ratio"] >= BOTTLENECK_RATIO)
                      & (per["steps"] >= MIN_STEPS)
                      & (per["peers"] >= MIN_PEERS))
    return per.sort_values("ratio", ascending=False).reset_index(drop=True)


def detect_skipped_levels(stp):
    chains = stp.groupby("request_id")["approver_level"].agg(list)
    rows = []
    for request_id, levels in chains.items():
        missing = sorted(set(range(1, max(levels) + 1)) - set(levels))
        if missing:
            rows.append({
                "request_id": request_id,
                "anomaly_type": "skipped_level",
                "detail": f"missing level(s) {missing} before L{max(levels)}",
            })
    return pd.DataFrame(rows, columns=["request_id", "anomaly_type", "detail"])


def main():
    req = pd.read_csv(CLEAN_DIR / "approval_requests.csv",
                      parse_dates=["submitted_at", "completed_at"])
    stp = pd.read_csv(CLEAN_DIR / "approval_steps.csv",
                      parse_dates=["assigned_at", "decision_at"])

    flagged = pd.concat([detect_split_purchases(req), detect_skipped_levels(stp)],
                        ignore_index=True)
    flagged = flagged.merge(
        req[["request_id", "requester_id", "department", "vendor", "amount", "submitted_at"]],
        on="request_id", how="left")
    approvers = detect_bottlenecks(stp)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    flagged.to_csv(OUT_DIR / "flagged_requests.csv", index=False)
    approvers.to_csv(OUT_DIR / "approver_performance.csv", index=False)

    print(flagged["anomaly_type"].value_counts().to_string())
    print("\nFlagged approvers:")
    print(approvers[approvers["flagged"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()