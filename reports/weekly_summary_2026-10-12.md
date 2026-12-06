# Weekly approval summary: 2026-10-12 to 2026-10-18

> Synthetic data. Summary written by: llm.

Volume increased to 127 requests this week from 109 last week.  
The rejection rate rose to 3.9 % from 3.7 %.  
Average cycle time climbed to 0.98 days from 0.92 days.  
Flagged requests jumped to 4, including 2 skipped‑level and 2 split‑purchase flags.  
The slowest approver remains IT‑L2‑01, with a wait ratio of 3.81.  
All figures are from synthetic data.

## Source figures

```json
{
  "week_start": "2026-10-12",
  "week_end": "2026-10-18",
  "this_week": {
    "requests": 127,
    "total_amount_usd": 3188403,
    "rejection_rate_pct": 3.9,
    "avg_cycle_time_days": 0.98,
    "flagged_requests": 4,
    "flagged_by_type": {
      "skipped_level": 2,
      "split_purchase": 2
    },
    "slowest_department": "IT",
    "slowest_department_avg_days": 1.48
  },
  "previous_week": {
    "requests": 109,
    "total_amount_usd": 2124914,
    "rejection_rate_pct": 3.7,
    "avg_cycle_time_days": 0.92,
    "flagged_requests": 1,
    "flagged_by_type": {
      "skipped_level": 1
    },
    "slowest_department": "IT",
    "slowest_department_avg_days": 1.46
  },
  "bottleneck_approvers": [
    "IT-L2-01"
  ],
  "slowest_approver_overall": {
    "approver_id": "IT-L2-01",
    "wait_ratio_vs_peers": 3.81
  },
  "data_is_synthetic": true
}
```
