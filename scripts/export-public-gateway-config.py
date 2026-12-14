#!/usr/bin/env python3
"""Export public model bindings, provider formats and reference prices only."""
import argparse
import json
import pathlib
import re
import sys
import urllib.request

FILES = {"llm.model": "models.json", "llm.provider": "providers.json",
         "modelCatalog": "model-catalog.json"}
# Only reviewed upstream endpoints are public. Never forward arbitrary URLs.
PUBLIC_URLS = {"https://opencode.ai/zen/go/v1", "https://openrouter.ai/api/v1",
               "https://api.typesafe.ai/v1", "https://api.modelverse.cn/v1"}


def label(value):
    if (not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_~:@+./*-]{1,200}", value)
            or re.search(r"sk-[\w-]{16,}|nc_ai_|hskey-|github_pat_|gh[pousr]_|\.v4\.chat\b|://|\b(?:\d+\.){3}\d+\b", value, re.I)):
        raise ValueError("unexpected identifier, export cancelled")
    return value


def provider(value):
    protocol = value["provider"]
    if isinstance(protocol, dict):
        formats = protocol["custom"]["formats"]
        protocol = {"custom": {"formats": [{"type": label(f["type"])} for f in formats]}}
    else:
        protocol = label(protocol)
    url = value.get("params", {}).get("baseUrl")
    return {"name": label(value["name"]), "provider": protocol,
            "params": {"baseUrl": url if url in PUBLIC_URLS else "<redacted>"} if url else {}}


def rates(source):
    result = {}
    for name, value in source.items():
        if name == "cacheWriteDetails":
            result[name] = rates(value)
        elif name in {"input", "output", "cacheRead", "cacheWrite", "inputAudio",
                      "outputAudio", "reasoning", "1h", "12h"}:
            if not re.fullmatch(r"\d+(?:\.\d+)?", str(value)):
                raise ValueError("invalid reference rate")
            result[name] = value
        else:
            raise ValueError("unknown rate type")
    return result


def price(model):
    result = {"rates": rates(model["rates"])}
    for tier in model.get("tiers", []):
        entry = {"rates": rates(tier["rates"])}
        if "contextOver" in tier and type(tier["contextOver"]) is int:
            entry["contextOver"] = tier["contextOver"]
        elif "serviceTier" in tier:
            entry["serviceTier"] = label(tier["serviceTier"])
        else:
            raise ValueError("unknown pricing tier")
        result.setdefault("tiers", []).append(entry)
    return result


def catalog(value):
    return {section: {"providers": {
        label(name): {"models": {label(key): price(model)
                                 for key, model in group["models"].items()}}
        for name, group in value[section]["providers"].items()}}
        for section in ("base", "custom")}


def export(resources):
    data = {kind: [] for kind in FILES}
    refs = set()
    for item in resources:
        if item["kind"] != "llm.model":
            continue
        model = item["value"]
        if model.get("visibility", "public") != "public":
            continue
        ref = label(model["provider"]["reference"])
        refs.add(ref)
        data["llm.model"].append({"id": label(item["id"]), "kind": "llm.model",
                                  "value": {"name": label(model["name"]), "provider": {"reference": ref}}})
    for item in resources:
        kind = item["kind"]
        if kind == "llm.provider" and item["id"] in refs:
            value = provider(item["value"])
        elif kind == "modelCatalog":
            value = catalog(item["value"])
        else:
            continue
        data[kind].append({"kind": kind, "id": label(item["id"]), "value": value})
    if (not refs or refs != {p["id"] for p in data["llm.provider"]}
            or len(data["modelCatalog"]) != 1
            or not data["modelCatalog"][0]["value"]["base"]["providers"]):
        raise ValueError("incomplete snapshot")
    return {FILES[kind]: {"resources": sorted(rows, key=lambda row: row["id"])}
            for kind, rows in data.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway", default="http://127.0.0.1:15000")
    parser.add_argument("--out", type=pathlib.Path)
    parser.add_argument("--snapshot", type=pathlib.Path, help="validate a previously exported public snapshot")
    parser.add_argument("--stdout", action="store_true", help="emit one sanitized snapshot")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    if not (args.stdout or args.out or args.check_only):
        parser.error("choose --out, --stdout or --check-only")
    if args.snapshot:
        snapshot = json.loads(args.snapshot.read_bytes())
        files = export(snapshot["resources"])
    else:
        with urllib.request.urlopen(args.gateway.rstrip("/") + "/api/config/resources", timeout=30) as response:
            files = export(json.load(response)["resources"])
    sanitized = {"resources": [row for file in files.values() for row in file["resources"]]}
    if args.snapshot and snapshot != sanitized:
        raise ValueError("snapshot does not match public schema")
    if args.stdout:
        json.dump(sanitized, sys.stdout, ensure_ascii=False, sort_keys=True)
        return
    for filename, payload in files.items():
        print(filename, len(payload["resources"]))
        if not args.check_only:
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / filename).write_text(json.dumps(payload, ensure_ascii=False, indent=2,
                                                       sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
