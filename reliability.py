#!/usr/bin/env python3
"""Audit provider snapshots for coverage, freshness, identity, and quote quality."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ALIASES = {
    "la lakers": "los angeles lakers",
    "l a lakers": "los angeles lakers",
    "ny knicks": "new york knicks",
    "gs warriors": "golden state warriors",
    "boston celtics": "boston celtics",
}


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def normalize_name(value: str) -> str:
    compact = re.sub(r"[^a-z0-9 ]+", " ", value.lower())
    compact = " ".join(compact.split())
    return ALIASES.get(compact, compact)


def resolve_event(record: dict[str, Any], schedule: list[dict[str, Any]], tolerance_minutes: int = 10) -> tuple[str | None, str]:
    candidates = []
    starts_at = parse_time(record["starts_at"])
    for event in schedule:
        if record["sport"] != event["sport"]:
            continue
        if normalize_name(record["home"]) != normalize_name(event["home"]):
            continue
        if normalize_name(record["away"]) != normalize_name(event["away"]):
            continue
        delta_minutes = abs((starts_at - parse_time(event["starts_at"])).total_seconds()) / 60
        if delta_minutes <= tolerance_minutes:
            candidates.append(event["canonical_event_id"])
    if not candidates:
        return None, "unmatched"
    if len(candidates) > 1:
        return None, "ambiguous"
    return candidates[0], "matched"


def is_fresh(record: dict[str, Any], as_of: datetime, max_age_minutes: int) -> bool:
    age = (as_of - parse_time(record["observed_at"])).total_seconds() / 60
    return 0 <= age <= max_age_minutes


def valid_american_odds(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    return -10000 <= value <= -101 or 100 <= value <= 10000


def audit(snapshot: dict[str, Any], as_of: datetime, max_age_minutes: int = 15) -> dict[str, Any]:
    schedule = snapshot["schedule"]
    expected_ids = {event["canonical_event_id"] for event in schedule}
    provider_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    unmatched: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []

    for raw in snapshot["quotes"]:
        canonical_id, status = resolve_event(raw, schedule)
        row = dict(raw)
        row["canonical_event_id"] = canonical_id
        row["identity_status"] = status
        row["fresh"] = is_fresh(raw, as_of, max_age_minutes)
        row["valid_odds"] = valid_american_odds(raw.get("american_odds"))
        provider_rows[raw["provider"]].append(row)
        if status == "unmatched":
            unmatched.append({"provider": raw["provider"], "provider_event_id": raw["provider_event_id"]})
        elif status == "ambiguous":
            ambiguous.append({"provider": raw["provider"], "provider_event_id": raw["provider_event_id"]})

    providers = []
    for provider, rows in sorted(provider_rows.items()):
        matched = [row for row in rows if row["identity_status"] == "matched"]
        covered = {row["canonical_event_id"] for row in matched}
        keys = [
            (row["canonical_event_id"], row["market"], row["selection"])
            for row in matched
        ]
        duplicates = len(keys) - len(set(keys))
        providers.append({
            "provider": provider,
            "records": len(rows),
            "matched_records": len(matched),
            "coverage": {
                "events_present": len(covered),
                "events_expected": len(expected_ids),
                "pct": round(100 * len(covered) / len(expected_ids), 2) if expected_ids else 0.0,
                "missing_event_ids": sorted(expected_ids - covered),
            },
            "freshness": {
                "fresh_records": sum(row["fresh"] for row in rows),
                "pct": round(100 * sum(row["fresh"] for row in rows) / len(rows), 2),
            },
            "quote_validity": {
                "valid_records": sum(row["valid_odds"] for row in rows),
                "pct": round(100 * sum(row["valid_odds"] for row in rows) / len(rows), 2),
            },
            "duplicate_market_records": duplicates,
            "unmatched_records": sum(row["identity_status"] == "unmatched" for row in rows),
            "ambiguous_records": sum(row["identity_status"] == "ambiguous" for row in rows),
        })

    return {
        "schema_version": 1,
        "fixture_id": snapshot["fixture_id"],
        "as_of": as_of.isoformat(),
        "freshness_threshold_minutes": max_age_minutes,
        "expected_events": len(expected_ids),
        "providers": providers,
        "identity_exceptions": {"unmatched": unmatched, "ambiguous": ambiguous},
    }


def render_report(result: dict[str, Any]) -> str:
    rows = []
    for provider in result["providers"]:
        rows.append(
            f'| {provider["provider"]} | {provider["records"]} | {provider["coverage"]["pct"]:.0f}% | '
            f'{provider["freshness"]["pct"]:.0f}% | {provider["quote_validity"]["pct"]:.0f}% | '
            f'{provider["duplicate_market_records"]} | {provider["unmatched_records"]} |'
        )
    return f"""# Reliability audit result

Fixture: **{result['fixture_id']}**  
Evaluation time: **{result['as_of']}**  
Freshness threshold: **{result['freshness_threshold_minutes']} minutes**

| Provider | Records | Event coverage | Fresh records | Valid prices | Duplicate markets | Unmatched identities |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Interpretation

Coverage, freshness, identity, and price validity are separate questions. A provider can cover every scheduled event while still serving stale or malformed records; collapsing these checks into one score would hide the failure mode.

This report uses a deliberately imperfect synthetic snapshot. It contains aliases, a start-time offset, stale observations, an invalid American price, a duplicate market record, incomplete provider coverage, and one event that cannot be matched to the canonical schedule.

## Reproduce it

```bash
python reliability.py --fixture fixtures/provider_snapshot.json --as-of 2026-08-24T18:00:00Z
```

The command rewrites `results/latest.json` and this report. No production provider payloads, licensed odds, customer records, model logic, or private schemas are included.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path("fixtures/provider_snapshot.json"))
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--max-age-minutes", type=int, default=15)
    parser.add_argument("--output", type=Path, default=Path("results/latest.json"))
    args = parser.parse_args()
    snapshot = json.loads(args.fixture.read_text(encoding="utf-8"))
    result = audit(snapshot, parse_time(args.as_of), args.max_age_minutes)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    Path("REPORT.md").write_text(render_report(result), encoding="utf-8")
    print(f"wrote {args.output} and REPORT.md")


if __name__ == "__main__":
    main()
