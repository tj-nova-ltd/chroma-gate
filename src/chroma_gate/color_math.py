"""Pure sRGB, OKLab, OKLCH, WCAG 2.1, and APCA color utilities.

The implementation intentionally uses only the Python standard library. RGB
values are integer sRGB triples in the inclusive range 0..255. OKLCH lightness
is 0..1, chroma is unscaled OKLab chroma, and hue is expressed in degrees.
"""

from __future__ import annotations

import math
import re
from typing import Any

RGB = tuple[int, int, int]
OKLCH = tuple[float, float, float]


def _cbrt(value: float) -> float:
    return math.copysign(abs(value) ** (1.0 / 3.0), value)


def parse_color(value: str) -> RGB | None:
    """Parse a hex or rgb()/rgba() color, returning None for non-colors."""
    if not value:
        return None
    text = value.strip().lower()
    if text in {"transparent", "none", "inherit", "initial", "unset"}:
        return None
    match = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})", text)
    if match:
        digits = match.group(1)
        if len(digits) == 3:
            return tuple(int(ch * 2, 16) for ch in digits)  # type: ignore[return-value]
        return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))
    match = re.fullmatch(
        r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)"
        r"(?:\s*[,/]\s*([\d.]+))?\s*\)",
        text,
    )
    if match:
        alpha = float(match.group(4)) if match.group(4) is not None else 1.0
        if alpha < 0.05:
            return None
        return tuple(max(0, min(255, int(round(float(match.group(i)))))) for i in range(1, 4))  # type: ignore[return-value]
    return None


def rgb_to_hex(rgb: RGB) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _srgb_to_linear(channel: int) -> float:
    value = channel / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(value: float) -> int:
    value = max(0.0, min(1.0, value))
    channel = 12.92 * value if value <= 0.0031308 else 1.055 * value ** (1.0 / 2.4) - 0.055
    return max(0, min(255, int(round(channel * 255.0))))


def srgb_to_linear_rgb(rgb: RGB) -> tuple[float, float, float]:
    """Convert an 8-bit sRGB triple to a linear-light RGB triple."""
    return tuple(_srgb_to_linear(channel) for channel in rgb)  # type: ignore[return-value]


def linear_rgb_to_srgb(rgb: tuple[float, float, float]) -> RGB:
    """Convert a linear-light RGB triple to clipped 8-bit sRGB."""
    return tuple(_linear_to_srgb(channel) for channel in rgb)  # type: ignore[return-value]


def linear_rgb_to_oklab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert sRGB to OKLab using the reference CSS Color 4 matrices."""
    r, g, b = rgb
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (_cbrt(channel) for channel in (l, m, s))
    return (
        0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
        1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
        0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
    )


def oklab_to_linear_rgb(lab: tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert OKLab to unclipped linear-light RGB."""
    lightness, a, b = lab
    l_ = lightness + 0.3963377774 * a + 0.2158037573 * b
    m_ = lightness - 0.1055613458 * a - 0.0638541725 * b
    s_ = lightness - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_**3, m_**3, s_**3
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def rgb_to_oklab(rgb: RGB) -> tuple[float, float, float]:
    return linear_rgb_to_oklab(srgb_to_linear_rgb(rgb))


def oklab_to_oklch(lab: tuple[float, float, float]) -> OKLCH:
    lightness, a, b = lab
    chroma = math.hypot(a, b)
    hue = math.degrees(math.atan2(b, a)) % 360.0 if chroma > 1e-6 else 0.0
    return lightness, chroma, hue


def rgb_to_oklch(rgb: RGB) -> OKLCH:
    return oklab_to_oklch(rgb_to_oklab(rgb))


def oklch_to_oklab(lightness: float, chroma: float, hue: float) -> tuple[float, float, float]:
    radians = math.radians(hue)
    return lightness, chroma * math.cos(radians), chroma * math.sin(radians)


def oklch_to_rgb(lightness: float, chroma: float, hue: float) -> RGB:
    """Convert OKLCH to clipped 8-bit sRGB."""
    return linear_rgb_to_srgb(oklab_to_linear_rgb(oklch_to_oklab(lightness, chroma, hue)))


def delta_e_ok(rgb1: RGB, rgb2: RGB) -> float:
    """Euclidean OKLab color difference (Delta E OK)."""
    first, second = rgb_to_oklab(rgb1), rgb_to_oklab(rgb2)
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(first, second)))


def _relative_luminance(rgb: RGB) -> float:
    return (
        0.2126 * _srgb_to_linear(rgb[0])
        + 0.7152 * _srgb_to_linear(rgb[1])
        + 0.0722 * _srgb_to_linear(rgb[2])
    )


def wcag_contrast(rgb1: RGB, rgb2: RGB) -> float:
    """WCAG 2.1 contrast ratio, where 1 is identical and 21 is maximum."""
    first, second = _relative_luminance(rgb1), _relative_luminance(rgb2)
    high, low = max(first, second), min(first, second)
    return (high + 0.05) / (low + 0.05)


def _apca_y(rgb: RGB) -> float:
    # SAPC 0.0.98G-4g constants used by the source implementation.
    value = (
        0.2126729 * (rgb[0] / 255.0) ** 2.4
        + 0.7151522 * (rgb[1] / 255.0) ** 2.4
        + 0.0721750 * (rgb[2] / 255.0) ** 2.4
    )
    return value + (0.022 - value) ** 1.414 if value < 0.022 else value


