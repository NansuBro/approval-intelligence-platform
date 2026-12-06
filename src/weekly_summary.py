"""Step 5b: weekly insight summary. pandas computes every number; the LLM only writes prose."""
import argparse
import json
from pathlib import Path

import pandas as pd

from llm_client import LLMError, chat

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "dashboard"
OUT = ROOT / "reports"

SYSTEM = """You write a short weekly summary for a procurement operations manager.
Use ONLY the numbers in the FACTS JSON. Do not calculate new figures, guess causes or
add outside knowledge. Write 4 to 6 sentences covering: volume, rejection rate and cycle
time compared with the previous week (say whether each went up or down), flagged
requests, and the slowest approver. End with: "All figures are from synthetic data."
If a change is under 1 percentage point or under 5%, say it is roughly unchanged. """


def week_facts(req, start):
    end = start + pd.Timedelta(days=7)
    w = req[(req["submitted_at"] >= start) & (req["submitted_at"] < end)]
    if w.empty:
        return {"requests": 0}
    flagged = w.loc[w["is_flagged"] == 1, "anomaly_type"].value_counts()
    by_dept = w.groupby("department")["cycle_time_days"].mean()
    return {
        "requests": int(len(w)),
        "total_amount_usd": int(round(float(w["amount"].sum()))),
        "rejection_rate_pct": round(float((w["final_status"] == "Rejected").mean() * 100), 1),
        "avg_cycle_time_days": round(float(w["cycle_time_days"].mean()), 2),
        "flagged_requests": int(w["is_flagged"].sum()),
        "flagged_by_type": {k: int(v) for k, v in flagged.items()},
        "slowest_department": str(by_dept.idxmax()),
        "slowest_department_avg_days": round(float(by_dept.max()), 2),
    }


def build_facts(week_start=None):
    req = pd.read_csv(DATA / "requests.csv", parse_dates=["submitted_at", "completed_at"])
    appr = pd.read_csv(DATA / "approvers.csv")
    if week_start is None:  # latest complete Monday-Sunday week in the data
        last = req["submitted_at"].max().normalize()
        start = last - pd.Timedelta(days=last.weekday()) - pd.Timedelta(days=7)
    else:
        start = pd.Timestamp(week_start)
    top = appr.sort_values("ratio", ascending=False).iloc[0]
    return {
        "week_start": str(start.date()),
        "week_end": str((start + pd.Timedelta(days=6)).date()),
        "this_week": week_facts(req, start),
        "previous_week": week_facts(req, start - pd.Timedelta(days=7)),
        "bottleneck_approvers": appr.loc[appr["flagged"], "approver_id"].tolist(),
        "slowest_approver_overall": {"approver_id": str(top["approver_id"]),
                                     "wait_ratio_vs_peers": round(float(top["ratio"]), 2)},
        "data_is_synthetic": True,
    }


def template_summary(f):
    t, p = f["this_week"], f["previous_week"]
    if not t["requests"]:
        return "No requests were submitted this week."
    s = f["slowest_approver_overall"]
    return (f"Week {f['week_start']} to {f['week_end']}: {t['requests']} requests "
            f"({p.get('requests', 0)} the week before), {t['rejection_rate_pct']}% rejected, "
            f"average cycle time {t['avg_cycle_time_days']} days. {t['flagged_requests']} requests "
            f"were flagged. Slowest approver versus peers: {s['approver_id']} "
            f"({s['wait_ratio_vs_peers']}x). All figures are from synthetic data.")


def write_summary(facts):
    try:
        text = chat([{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": "FACTS:\n" + json.dumps(facts)}])
        return text.strip(), "llm"
    except LLMError:
        return template_summary(facts), "template"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--week-start", help="a Monday, YYYY-MM-DD (default: latest complete week)")
    facts = build_facts(parser.parse_args().week_start)
    text, source = write_summary(facts)

    OUT.mkdir(exist_ok=True)
    path = OUT / f"weekly_summary_{facts['week_start']}.md"
    path.write_text(
        f"# Weekly approval summary: {facts['week_start']} to {facts['week_end']}\n\n"
        f"> Synthetic data. Summary written by: {source}.\n\n{text}\n\n"
        f"## Source figures\n\n```json\n{json.dumps(facts, indent=2)}\n```\n",
        encoding="utf-8")
    print(f"Saved {path}\n\n{text}")


if __name__ == "__main__":
    main()