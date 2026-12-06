# Weekly approval summary: 2026-03-02 to 2026-03-08

> Synthetic data. Summary written by: llm.

Volume increased to 121 requests this week from 102 last week.  
The rejection rate rose to 9.1 % from 7.8 %.  
Average cycle time fell to 0.92 days from 1.18 days.  
Flagged requests dropped to zero from five.  
The slowest approver overall is IT‑L2‑01, with a wait ratio of 3.81.  
All figures are from synthetic data.

## Source figures

```json
{
  "week_start": "2026-03-02",
  "week_end": "2026-03-08",
  "this_week": {
    "requests": 121,
    "total_amount_usd": 1421455,
    "rejection_rate_pct": 9.1,
    "avg_cycle_time_days": 0.92,
    "flagged_requests": 0,
    "flagged_by_type": {},
    "slowest_department": "IT",
    "slowest_department_avg_days": 2.05
  },
  "previous_week": {
    "requests": 102,
    "total_amount_usd": 1928852,
    "rejection_rate_pct": 7.8,
    "avg_cycle_time_days": 1.18,
    "flagged_requests": 5,
    "flagged_by_type": {
      "split_purchase": 5
    },
    "slowest_department": "Finance",
    "slowest_department_avg_days": 1.67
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
