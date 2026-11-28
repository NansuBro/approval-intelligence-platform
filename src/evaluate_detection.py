"""Step 4b: score the detectors against the planted answer key."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

truth = pd.read_csv(ROOT / "data" / "ground_truth.csv")
clean_ids = set(pd.read_csv(ROOT / "data" / "clean" / "approval_requests.csv")["request_id"])
flagged = pd.read_csv(ROOT / "data" / "flagged" / "flagged_requests.csv")
approvers = pd.read_csv(ROOT / "data" / "flagged" / "approver_performance.csv")

rows = []
for kind in ["split_purchase", "skipped_level"]:
    # Requests removed during cleaning can't be detected, so don't count them against us
    planted = set(truth.loc[(truth["anomaly_type"] == kind)
                            & truth["request_id"].isin(clean_ids), "request_id"])
    found = set(flagged.loc[flagged["anomaly_type"] == kind, "request_id"])
    correct = len(planted & found)
    rows.append({
        "anomaly_type": kind, "planted": len(planted), "flagged": len(found),
        "correct": correct,
        "precision": correct / len(found) if found else 0,
        "recall": correct / len(planted) if planted else 0,
    })
print(pd.DataFrame(rows).round(3).to_string(index=False))

planted_approver = (truth.loc[truth["anomaly_type"] == "bottleneck_approver", "detail"]
                    .iloc[0].split(",")[0])
found_approvers = sorted(approvers.loc[approvers["flagged"], "approver_id"])
print(f"\nBottleneck planted: {planted_approver} | detector flagged: {found_approvers}")