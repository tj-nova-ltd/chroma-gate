"""Portable single-file HTML packer using standard-library MIME handling."""

from __future__ import annotations

import base64
import mimetypes
from pathlib import Path
import re


def pack_standalone_html(site_dir: str | Path, out_file: str | Path | None = None) -> Path:
    source = Path(site_dir).resolve()
    index = source / "index.html" if source.is_dir() else source
    if not index.is_file():
        raise FileNotFoundError(f"Entry HTML not found: {index}")
    base = index.parent
    html = index.read_text(encoding="utf-8")

    def inline_css(match: re.Match[str]) -> str:
        href = match.group(1)
        if href.startswith(("http://", "https://", "//", "data:")):
            return match.group(0)
        candidate = (base / href.lstrip("./")).resolve()
        return f"<style>\n{candidate.read_text(encoding='utf-8')}\n</style>" if candidate.is_file() else match.group(0)

    html = re.sub(r'<link\s+[^>]*rel=["\']stylesheet["\'][^>]*href=["\']([^"\']+)["\'][^>]*>', inline_css, html, flags=re.I)

    def inline_js(match: re.Match[str]) -> str:
        source_attr = match.group(1)
        if source_attr.startswith(("http://", "https://", "//", "data:")):
            return match.group(0)
        candidate = (base / source_attr.lstrip("./")).resolve()
        if not candidate.is_file():
            return match.group(0)
        script = candidate.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
        return f"<script>\n{script}\n</script>"

    html = re.sub(r'<script\s+[^>]*src=["\']([^"\']+)["\'][^>]*>\s*</script>', inline_js, html, flags=re.I)

    def inline_image(match: re.Match[str]) -> str:
        prefix, image_src, suffix = match.groups()
        if image_src.startswith(("http://", "https://", "//", "data:")):
            return match.group(0)
        candidate = (base / image_src.lstrip("./")).resolve()
        if not candidate.is_file():
            return match.group(0)
        mime = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
        encoded = base64.b64encode(candidate.read_bytes()).decode("ascii")
        return f"{prefix}data:{mime};base64,{encoded}{suffix}"

    html = re.sub(r'(<img\s+[^>]*src=["\'])([^"\']+)(["\'][^>]*>)', inline_image, html, flags=re.I)
    output = Path(out_file).resolve() if out_file else base / "standalone.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    return output
