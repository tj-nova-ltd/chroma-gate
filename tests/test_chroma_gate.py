from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from chroma_gate.auditor import audit_path
from chroma_gate.cli import main
from chroma_gate.color_math import apca_contrast, apca_tier, delta_e_ok, linear_rgb_to_oklab, linear_rgb_to_srgb, oklab_to_linear_rgb, oklab_to_oklch, oklch_to_oklab, oklch_to_rgb, parse_color, rgb_to_oklch, srgb_to_linear_rgb, suggest_fixed_fg, wcag_contrast
from chroma_gate.mcp_server import handle
from chroma_gate.packer import pack_standalone_html
from chroma_gate.palettes import curated_palettes, palette_css, palette_json


class ColorMathTests(unittest.TestCase):
    def test_reference_round_trip(self):
        for rgb in ((0, 0, 0), (255, 255, 255), (18, 52, 86), (240, 120, 30)):
            self.assertLessEqual(delta_e_ok(rgb, oklch_to_rgb(*rgb_to_oklch(rgb))), 0.003)

    def test_explicit_conversion_chain(self):
        rgb = (32, 96, 160)
        linear = srgb_to_linear_rgb(rgb)
        self.assertEqual(linear_rgb_to_srgb(linear), rgb)
        lab = linear_rgb_to_oklab(linear)
        self.assertLessEqual(delta_e_ok(rgb, linear_rgb_to_srgb(oklab_to_linear_rgb(lab))), 0.003)
        self.assertEqual(oklch_to_oklab(*oklab_to_oklch(lab))[0], lab[0])

    def test_known_wcag_ratio(self):
        self.assertAlmostEqual(wcag_contrast((0, 0, 0), (255, 255, 255)), 21.0, places=5)

    def test_apca_tiers(self):
        self.assertEqual(apca_tier(apca_contrast((20, 20, 20), (250, 250, 250))), "Body")
        self.assertEqual(apca_tier(0), "Fail")
        self.assertIn(apca_tier(50), {"Non-text"})

    def test_parse_and_fixed_foreground(self):
        self.assertEqual(parse_color("#abc"), (170, 187, 204))
        fixed = suggest_fixed_fg((150, 150, 150), (255, 255, 255))
        self.assertIsNotNone(fixed)
        self.assertGreaterEqual(abs(apca_contrast(parse_color(fixed), (255, 255, 255))), 75)  # type: ignore[arg-type]


class PaletteTests(unittest.TestCase):
    def test_ten_verified_palettes(self):
        palettes = curated_palettes()
        self.assertEqual(len(palettes), 10)
        for palette in palettes:
            for mode in ("light", "dark"):
                metrics = palette["modes"][mode]["metrics"]
                self.assertGreater(metrics["wcag_ratio"], 4.5)
                self.assertGreater(abs(metrics["apca_lc"]), 60)

    def test_exports(self):
        self.assertIn("--cg-vellum-ink-light-canvas", palette_css())
        self.assertEqual(len(json.loads(palette_json())["palettes"]), 10)


class AuditorTests(unittest.TestCase):
    def test_positive_and_negative_fixtures(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "bad.html").write_text("<h1>🔥✨ Bad</h1><style>.x { color: #777; background: #fff; background-image: linear-gradient(90deg, #6366f1, #3b82f6); }</style>", encoding="utf-8")
            (root / "utility.css").write_text("<div class='from-purple-500 to-blue-500'></div>", encoding="utf-8")
            (root / "good.css").write_text(".x { color: #17212B; background-color: #F7F4EE; }", encoding="utf-8")
            findings = audit_path(root)
            rules = {finding.rule_id for finding in findings}
            self.assertIn("CG001", rules)
            self.assertIn("CG002", rules)
            self.assertIn("CG003", rules)
            self.assertGreaterEqual(sum(finding.rule_id == "CG001" for finding in findings), 2)
            self.assertFalse(any(finding.file.endswith("good.css") and finding.rule_id == "CG002" for finding in findings))

    def test_skips_build(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "build").mkdir()
            (root / "build" / "bad.css").write_text(".x{color:#777;background:#fff}", encoding="utf-8")
            self.assertEqual(audit_path(root), [])


class PackerTests(unittest.TestCase):
    def test_pack_inlines_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "style.css").write_text("body{color:red}", encoding="utf-8")
            (root / "app.js").write_text("window.PACKED=true", encoding="utf-8")
            (root / "pixel.png").write_bytes(b"PNG")
            (root / "index.html").write_text('<link rel="stylesheet" href="style.css"><script src="app.js"></script><img src="pixel.png">', encoding="utf-8")
            output = pack_standalone_html(root, root / "out.html")
            text = output.read_text(encoding="utf-8")
            self.assertIn("body{color:red}", text)
            self.assertIn("window.PACKED", text)
            self.assertIn("data:image/png;base64", text)


class CliAndMcpTests(unittest.TestCase):
    def test_cli_json_and_exit_codes(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            self.assertEqual(main(["check", "#17212B", "#F7F4EE", "--json"]), 0)
        self.assertEqual(json.loads(stream.getvalue())["apca_tier"], "Body")
        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / "bad.css"
            bad.write_text(".x{color:#777;background:#fff}", encoding="utf-8")
            self.assertEqual(main(["audit", str(bad)]), 1)

    def test_mcp_initialize_list_and_calls(self):
        initialized = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(initialized["result"]["serverInfo"]["name"], "chroma-gate")
        listed = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual({tool["name"] for tool in listed["result"]["tools"]}, {"check_color_contrast", "audit_ui_code", "list_curated_palettes"})
        checked = handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "check_color_contrast", "arguments": {"fg": "#000", "bg": "#fff"}}})
        self.assertIn("Body", checked["result"]["content"][0]["text"])
        palettes = handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "list_curated_palettes", "arguments": {}}})
        self.assertEqual(len(json.loads(palettes["result"]["content"][0]["text"])), 10)


if __name__ == "__main__":
    unittest.main()
