"""Generate a SYNTHETIC procurement approval dataset.

Nothing here is real company data. Planted patterns for the pipeline to find later:
  1. Split purchases just under a DoA threshold
  2. One bottleneck approver (much slower than peers)
  3. Approvals that skip a required DoA level
The answer key is saved separately (data/ground_truth.csv) and must NEVER be read
by the pipeline itself, only by the evaluation step.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
TRUTH_PATH = ROOT / "data" / "ground_truth.csv"

SEED = 42
N_NORMAL_REQUESTS = 6000
N_SPLIT_INCIDENTS = 25
START, END = "2025-11-01", "2026-10-31"

# Delegation of Authority: (level, maximum amount that level can approve), in USD.
# A request needs EVERY level from 1 up to the required level, in order.
DOA_LIMITS = [(1, 5_000), (2, 25_000), (3, 100_000), (4, 500_000), (5, float("inf"))]
MEDIAN_WAIT_HOURS = {1: 6, 2: 12, 3: 24, 4: 30, 5: 36}
REJECT_PROB = {1: 0.03, 2: 0.03, 3: 0.03, 4: 0.06, 5: 0.06}
SKIP_PROB = 0.04

BOTTLENECK_APPROVER = "IT-L2-01"
BOTTLENECK_MULTIPLIER = 4.0

DEPT_CODES = {
    "Operations": "OPS", "IT": "IT", "Finance": "FIN",
    "HR": "HR", "Marketing": "MKT", "Logistics": "LOG","Manufacturing": "MFG",
}
DEPARTMENTS = list(DEPT_CODES)
CATEGORIES = [
    "Raw Materials", "IT Hardware", "Software Licences", "Logistics Services",
    "Maintenance & Repair", "Professional Services", "Office Supplies", "Packaging",
]
VENDORS = [f"Vendor {i:03d}" for i in range(1, 41)]

rng = np.random.default_rng(SEED)
BUSINESS_DAYS = pd.bdate_range(START, END).values

# 90 requesters spread evenly across departments
REQUESTERS = {f"EMP-{i:03d}": DEPARTMENTS[i % len(DEPARTMENTS)] for i in range(1, 91)}

request_rows, step_rows, truth_rows = [], [], []


def required_level(amount):
    """Which DoA level is needed for this amount."""
    for level, limit in DOA_LIMITS:
        if amount <= limit:
            return level


def approver_pool(dept, level):
    """Levels 1-3 belong to a department; levels 4-5 are corporate and shared."""
    if level <= 3:
        count, prefix = (2 if level == 1 else 1), DEPT_CODES[dept]
    else:
        count, prefix = (2 if level == 4 else 1), "CORP"
    return [f"{prefix}-L{level}-{i:02d}" for i in range(1, count + 1)]


def random_submit_time():
    day = pd.Timestamp(rng.choice(BUSINESS_DAYS[:-5]))
    return day + pd.Timedelta(hours=int(rng.integers(8, 18)), minutes=int(rng.integers(0, 60)))


def add_request(requester, amount, submitted_at, vendor, category):
    """Create one request and walk it through its approval chain."""
    key = len(request_rows)  # temporary id, replaced with PR-xxxxx at the end
    dept = REQUESTERS[requester]
    required = required_level(amount)
    levels = list(range(1, required + 1))

    skipped = None
    if required >= 3 and rng.random() < SKIP_PROB:
        skipped = int(rng.choice(list(range(2, required))))
        levels.remove(skipped)

    status, assigned, last_level = "Approved", submitted_at, 0
    for order, level in enumerate(levels, start=1):
        approver = str(rng.choice(approver_pool(dept, level)))
        median = MEDIAN_WAIT_HOURS[level]
        if approver == BOTTLENECK_APPROVER:
            median *= BOTTLENECK_MULTIPLIER
        wait = pd.Timedelta(hours=float(rng.lognormal(np.log(median), 0.7)))
        decided = (assigned + wait).round("min")
        rejected = rng.random() < REJECT_PROB[level]
        step_rows.append({
            "_key": key, "step_order": order, "approver_level": level,
            "approver_id": approver, "assigned_at": assigned, "decision_at": decided,
            "decision": "Rejected" if rejected else "Approved",
        })
        assigned, last_level = decided, level
        if rejected:
            status = "Rejected"
            break

    request_rows.append({
        "_key": key, "requester_id": requester, "department": dept,
        "category": category, "vendor": vendor, "amount": amount,
        "submitted_at": submitted_at, "final_status": status, "completed_at": assigned,
    })
    # Only log a skip as "truth" if the request actually got past the skipped level
    if skipped is not None and last_level > skipped:
        truth_rows.append({"_key": key, "anomaly_type": "skipped_level",
                           "detail": f"skipped L{skipped}, required L{required}"})
    return key


def inject_dirt(req, stp):
    """Make the RAW files messy so Step 3 (cleaning) has real work to do."""
    req, stp = req.copy(), stp.copy()

    def pick(frac, size):
        return rng.choice(size, size=int(size * frac), replace=False)

    idx = pick(0.02, len(req))                                   # inconsistent department text
    req.loc[idx, "department"] = req.loc[idx, "department"].str.upper() + " "
    req.loc[pick(0.005, len(req)), "amount"] = np.nan            # missing amounts
    neg = pick(0.002, len(req))                                  # negative amounts
    req.loc[neg, "amount"] = -req.loc[neg, "amount"]
    bad = pick(0.003, len(stp))                                  # decision before assignment
    stp.loc[bad, "decision_at"] = stp.loc[bad, "assigned_at"] - pd.Timedelta(hours=2)
    dups = req.sample(frac=0.005, random_state=SEED)             # duplicate rows
    req = pd.concat([req, dups], ignore_index=True)
    return req, stp


def main():
    requester_ids = list(REQUESTERS)

    # 1) Normal traffic
    for _ in range(N_NORMAL_REQUESTS):
        amount = round(float(np.clip(rng.lognormal(np.log(5000), 1.6), 50, 2_000_000)), 2)
        add_request(str(rng.choice(requester_ids)), amount, random_submit_time(),
                    str(rng.choice(VENDORS)), str(rng.choice(CATEGORIES)))

    # 2) Split-purchase incidents by a handful of repeat offenders
    offenders = [str(r) for r in rng.choice(requester_ids, size=6, replace=False)]
    for n in range(1, N_SPLIT_INCIDENTS + 1):
        requester = str(rng.choice(offenders))
        threshold = int(rng.choice([5_000, 25_000, 100_000]))
        vendor, category = str(rng.choice(VENDORS)), str(rng.choice(CATEGORIES))
        first = random_submit_time()
        for _ in range(int(rng.integers(2, 5))):
            amount = round(threshold * float(rng.uniform(0.90, 0.99)), 2)
            submitted = (first + pd.Timedelta(hours=float(rng.uniform(0, 72)))).round("min")
            key = add_request(requester, amount, submitted, vendor, category)
            truth_rows.append({"_key": key, "anomaly_type": "split_purchase",
                               "detail": f"incident {n}, threshold {threshold}"})

    # 3) Assign real, chronological request IDs
    req_df = pd.DataFrame(request_rows).sort_values("submitted_at").reset_index(drop=True)
    id_map = {old: f"PR-{i + 1:05d}" for i, old in enumerate(req_df["_key"])}

    def finalise(rows, sort_cols):
        df = pd.DataFrame(rows)
        df.insert(0, "request_id", df["_key"].map(id_map))
        return df.drop(columns="_key").sort_values(sort_cols).reset_index(drop=True)

    req_df = finalise(request_rows, "submitted_at")
    step_df = finalise(step_rows, ["request_id", "step_order"])
    truth_df = finalise(truth_rows, ["request_id"])
    truth_df = pd.concat([truth_df, pd.DataFrame([{
        "request_id": "N/A", "anomaly_type": "bottleneck_approver",
        "detail": f"{BOTTLENECK_APPROVER}, median wait x{BOTTLENECK_MULTIPLIER}",
    }])], ignore_index=True)

    # 4) Make raw files messy, then save
    raw_req, raw_step = inject_dirt(req_df, step_df)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_req.to_csv(RAW_DIR / "approval_requests.csv", index=False)
    raw_step.to_csv(RAW_DIR / "approval_steps.csv", index=False)
    truth_df.to_csv(TRUTH_PATH, index=False)

    print(f"Requests: {len(raw_req)}   Steps: {len(raw_step)}")
    print(f"Rejection rate: {(req_df['final_status'] == 'Rejected').mean():.1%}")
    print(truth_df["anomaly_type"].value_counts().to_string())
    print("Saved to", RAW_DIR)


if __name__ == "__main__":
    main()