# Reliability audit result

Fixture: **synthetic-basketball-snapshot-v1**  
Evaluation time: **2026-08-24T18:00:00+00:00**  
Freshness threshold: **15 minutes**

| Provider | Records | Event coverage | Fresh records | Valid prices | Duplicate markets | Unmatched identities |
|---|---:|---:|---:|---:|---:|---:|
| East | 3 | 60% | 100% | 100% | 0 | 0 |
| North | 5 | 100% | 80% | 80% | 0 | 0 |
| South | 5 | 60% | 80% | 100% | 1 | 1 |

## Interpretation

Coverage, freshness, identity, and price validity are separate questions. A provider can cover every scheduled event while still serving stale or malformed records; collapsing these checks into one score would hide the failure mode.

This report uses a deliberately imperfect synthetic snapshot. It contains aliases, a start-time offset, stale observations, an invalid American price, a duplicate market record, incomplete provider coverage, and one event that cannot be matched to the canonical schedule.

## Reproduce it

```bash
python reliability.py --fixture fixtures/provider_snapshot.json --as-of 2026-08-24T18:00:00Z
```

The command rewrites `results/latest.json` and this report. No production provider payloads, licensed odds, customer records, model logic, or private schemas are included.
