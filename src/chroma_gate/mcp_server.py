"""Minimal stdio JSON-RPC 2.0 MCP server with no external dependencies."""

from __future__ import annotations

import json
import sys
from typing import Any

from .auditor import audit_path
from .color_math import apca_contrast, apca_tier, parse_color, suggest_fixed_fg, wcag_contrast
from .palettes import curated_palettes

TOOLS = [
    {"name": "check_color_contrast", "description": "Check APCA and WCAG contrast for two colors.", "inputSchema": {"type": "object", "properties": {"fg": {"type": "string"}, "bg": {"type": "string"}}, "required": ["fg", "bg"]}},
    {"name": "audit_ui_code", "description": "Audit a local UI source path for color and UI anti-patterns.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "list_curated_palettes", "description": "List ten curated editorial palettes and computed metrics.", "inputSchema": {"type": "object", "properties": {}}},
]


def _result(value: Any) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(value, indent=2)}]}


def handle(request: dict[str, Any]) -> dict[str, Any]:
    method, request_id = request.get("method"), request.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "chroma-gate", "version": "0.1.0"}}}
    if method == "notifications/initialized":
        return {}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = request.get("params", {})
        name, arguments = params.get("name"), params.get("arguments", {})
        if name == "check_color_contrast":
            fg, bg = parse_color(arguments.get("fg", "")), parse_color(arguments.get("bg", ""))
            if fg is None or bg is None:
                raise ValueError("fg and bg must be valid colors")
            lc, ratio = apca_contrast(fg, bg), wcag_contrast(fg, bg)
            return {"jsonrpc": "2.0", "id": request_id, "result": _result({"apca_lc": round(lc, 2), "tier": apca_tier(lc), "wcag_ratio": round(ratio, 2), "suggested_fg": suggest_fixed_fg(fg, bg)})}
        if name == "audit_ui_code":
            return {"jsonrpc": "2.0", "id": request_id, "result": _result([finding.to_dict() for finding in audit_path(arguments.get("path", "."))])}
        if name == "list_curated_palettes":
            return {"jsonrpc": "2.0", "id": request_id, "result": _result(curated_palettes())}
        raise ValueError(f"unknown tool: {name}")
    if request_id is not None:
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {}


def run_server() -> int:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            response = handle(json.loads(line))
        except Exception as exc:  # JSON-RPC must remain alive after a bad request.
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32603, "message": str(exc)}}
        if response:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
    return 0
