"""Step 3: clean the raw approval data, validate it, and quarantine bad records."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "clean"
QUARANTINE_DIR = ROOT / "data" / "quarantine"

VALID_DECISIONS = {"Approved", "Rejected"}


def load_raw():
    req = pd.read_csv(RAW_DIR / "approval_requests.csv",
                      parse_dates=["submitted_at", "completed_at"])
    stp = pd.read_csv(RAW_DIR / "approval_steps.csv",
                      parse_dates=["assigned_at", "decision_at"])
    return req, stp


def canonical_departments(s):
    """Map messy spellings ('FINANCE ', 'finance') to the most common clean spelling."""
    stripped = s.str.strip()
    key = stripped.str.upper()
    most_common = stripped.groupby(key).agg(lambda x: x.value_counts().index[0])
    return key.map(most_common)


def run_checks(req, stp):
    """Count offending rows per check. Runs BEFORE and AFTER cleaning."""
    return {
        "duplicate request_id rows": int(req["request_id"].duplicated().sum()),
        "missing amount": int(req["amount"].isna().sum()),
        "non-positive amount": int((req["amount"] <= 0).sum()),
        "invalid final_status": int((~req["final_status"].isin(VALID_DECISIONS)).sum()),
        "completed before submitted": int((req["completed_at"] < req["submitted_at"]).sum()),
        "non-canonical department text": int(
            (req["department"] != canonical_departments(req["department"])).sum()),
        "step decided before assigned": int((stp["decision_at"] < stp["assigned_at"]).sum()),
        "invalid step decision": int((~stp["decision"].isin(VALID_DECISIONS)).sum()),
        "steps with unknown request_id": int((~stp["request_id"].isin(req["request_id"])).sum()),
        "amount above 2,000,000": int((req["amount"] > 2_000_000).sum()),
    }


def clean(req, stp):
    req, stp = req.copy(), stp.copy()

    # 1) Safe fixes
    req["department"] = canonical_departments(req["department"])
    req = req.drop_duplicates(subset="request_id", keep="first")

    # 2) Find requests that are wrong and cannot be safely fixed
    bad = {}  # request_id -> list of reasons

    def flag(ids, reason):
        for rid in ids:
            bad.setdefault(rid, []).append(reason)

    flag(req.loc[req["amount"].isna(), "request_id"], "missing amount")
    flag(req.loc[req["amount"] <= 0, "request_id"], "non-positive amount")
    flag(req.loc[~req["final_status"].isin(VALID_DECISIONS), "request_id"], "invalid final_status")
    flag(req.loc[req["completed_at"] < req["submitted_at"], "request_id"], "completed before submitted")
    flag(stp.loc[stp["decision_at"] < stp["assigned_at"], "request_id"], "step decided before assigned")
    flag(stp.loc[~stp["decision"].isin(VALID_DECISIONS), "request_id"], "invalid step decision")
    flag(stp.loc[~stp["request_id"].isin(req["request_id"]), "request_id"], "step without matching request")

    quarantine = pd.DataFrame({
        "request_id": list(bad),
        "reasons": ["; ".join(reasons) for reasons in bad.values()],
    })

    # 3) Keep only good requests, and only the steps that belong to them
    req_clean = req[~req["request_id"].isin(bad)].reset_index(drop=True)
    stp_clean = stp[stp["request_id"].isin(req_clean["request_id"])].reset_index(drop=True)
    return req_clean, stp_clean, quarantine


def main():
    req_raw, stp_raw = load_raw()
    before = run_checks(req_raw, stp_raw)

    req_clean, stp_clean, quarantine = clean(req_raw, stp_raw)
    after = run_checks(req_clean, stp_clean)

    report = pd.DataFrame({"before_cleaning": before, "after_cleaning": after})
    print(report.to_string())
    print(f"\nRequests: {len(req_raw)} raw -> {len(req_clean)} clean, "
          f"{len(quarantine)} quarantined")
    print(f"Steps:    {len(stp_raw)} raw -> {len(stp_clean)} clean")

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)
    req_clean.to_csv(CLEAN_DIR / "approval_requests.csv", index=False)
    stp_clean.to_csv(CLEAN_DIR / "approval_steps.csv", index=False)
    quarantine.to_csv(QUARANTINE_DIR / "quarantined_requests.csv", index=False)
    report.to_csv(ROOT / "data" / "validation_report.csv")

    # Fail loudly if cleaning left any problem behind
    assert report["after_cleaning"].sum() == 0, "cleaning left issues behind"


if __name__ == "__main__":
    main()