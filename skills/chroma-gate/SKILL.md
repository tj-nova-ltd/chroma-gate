---
name: chroma-gate
description: Use Chroma Gate to check UI color contrast, audit source files, or list curated editorial palettes.
---

# Chroma Gate

Use the repository CLI from the project root:

```bash
python -m chroma_gate check "#17212B" "#F7F4EE"
python -m chroma_gate audit . --fail-on error
python -m chroma_gate palettes --format css
```

For an MCP client, launch `chroma-gate mcp` over stdio. The server exposes
`check_color_contrast`, `audit_ui_code`, and `list_curated_palettes`.

Prefer APCA for body text decisions, keep one dominant accent per palette, and
use the suggested foreground only as a starting point for human review.
