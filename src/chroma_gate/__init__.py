"""Chroma Gate: dependency-free color science and UI linting for Python."""

from .color_math import (
    apca_contrast,
    apca_tier,
    delta_e_ok,
    is_ai_purple_neon,
    linear_rgb_to_oklab,
    linear_rgb_to_srgb,
    oklab_to_linear_rgb,
    oklab_to_oklch,
    oklch_to_oklab,
    oklch_to_rgb,
    parse_color,
    rgb_to_hex,
    rgb_to_oklab,
    rgb_to_oklch,
    srgb_to_linear_rgb,
    suggest_fixed_fg,
    wcag_contrast,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "apca_contrast",
    "apca_tier",
    "delta_e_ok",
    "is_ai_purple_neon",
    "linear_rgb_to_oklab",
    "linear_rgb_to_srgb",
    "oklab_to_linear_rgb",
    "oklab_to_oklch",
    "oklch_to_oklab",
    "oklch_to_rgb",
    "parse_color",
    "rgb_to_hex",
    "rgb_to_oklab",
    "rgb_to_oklch",
    "srgb_to_linear_rgb",
    "suggest_fixed_fg",
    "wcag_contrast",
]
