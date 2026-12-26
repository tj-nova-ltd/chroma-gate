"""Command-line interface for chroma-gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .auditor import audit_path
from .color_math import analyze_palette, apca_contrast, apca_tier, parse_color, rgb_to_hex, rgb_to_oklch, suggest_fixed_fg, wcag_contrast
from .packer import pack_standalone_html
from .palettes import curated_palettes, palette_css, palette_json, palette_tailwind


def _color(value: str):
    color = parse_color(value)
    if color is None:
        raise argparse.ArgumentTypeError(f"invalid color: {value}")
    return color


def _check(args: argparse.Namespace) -> int:
    fg, bg = _color(args.fg), _color(args.bg)
    lc, ratio = apca_contrast(fg, bg), wcag_contrast(fg, bg)
    result = {"fg": rgb_to_hex(fg), "bg": rgb_to_hex(bg), "fg_oklch": rgb_to_oklch(fg), "bg_oklch": rgb_to_oklch(bg), "apca_lc": round(lc, 2), "apca_tier": apca_tier(lc), "wcag_ratio": round(ratio, 2), "suggested_fg": suggest_fixed_fg(fg, bg)}
    if args.palette:
        result["palette"] = analyze_palette([item.strip() for item in args.palette.split(",")])
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"FG {result['fg']}  BG {result['bg']}")
        print(f"APCA Lc {lc:+.1f}  tier={apca_tier(lc)}")
        print(f"WCAG {ratio:.2f}:1")
        if result["suggested_fg"]:
            print(f"Suggested foreground: {result['suggested_fg']}")
    return 0


def _palettes(args: argparse.Namespace) -> int:
    if args.format == "json":
        print(palette_json())
    elif args.format == "css":
        print(palette_css(), end="")
    elif args.format == "tailwind":
        print(palette_tailwind(), end="")
    else:
        for item in curated_palettes():
            light = item["modes"]["light"]["metrics"]
            dark = item["modes"]["dark"]["metrics"]
            print(f"{item['id']:<18} {item['name']:<22} light APCA {light['apca_lc']:>6.1f} / WCAG {light['wcag_ratio']:>4.2f}   dark APCA {dark['apca_lc']:>6.1f} / WCAG {dark['wcag_ratio']:>4.2f}")
    return 0


def _audit(args: argparse.Namespace) -> int:
    findings = audit_path(args.target)
    payload = [finding.to_dict() for finding in findings]
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        if not findings:
            print("PASS  no findings")
        for finding in findings:
            fix = f" -> {finding.fix_hex}" if finding.fix_hex else ""
            print(f"{finding.severity.upper():5} {finding.file}:{finding.line} {finding.rule_id} {finding.message}{fix}")
    if args.fail_on == "warn":
        return 1 if findings else 0
    return 1 if any(item.severity == "error" for item in findings) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="chroma-gate", description="OKLCH + APCA color science and UI linting.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check a foreground/background pair")
    check.add_argument("fg")
    check.add_argument("bg")
    check.add_argument("--palette", default="")
    check.add_argument("--json", action="store_true")
    check.set_defaults(function=_check)
    audit = sub.add_parser("audit", help="audit supported UI source files")
    audit.add_argument("target")
    audit.add_argument("--json", action="store_true")
    audit.add_argument("--fail-on", choices=("error", "warn"), default="error")
    audit.set_defaults(function=_audit)
    palettes = sub.add_parser("palettes", help="list curated editorial palettes")
    palettes.add_argument("--format", choices=("table", "css", "json", "tailwind"), default="table")
    palettes.set_defaults(function=_palettes)
    pack = sub.add_parser("pack", help="bundle a local site into one HTML file")
    pack.add_argument("site_dir")
    pack.add_argument("--out", default="")
    pack.set_defaults(function=lambda args: (print(f"PACK_OK {pack_standalone_html(args.site_dir, args.out or None)}") or 0))
    mcp = sub.add_parser("mcp", help="run the stdio MCP server")
    mcp.set_defaults(function=lambda args: __import__("chroma_gate.mcp_server", fromlist=["run_server"]).run_server())
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.function(args))
