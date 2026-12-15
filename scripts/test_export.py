import io
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

module = runpy.run_path(str(Path(__file__).with_name("export-public-gateway-config.py")))
export = module["export"]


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

    def test_scoped_reads(self):
        with patch("urllib.request.urlopen", side_effect=lambda *a, **kw: io.BytesIO(b'{"resources":[]}')) as get:
            list(module["fetch_resources"]("http://localhost:15000/"))
        self.assertEqual([c.args[0] for c in get.call_args_list],
                         ["http://localhost:15000/api/config/resources/" + kind
                          for kind in ("llm.model", "llm.provider", "modelCatalog")])

    def test_catalog_prices_and_custom_scope(self):
        catalog = self.rows[2]["value"]
        models = catalog["base"]["providers"]["demo"]["models"]
        models["unpriced"] = {"name": "unpriced"}
        models["audio"] = {"rates": {"perAudioMinute": "0.04", "newUnit": "1.0"}}
        models["tiered"] = {"tiers": [{"contextOver": 128, "serviceTier": "fast", "rates": {"input": "1"}}]}
        ucloud = module["UCLOUD"]
        catalog["custom"]["providers"]["ucloud"] = {"models": {
            ucloud: {"rates": {"input": "0.12"}, "note": "internal"},
            "internal": {"rates": {"input": "1"}},
        }}
        files = export(self.rows)
        data = files["model-catalog.json"]["resources"][0]["value"]
        self.assertNotIn("internal", str(data))
        self.assertNotIn("unpriced", str(data))
        self.assertEqual(data["custom"]["providers"]["ucloud"]["models"][ucloud], {"rates": {"input": "0.12"}})
        for name in ("audio", "tiered"):
            self.assertEqual(data["base"]["providers"]["demo"]["models"][name], models[name])
        self.assertEqual(export([r for f in files.values() for r in f["resources"]]), files)
