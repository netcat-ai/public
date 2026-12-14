import runpy
import unittest
from pathlib import Path

export = runpy.run_path(str(Path(__file__).with_name("export-public-gateway-config.py")))["export"]


def resource(kind, name, **value):
    return {"kind": kind, "id": name, "value": value}


class PublicExport(unittest.TestCase):
    def setUp(self):
        self.rows = [
            resource("llm.model", "one", provider={"reference": "demo"}),
            resource("llm.provider", "demo", provider="openai", defaults={"auth": {"key": "sensitive"}},
                     params={"baseUrl": "https://internal.example.invalid", "apiKey": "sensitive"}),
            resource("modelCatalog", "default", base={"providers": {"demo": {"models": {
                "one": {"rates": {"input": "1.2", "output": "3"}, "note": "sensitive"}}}}},
                     custom={"providers": {}}),
        ]
        for row in self.rows[:2]:
            row["value"]["name"] = row["id"]

    def test_visibility_and_reprojection(self):
        rows = self.rows + [resource("traffic.gateway", "sensitive"), resource("llm.apiKey", "sensitive"),
                            resource("llm.model", "sensitive", visibility="internal"),
                            resource("llm.provider", "sensitive")]
        files = export(rows)
        self.assertNotIn("sensitive", str(files))
        self.assertNotIn("internal.example", str(files))
        self.assertEqual(len(files["models.json"]["resources"]), 1)
        self.assertEqual(export([r for f in files.values() for r in f["resources"]]), files)

    def test_incomplete_and_invalid(self):
        with self.assertRaises(ValueError):
            export(self.rows[1:])
        self.rows[0]["value"]["name"] = "https://private.invalid"
        with self.assertRaises(ValueError):
            export(self.rows)
