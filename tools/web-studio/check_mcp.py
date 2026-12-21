"""Round-trip all six blueprint records and the example through a public stdio host."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from artwork import RED, coastline
from bundle import HERE, require, strings

IDS = (
    "saas-flagship-launch",
    "b2b-enterprise-solution",
    "agency-commercial-redesign",
    "ai-workspace-pricing-hub",
    "single-product-commerce",
    "local-premium-booking",
)


def blueprints():
    rows = json.loads((HERE / "blueprints.json").read_bytes())
    require([r["id"] for r in rows] == list(IDS), "Expected the six studio blueprints")
    for row in rows:
        strings(row, "name", "description", "useCases")
        spec = row["pattern"]
        strings(spec, "action", "mobile", "palette", "typography")
        for key in ("inputs", "sequence", "interactions", "avoid"):
            values = spec[key]
            require(
                isinstance(values, list)
                and values
                and all(isinstance(v, str) and v.strip() for v in values),
                f"Missing {key}",
            )
    return rows


def check(binary):
    # Native documents can carry a brief on a text layer. No design-library
    # extension or host registration is required for this integration check.
    _, doc = coastline(RED)
    expected = {}
    for i, row in enumerate(blueprints()):
        key = row["id"]
        expected[key] = json.dumps(row, ensure_ascii=False)
        doc["children"].append(
            {
                "type": "text",
                "name": key,
                "id": key,
                "content": expected[key],
                "x": 1500,
                "y": i * 240,
                "width": 900,
                "height": 220,
                "fontSize": 12,
            }
        )
    messages = [
        {
            "id": 0,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "studio-check", "version": "1"},
            },
        },
        {"method": "notifications/initialized"},
        {
            "id": 1,
            "method": "tools/call",
            "params": {"name": "batch_get", "arguments": {"nodeIds": [*IDS, "Sun"]}},
        },
    ]
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "example.op"
        original = json.dumps(doc, ensure_ascii=False).encode()
        path.write_bytes(original)
        run = subprocess.run(
            [binary.resolve(), "--mcp", path],
            check=True,
            timeout=60,
            text=True,
            capture_output=True,
            input="".join(json.dumps({"jsonrpc": "2.0", **m}) + "\n" for m in messages),
        )
        require(path.read_bytes() == original, "Host modified the test document")
    replies = {r["id"]: r for r in map(json.loads, run.stdout.splitlines())}
    result = replies[1]["result"]
    require(not result.get("isError"), "batch_get rejected the fixture")
    nodes = json.loads(result["content"][0]["text"])["nodes"]
    by_id = {node["id"]: node for node in nodes}
    for key, value in expected.items():
        require(by_id[key]["content"] == value, f"Changed blueprint {key}")
    require(
        by_id["Sun"]["type"] == "ellipse" and by_id["Sun"]["fill"][0]["color"] == RED,
        "Missing editable sun",
    )
    return {"blueprints": list(expected), "sampleLayer": "Sun", "inputUnchanged": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, help="Path to op-host-web-server")
    print(json.dumps(check(parser.parse_args().binary)))
