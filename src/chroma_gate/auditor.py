"""Static UI source auditor for contrast and visual anti-patterns."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Any

from .color_math import apca_contrast, apca_tier, parse_color, suggest_fixed_fg, wcag_contrast

EXTENSIONS = {".html", ".css", ".scss", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".swift"}
SKIP_DIRS = {"node_modules", ".git", "dist", "build"}
HEX = r"#[0-9a-fA-F]{3,8}"
EMOJIS = set("😀😃😄😁😆😅😂🤣😊😍🤩😘😎🔥✨🚀🎉💜💙⚡️✅❌👍❤️🧠🌈")


@dataclass(frozen=True)
class Finding:
    severity: str
    file: str
    line: int
    rule_id: str
    message: str
    fix_hex: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _line_number(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def _finding(severity: str, path: Path, line: int, rule: str, message: str, fix: str | None = None) -> Finding:
    return Finding(severity, str(path), line, rule, message, fix)


def _audit_text(path: Path, text: str) -> list[Finding]:
    findings: list[Finding] = []
    purple_hex = {"#6366f1", "#a855f7", "#7c3aed", "#8b5cf6", "#9333ea"}
    for match in re.finditer(r"linear-gradient\([^)]*\)", text, re.I):
        value = match.group(0)
        lower = value.lower()
        if (any(color in lower for color in purple_hex) and any(word in lower for word in ("blue", "#3b82f6", "#06b6d4", "cyan"))) or "from-purple-" in lower and "to-blue-" in lower:
            findings.append(_finding("error", path, _line_number(text, match.start()), "CG001", "AI-style purple-to-blue gradient detected; choose a single editorial accent."))
    for match in re.finditer(r"\bfrom-purple-[\w/-]+\s+to-blue-[\w/-]+\b", text, re.I):
        findings.append(_finding("error", path, _line_number(text, match.start()), "CG001", "AI-style purple-to-blue utility gradient detected; choose a single editorial accent."))
    for match in re.finditer(r"LinearGradient\s*\([^)]*\.purple\s*,\s*\.blue", text, re.S):
        findings.append(_finding("error", path, _line_number(text, match.start()), "CG001", "SwiftUI purple-to-blue gradient detected; choose a single editorial accent."))
    if path.suffix.lower() in {".html", ".vue", ".svelte", ".jsx", ".tsx"}:
        for match in re.finditer(r"<(h[1-6]|button)\b[^>]*>(.*?)</\1>", text, re.I | re.S):
            visible = re.sub(r"<[^>]+>", "", match.group(2))
            hits = [char for char in visible if char in EMOJIS]
            if len(hits) >= 2:
                findings.append(_finding("warn", path, _line_number(text, match.start()), "CG003", "Heading or button contains excessive UI emoji; use a consistent icon asset instead."))
    colors = [(m.group(0), parse_color(m.group(0)), _line_number(text, m.start())) for m in re.finditer(HEX, text)]
    for match in re.finditer(r"\b(background-color|background|color)\s*:\s*(#[0-9a-fA-F]{3,8})", text, re.I):
        fg = parse_color(match.group(2))
        if fg is None:
            continue
        block_start = text.rfind("{", 0, match.start())
        block_end = text.find("}", match.end())
        block = text[block_start:block_end if block_end >= 0 else len(text)]
        bg_match = re.search(r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,8})", block, re.I)
        if match.group(1).lower().startswith("background"):
            continue
        bg = parse_color(bg_match.group(1)) if bg_match else None
        if bg is None:
            continue
        lc, ratio = apca_contrast(fg, bg), wcag_contrast(fg, bg)
        if abs(lc) < 60 or ratio < 4.5:
            fix = suggest_fixed_fg(fg, bg, 60)
            findings.append(_finding("error", path, _line_number(text, match.start()), "CG002", f"Text contrast is {apca_tier(lc)} (APCA {lc:+.1f}, WCAG {ratio:.2f}:1).", fix))
    semantic_color = bool(re.search(r"\b(color|foregroundStyle|\.foregroundColor)\b", text))
    semantic_background = bool(re.search(r"\b(background(?:-color)?|backgroundColor|\.background)\b", text))
    if semantic_color and not semantic_background:
        findings.append(_finding("warn", path, 1, "CG005", "Foreground color tokens found without a semantic background; define the contrast pair explicitly."))
    return findings


def _palette_neutral_findings(path: Path, text: str) -> list[Finding]:
    hexes = re.findall(HEX, text)
    if len(hexes) < 2:
        return []
    # The palette analyzer is intentionally local to the auditor to keep the
    # common path small; detect a mixed neutral pair by hue/chroma thresholds.
    from .color_math import analyze_palette

    result = analyze_palette(hexes)
    findings = []
    for issue in result["issues"]:
        if "warm/cool neutral clash" in issue:
            findings.append(_finding("warn", path, 1, "CG004", issue))
        elif "chroma isolation" in issue:
            findings.append(_finding("warn", path, 1, "CG004", issue))
    return findings


def audit_path(path: str | Path) -> list[Finding]:
    """Recursively audit supported source files under *path*."""
    root = Path(path)
    files = [root] if root.is_file() and root.suffix.lower() in EXTENSIONS else [item for item in root.rglob("*") if item.is_file() and item.suffix.lower() in EXTENSIONS and not any(part in SKIP_DIRS for part in item.parts)]
    findings: list[Finding] = []
    for file_path in sorted(files):
        try:
            text = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        findings.extend(_audit_text(file_path, text))
        findings.extend(_palette_neutral_findings(file_path, text))
    return findings
