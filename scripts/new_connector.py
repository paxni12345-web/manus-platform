"""Scaffold a new spec-driven connector from OpenAPI 3.x or Postman v2.1.

Usage:
    python scripts/new_connector.py --id my_api --source openapi.yaml \\
        --out packages/connectors_ext
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from packages.connectors.spec_engine.risk_policy import minimum_risk_for_tool
from packages.connectors.spec_engine.schema import parse_spec_yaml
from packages.connectors.spec_engine.spec_lint import lint_spec
from packages.contracts.tool import RiskLevel

_SAFE_NAME_RE = re.compile(r"[^a-z0-9_]+")


def _slugify(value: str) -> str:
    cleaned = _SAFE_NAME_RE.sub("_", value.lower()).strip("_")
    return cleaned or "operation"


def _from_openapi(doc: dict[str, Any], connector_id: str) -> dict[str, Any]:
    info = doc.get("info") or {}
    servers = doc.get("servers") or [{}]
    base_url = str(servers[0].get("url") or "https://api.example.com")
    if base_url.startswith("/"):
        base_url = "https://api.example.com"

    tools: list[dict[str, Any]] = []
    paths = doc.get("paths") or {}
    for path, methods in paths.items():
        if not isinstance(methods, dict):
            continue
        for method, op in methods.items():
            upper = method.upper()
            if upper not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                continue
            if not isinstance(op, dict):
                continue
            op_id = op.get("operationId") or f"{upper.lower()}_{path}"
            tool_name = _slugify(str(op_id))
            desc = str(op.get("summary") or op.get("description") or tool_name)
            min_risk = minimum_risk_for_tool(upper, name=tool_name, path=str(path))
            tool_dict: dict[str, Any] = {
                "name": tool_name,
                "description": desc,
                "method": upper,
                "path": str(path),
                "risk": min_risk.value,
            }
            if min_risk == RiskLevel.high:
                tool_dict["requires_approval"] = True
            tools.append(tool_dict)

    return {
        "spec_version": "1.0",
        "id": connector_id,
        "name": str(info.get("title") or connector_id),
        "description": str(info.get("description") or f"Connector for {connector_id}"),
        "category": "general",
        "mode": "http",
        "base_url": base_url,
        "auth": {
            "type": "api_key",
            "placement": "header",
            "header_name": "Authorization",
        },
        "tools": tools,
    }


def _from_postman(doc: dict[str, Any], connector_id: str) -> dict[str, Any]:
    info = doc.get("info") or {}
    tools: list[dict[str, Any]] = []
    base_url = "https://api.example.com"

    for item in doc.get("item") or []:
        req = item.get("request") or {}
        if not isinstance(req, dict):
            continue
        method = str(req.get("method") or "GET").upper()
        if method not in {"GET", "POST", "PUT", "PATCH", "DELETE"}:
            method = "GET"
        url_obj = req.get("url") or {}
        raw_url = url_obj.get("raw") if isinstance(url_obj, dict) else str(url_obj)
        path = (
            "/" + "/".join(url_obj.get("path") or [])
            if isinstance(url_obj, dict)
            else "/"
        )
        if isinstance(raw_url, str) and raw_url.startswith("https://"):
            parts = raw_url.split("/", 3)
            if len(parts) >= 3:
                base_url = "/".join(parts[:3])
        tool_name = _slugify(str(item.get("name") or f"{method}_{path}"))
        min_risk = minimum_risk_for_tool(method, name=tool_name, path=path)
        entry: dict[str, Any] = {
            "name": tool_name,
            "description": str(item.get("name") or tool_name),
            "method": method,
            "path": path or "/",
            "risk": min_risk.value,
        }
        if min_risk == RiskLevel.high:
            entry["requires_approval"] = True
        tools.append(entry)

    return {
        "spec_version": "1.0",
        "id": connector_id,
        "name": str(info.get("name") or connector_id),
        "description": str(info.get("description") or f"Connector for {connector_id}"),
        "category": "general",
        "mode": "http",
        "base_url": base_url,
        "auth": {
            "type": "api_key",
            "placement": "header",
            "header_name": "Authorization",
        },
        "tools": tools,
    }


def scaffold_connector(
    *,
    connector_id: str,
    source_path: Path,
    out_root: Path,
) -> Path:
    """Generate spec.yaml, recorded.json, README.md, and test file for a connector."""
    raw_text = source_path.read_text(encoding="utf-8")
    if source_path.suffix.lower() == ".json":
        doc = json.loads(raw_text)
    else:
        doc = yaml.safe_load(raw_text)
    if not isinstance(doc, dict):
        raise ValueError(f"Source file {source_path} must be a JSON/YAML object")

    if "openapi" in doc or "paths" in doc:
        spec_dict = _from_openapi(doc, connector_id)
    elif "item" in doc:
        spec_dict = _from_postman(doc, connector_id)
    else:
        raise ValueError(
            "Unsupported source format: expected OpenAPI 3.x or Postman v2.1"
        )

    spec_yaml = yaml.safe_dump(spec_dict, sort_keys=False)
    parsed = parse_spec_yaml(spec_yaml, source=f"{connector_id}/spec.yaml")

    target_dir = out_root / connector_id
    fixtures_dir = target_dir / "fixtures"
    tests_dir = target_dir / "tests"
    fixtures_dir.mkdir(parents=True, exist_ok=True)
    tests_dir.mkdir(parents=True, exist_ok=True)

    (target_dir / "spec.yaml").write_text(spec_yaml, encoding="utf-8")
    (target_dir / "README.md").write_text(
        f"# {parsed.name}\n\n{parsed.description}\n", encoding="utf-8"
    )

    first_tool = parsed.tools[0] if parsed.tools else None
    sample_cases: list[dict[str, Any]] = []
    if first_tool is not None:
        base = parsed.base_url.rstrip("/")
        path = (
            first_tool.path
            if first_tool.path.startswith("/")
            else f"/{first_tool.path}"
        )
        sample_cases.append(
            {
                "name": f"smoke_{first_tool.name}",
                "tool": first_tool.name,
                "args": {},
                "http_mocks": [
                    {
                        "method": first_tool.method,
                        "url": f"{base}{path}",
                        "status_code": 200,
                        "json": {"ok": True},
                    }
                ],
                "expect": {"contains": "ok"},
            }
        )
    (fixtures_dir / "recorded.json").write_text(
        json.dumps({"cases": sample_cases}, indent=2), encoding="utf-8"
    )
    (tests_dir / f"test_{connector_id}.py").write_text(
        '"""Generated connector fixture test."""\n\n'
        "from __future__ import annotations\n\n"
        "from pathlib import Path\n\n"
        "from packages.connectors.spec_engine.fixture_runner import (\n"
        "    run_recorded_fixtures,\n"
        ")\n"
        "from packages.connectors.spec_engine.loader import load_spec\n\n\n"
        f"async def test_{connector_id}_fixtures() -> None:\n"
        "    root = Path(__file__).resolve().parents[1]\n"
        '    spec = load_spec(root / "spec.yaml")\n'
        '    fixtures = root / "fixtures" / "recorded.json"\n'
        "    result = await run_recorded_fixtures(spec, fixtures)\n"
        "    assert result.ok\n",
        encoding="utf-8",
    )

    lint = lint_spec(parsed, connector_dir=target_dir)
    if not lint.ok:
        msgs = "; ".join(err.message for err in lint.errors)
        raise ValueError(f"Generated spec failed lint: {msgs}")
    return target_dir


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for scaffolding a new connector."""
    parser = argparse.ArgumentParser(description="Scaffold a spec-driven connector")
    parser.add_argument("--id", required=True, help="Connector ID (snake_case)")
    parser.add_argument("--source", required=True, help="OpenAPI or Postman file path")
    parser.add_argument(
        "--out",
        default="packages/connectors_ext",
        help="Output root directory",
    )
    ns = parser.parse_args(argv)
    out = scaffold_connector(
        connector_id=ns.id,
        source_path=Path(ns.source),
        out_root=Path(ns.out),
    )
    print(f"Scaffolded connector at {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
