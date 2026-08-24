import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from reliability import audit, normalize_name, resolve_event, valid_american_odds


FIXTURE = Path(__file__).parents[1] / "fixtures" / "provider_snapshot.json"


class ReliabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_alias_normalization(self):
        self.assertEqual(normalize_name("NY Knicks"), "new york knicks")
        self.assertEqual(normalize_name("L.A. Lakers"), "los angeles lakers")

    def test_start_time_tolerance_and_aliases_resolve(self):
        record = self.snapshot["quotes"][1]
        event_id, status = resolve_event(record, self.snapshot["schedule"])
        self.assertEqual((event_id, status), ("evt-002", "matched"))

    def test_american_price_validation(self):
        self.assertTrue(valid_american_odds(-101))
        self.assertTrue(valid_american_odds(100))
        self.assertFalse(valid_american_odds(95))
        self.assertFalse(valid_american_odds("+120"))

    def test_fixture_exposes_distinct_failure_modes(self):
        result = audit(self.snapshot, datetime(2026, 8, 24, 18, tzinfo=timezone.utc))
        by_name = {provider["provider"]: provider for provider in result["providers"]}
        self.assertEqual(by_name["North"]["coverage"]["pct"], 100.0)
        self.assertLess(by_name["North"]["freshness"]["pct"], 100.0)
        self.assertEqual(by_name["South"]["duplicate_market_records"], 1)
        self.assertEqual(by_name["South"]["unmatched_records"], 1)
        self.assertEqual(by_name["East"]["coverage"]["pct"], 60.0)


if __name__ == "__main__":
    unittest.main()
