<p align="center"><img src="./assets/banner.png" alt="chroma-gate banner" width="100%" /></p>

# chroma-gate

[![CI](https://github.com/tj-nova-ltd/chroma-gate/actions/workflows/ci.yml/badge.svg)](https://github.com/tj-nova-ltd/chroma-gate/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/chroma-gate.svg)](https://pypi.org/project/chroma-gate/) [![License: MIT](https://img.shields.io/badge/license-MIT-black.svg)](LICENSE) [![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-tj-nova-ltd-chroma-gate-58bb3580/badge.svg)](https://www.tensorblock.co/mcp/servers/github-tj-nova-ltd-chroma-gate-58bb3580)


**Stop shipping purple-gradient AI slop. Enforce OKLCH + APCA contrast math in CI & MCP.**

Chroma Gate is a zero-dependency Python 3.10+ developer tool for color
science and UI aesthetic linting. It understands sRGB, OKLab, OKLCH, WCAG 2.1,
APCA Lc, editorial palette harmony, and standalone HTML packaging.

Repository: <https://github.com/tj-nova-ltd/chroma-gate>

## 30-second quickstart

```bash
git clone https://github.com/tj-nova-ltd/chroma-gate.git
cd chroma-gate
python -m pip install -e .
chroma-gate check "#17212B" "#F7F4EE"
chroma-gate audit . --fail-on error
```

Example output:

```text
FG #17212B  BG #F7F4EE
APCA Lc +100.0  tier=Body
WCAG 14.36:1
```

## Commands

```text
chroma-gate check <fg> <bg> [--palette ...] [--json]
chroma-gate audit <target> [--json] [--fail-on error|warn]
chroma-gate palettes [--format table|css|json|tailwind]
chroma-gate pack <site_dir> [--out standalone.html]
chroma-gate mcp
```

`audit` recursively scans HTML, CSS, SCSS, JavaScript, TypeScript, Vue,
Svelte, and Swift source while skipping `node_modules`, `.git`, `dist`, and
`build`. Findings include severity, file, line, rule ID, message, and a
suggested foreground hex when a contrast repair is available.

## GitHub Action

```yaml
- uses: tj-nova-ltd/chroma-gate@main
  with:
    target: .
    fail-on: error
```

## MCP setup

The server speaks JSON-RPC 2.0 over stdio and has no runtime dependencies:

```json
{
  "mcpServers": {
    "chroma-gate": {
      "command": "chroma-gate",
      "args": ["mcp"]
    }
  }
}
```

Tools: `check_color_contrast`, `audit_ui_code`, and `list_curated_palettes`.

## Architecture

```text
color_math.py  ->  palettes.py  ->  CLI / MCP
       \             |
        \            +-> auditor.py -> structured findings -> CI
         +-> packer.py -> portable standalone HTML
```

The core is deliberately small and deterministic: standard-library Python,
pure math, no network calls, no execution of audited source, and no framework
assumptions. The ten included palettes contain computed OKLCH and APCA/WCAG
metrics for light and dark modes and can be exported as JSON, CSS custom
properties, or Tailwind snippets.

## License

MIT. See [LICENSE](LICENSE).
