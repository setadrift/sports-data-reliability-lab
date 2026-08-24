# Sports-data reliability lab

A clean-room example of the checks I use when a product depends on multiple external data providers: **coverage, freshness, event identity, duplicate markets, and quote validity**.

The central idea is simple: a feed can be online and still be unusable. Availability does not prove freshness; coverage does not prove correct identity; and a valid JSON response does not prove valid prices.

## Current synthetic result

See [REPORT.md](REPORT.md) and [results/latest.json](results/latest.json). The fixture intentionally contains separate failure modes so the audit cannot hide them inside one reliability score.

```bash
python -m unittest discover -s tests -v
python reliability.py \
  --fixture fixtures/provider_snapshot.json \
  --as-of 2026-08-24T18:00:00Z
```

No external packages or credentials are required.

## What the rig checks

1. **Canonical identity** — provider records are matched to a canonical schedule using normalized team names and a bounded start-time tolerance.
2. **Coverage** — distinct matched events are compared with the expected schedule.
3. **Freshness** — each observation is evaluated against an explicit age threshold.
4. **Quote validity** — malformed American prices are rejected rather than silently coerced.
5. **Duplicate markets** — repeated provider/event/market/selection records are surfaced.
6. **Exceptions** — unmatched and ambiguous identities remain visible for review.

## Why the data is synthetic

This repository demonstrates production-derived reliability patterns without exposing THE LINEUP's code, licensed provider payloads, market strategy, model weights, database schema, customers, or infrastructure. The providers and events in the fixture are invented. The implementation was written as a standalone public example with fresh Git history.

## What I would add for a live system

- Provider-specific adapters and schema contracts
- Append-only observation storage
- Source payload hashes and lineage
- Alerting based on sport and market-specific service levels
- Replay against historical incidents
- Cross-provider disagreement measures
- Separate readiness gates for APIs, workers, and user-facing reads

Built by [Duncan Anderson](https://www.duncananderson.ca/), founder of [THE LINEUP](https://www.thelineup.pro/).

## License

MIT. The synthetic fixture may be reused freely.
