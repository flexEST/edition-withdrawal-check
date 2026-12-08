import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
EXAMPLE = ROOT / "examples" / "review.json"


class AuditCLI(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def call(self, raw=None):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.json"
            path.write_text(json.dumps(self.data) if raw is None else raw, encoding="utf-8")
            return subprocess.run([sys.executable, str(ROOT / "audit.py"), str(path)],
                                  text=True, capture_output=True, check=False)

    def verify(self, code):
        run = self.call()
        self.assertEqual(run.returncode, code, run.stderr)
        self.assertEqual(run.stderr, "")
        return json.loads(run.stdout)

    def test_sample_reviews_locale_link_alias_shared_cover_and_partial_search(self):
        report = self.verify(1)
        epub, cover, alias, gap = report["findings"]
        self.assertEqual(report["verdict"], "review")
        self.assertEqual((epub["kind"], epub["withdrawn"]),
                         ("withdrawn_reference_live", ["north-atlas.fr.2024"]))
        self.assertEqual(cover["kind"], "shared_asset_review")
        self.assertEqual(cover["retained"], ["north-atlas.en.2025"])
        self.assertEqual(alias["kind"], "alias_collision_review")
        self.assertEqual(gap, {"kind": "incomplete_scan", "surface": "search", "status": "partial"})

    def test_clear_when_only_retained_edition_is_live(self):
        self.data["coverage"][-1]["status"] = "complete"
        self.data["references"] = self.data["references"][:2]
        self.assertEqual(self.verify(0)["findings"], [])

    def test_missing_and_failed_are_distinct(self):
        self.data["references"] = []
        self.data["coverage"].pop()
        self.data["coverage"][-1]["status"] = "failed"
        self.assertEqual([f["status"] for f in self.verify(1)["findings"]], ["failed", "missing"])

    def test_shared_is_simple_blocker_if_all_owners_withdrawn(self):
        self.data["withdraw"].append("north-atlas.en.2025")
        findings = {f.get("ref"): f for f in self.verify(1)["findings"]}
        for location in ("hero-latest", "landing-latest"):
            self.assertEqual(findings[location]["kind"], "withdrawn_reference_live")
            self.assertEqual(findings[location]["retained"], [])

    def test_unknown_live_reference_prevents_clear(self):
        self.data["references"][1]["value"] = "missing-edition"
        self.assertEqual(self.verify(1)["findings"][0]["kind"], "unknown_live_reference")

    def test_duplicate_location_is_malformed(self):
        self.data["references"].append(self.data["references"][0])
        result = self.call()
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicate location", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_duplicate_json_keys_are_malformed(self):
        result = self.call('{"withdraw":[],"withdraw":[]}')
        self.assertEqual(result.returncode, 2)
        self.assertIn("duplicate JSON field", result.stderr)

    def test_unknown_withdrawal_is_malformed(self):
        self.data["withdraw"].append("typo")
        result = self.call()
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown edition: typo", result.stderr)

    def test_output_invariant_under_input_order(self):
        expected = self.call().stdout
        for value in self.data.values():
            value.reverse()
        self.assertEqual(self.call().stdout, expected)


if __name__ == "__main__":
    unittest.main()