def apca_contrast(fg_rgb: RGB, bg_rgb: RGB) -> float:
    """Return signed APCA Lc; positive means dark text on a light background."""
    text_y, background_y = _apca_y(fg_rgb), _apca_y(bg_rgb)
    if abs(background_y - text_y) < 0.0005:
        return 0.0
    if background_y > text_y:
        sapc = (background_y**0.56 - text_y**0.57) * 1.14
        return 0.0 if sapc < 0.1 else (sapc - 0.027) * 100.0
    sapc = (background_y**0.65 - text_y**0.62) * 1.14
    return 0.0 if sapc > -0.1 else (sapc + 0.027) * 100.0


def apca_tier(lc: float) -> str:
    """Classify APCA Lc for practical UI use."""
    value = abs(lc)
    if value >= 75:
        return "Body"
    if value >= 60:
        return "Large"
    if value >= 45:
        return "Non-text"
    return "Fail"


def is_ai_purple_neon(rgb: RGB) -> tuple[bool, str]:
    """Detect common high-saturation synthetic UI color zones in OKLCH."""
    lightness, chroma, hue = rgb_to_oklch(rgb)
    if 278.0 <= hue <= 322.0 and chroma >= 0.17:
        return True, f"high-saturation violet zone (L={lightness:.2f}, C={chroma:.3f}, H={hue:.0f})"
    if (130.0 <= hue <= 175.0 or 322.0 <= hue <= 355.0) and chroma >= 0.23 and lightness >= 0.62:
        return True, f"fluorescent accent zone (L={lightness:.2f}, C={chroma:.3f}, H={hue:.0f})"
    if lightness < 0.35 and 35.0 <= hue <= 95.0 and chroma >= 0.015:
        return True, f"muddy warm dark neutral (L={lightness:.2f}, C={chroma:.3f}, H={hue:.0f})"
    if 0.65 <= lightness <= 0.88 and 70.0 <= hue <= 100.0 and chroma >= 0.10:
        return True, f"over-saturated gold zone (L={lightness:.2f}, C={chroma:.3f}, H={hue:.0f})"
    return False, ""


def suggest_fixed_fg(fg_rgb: RGB, bg_rgb: RGB, target_lc: float = 75.0) -> str | None:
    """Find the nearest OKLCH-lightness foreground reaching target APCA Lc.

    Hue and chroma remain fixed while a binary search moves lightness toward
    the darker or lighter end. The result is clipped to sRGB by conversion.
    """
    target = abs(target_lc)
    if abs(apca_contrast(fg_rgb, bg_rgb)) >= target:
        return None
    start_l, chroma, hue = rgb_to_oklch(fg_rgb)
    background_l = rgb_to_oklch(bg_rgb)[0]
    darken = background_l >= 0.55
    low, high = (0.0, start_l) if darken else (start_l, 1.0)
    candidate: RGB | None = None
    for _ in range(28):
        midpoint = (low + high) / 2.0
        candidate_rgb = oklch_to_rgb(midpoint, chroma, hue)
        if abs(apca_contrast(candidate_rgb, bg_rgb)) >= target:
            candidate = candidate_rgb
            if darken:
                low = midpoint
            else:
                high = midpoint
        elif darken:
            high = midpoint
        else:
            low = midpoint
    return rgb_to_hex(candidate) if candidate is not None else None


def analyze_palette(hex_list: list[str]) -> dict[str, Any]:
    """Report neon colors, chroma isolation, and warm/cool neutral clashes."""
    colors: list[tuple[str, RGB, OKLCH]] = []
    for value in hex_list:
        rgb = parse_color(value)
        if rgb is not None:
            colors.append((rgb_to_hex(rgb), rgb, rgb_to_oklch(rgb)))
    issues: list[str] = []
    high_chroma: list[str] = []
    warm_neutrals: list[str] = []
    cool_neutrals: list[str] = []
    for hex_value, rgb, (lightness, chroma, hue) in colors:
        is_bad, reason = is_ai_purple_neon(rgb)
        if is_bad:
            issues.append(f"{hex_value}: {reason}")
        if chroma > 0.12:
            high_chroma.append(f"{hex_value}(C={chroma:.3f})")
        elif 0.008 <= chroma <= 0.048:
            if 25.0 <= hue <= 105.0:
                warm_neutrals.append(f"{hex_value}(H={hue:.0f})")
            elif 195.0 <= hue <= 280.0:
                cool_neutrals.append(f"{hex_value}(H={hue:.0f})")
    if len(high_chroma) > 1:
        issues.append(f"chroma isolation: {len(high_chroma)} high-chroma colors ({', '.join(high_chroma)})")
    if warm_neutrals and cool_neutrals:
        issues.append(f"warm/cool neutral clash: warm={warm_neutrals}, cool={cool_neutrals}")
    return {
        "count": len(colors),
        "high_chroma": high_chroma,
        "warm_neutrals": warm_neutrals,
        "cool_neutrals": cool_neutrals,
        "issues": issues,
        "ok": not any("chroma isolation" not in issue and "clash" not in issue for issue in issues),
    }
