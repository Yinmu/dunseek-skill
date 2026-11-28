#!/usr/bin/env python3
"""Deterministic Swiss-editorial cover compositor for Dunseek Cover Skill.

Takes a text-free visual artwork PNG (or renders a clean studio solid-bg),
crops/fits it to exact platform dimensions (2.35:1 WeChat, 16:9 X, 3:4 XHS),
renders ultra-crisp OS/Noto typography with Swiss grid hairlines and safety-zone
auto-fit assertions, and optionally outputs a 450px-wide mobile thumbnail preview.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Optional

from PIL import Image, ImageCms, ImageDraw, ImageFont


@dataclass(frozen=True)
class RatioPreset:
    name: str
    width: int
    height: int
    margin_x: int
    margin_y: int
    text_max_x: int
    eyebrow_size: int
    eyebrow_y: int
    eyebrow_rule_y: int
    line1_size: int
    line1_y: int
    line2_size: int
    line2_y: int
    divider_y: int
    subtitle_size: int
    subtitle_y: int
    tick_arm: int


RATIOS: dict[str, RatioPreset] = {
    "wechat": RatioPreset(
        name="wechat",
        width=2256,
        height=960,
        margin_x=112,
        margin_y=48,
        text_max_x=1150,
        eyebrow_size=20,
        eyebrow_y=248,
        eyebrow_rule_y=278,
        line1_size=90,
        line1_y=334,
        line2_size=126,
        line2_y=456,
        divider_y=628,
        subtitle_size=31,
        subtitle_y=666,
        tick_arm=10,
    ),
    "x": RatioPreset(
        name="x",
        width=1600,
        height=900,
        margin_x=88,
        margin_y=44,
        text_max_x=860,
        eyebrow_size=18,
        eyebrow_y=210,
        eyebrow_rule_y=238,
        line1_size=72,
        line1_y=292,
        line2_size=98,
        line2_y=394,
        divider_y=548,
        subtitle_size=26,
        subtitle_y=584,
        tick_arm=9,
    ),
    "xhs": RatioPreset(
        name="xhs",
        width=1200,
        height=1600,
        margin_x=90,
        margin_y=56,
        text_max_x=1110,
        eyebrow_size=20,
        eyebrow_y=150,
        eyebrow_rule_y=180,
        line1_size=82,
        line1_y=245,
        line2_size=114,
        line2_y=360,
        divider_y=525,
        subtitle_size=30,
        subtitle_y=562,
        tick_arm=10,
    ),
}


@dataclass(frozen=True)
class ThemePalette:
    bg_hex: str
    accent_hex: str
    eyebrow_hex: str
    line1_hex: str
    line2_hex: str
    subtitle_hex: str
    rule_hex: str
    tick_hex: str


THEMES: dict[str, ThemePalette] = {
    "dark-editorial": ThemePalette(
        bg_hex="#07090e",
        accent_hex="#ff4526",
        eyebrow_hex="#94a3b8",
        line1_hex="#e2e8f0",
        line2_hex="#ffffff",
        subtitle_hex="#94a3b8",
        rule_hex="#262d3d",
        tick_hex="#334155",
    ),
    "light-swiss": ThemePalette(
        bg_hex="#f4f6f9",
        accent_hex="#ff4526",
        eyebrow_hex="#475569",
        line1_hex="#334155",
        line2_hex="#0f172a",
        subtitle_hex="#475569",
        rule_hex="#cbd5e1",
        tick_hex="#94a3b8",
    ),
    "cool-mono": ThemePalette(
        bg_hex="#090d14",
        accent_hex="#38bdf8",
        eyebrow_hex="#94a3b8",
        line1_hex="#cbd5e1",
        line2_hex="#ffffff",
        subtitle_hex="#94a3b8",
        rule_hex="#1e293b",
        tick_hex="#334155",
    ),
}


@dataclass(frozen=True)
class FontSpec:
    path: str
    index: int = 0


def _probe_ttc_index(font_path: Path, preferred_subfamilies: tuple[str, ...]) -> int:
    for idx in range(28):
        try:
            font = ImageFont.truetype(str(font_path), 36, index=idx)
            family, style = font.getname()
            if "SC" in family or "GB" in family or "PingFang" not in family:
                if any(sub.lower() in style.lower() for sub in preferred_subfamilies):
                    return idx
        except Exception:
            break
    return 0


def discover_fonts(
    font_black_override: Optional[str] = None,
    font_sans_override: Optional[str] = None,
) -> tuple[FontSpec, FontSpec, FontSpec]:
    """Locate crisp heavy, regular/medium, and monospace system fonts on macOS/Linux."""
    pingfang_candidates = list(Path("/System/Library/AssetsV2/com_apple_MobileAsset_Font7").rglob("PingFang.ttc"))
    pingfang_path = pingfang_candidates[0] if pingfang_candidates else None
    hiragino_path = Path("/System/Library/Fonts/Hiragino Sans GB.ttc")
    arial_uni = Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf")
    menlo_path = Path("/System/Library/Fonts/Menlo.ttc")
    courier_path = Path("/System/Library/Fonts/Supplemental/Courier New.ttf")

    noto_candidates = [
        Path.home() / "Library/Fonts/NotoSansSC-Black.otf",
        Path.home() / "Library/Fonts/NotoSansSC-Black.ttf",
        Path("/Library/Fonts/NotoSansSC-Black.otf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"),
    ]

    if font_black_override:
        black_spec = FontSpec(font_black_override, 0)
    else:
        found_noto = next((p for p in noto_candidates if p.exists()), None)
        if found_noto:
            black_spec = FontSpec(str(found_noto), 0)
        elif pingfang_path and pingfang_path.exists():
            black_spec = FontSpec(str(pingfang_path), _probe_ttc_index(pingfang_path, ("Semibold", "Medium")))
        elif hiragino_path.exists():
            black_spec = FontSpec(str(hiragino_path), _probe_ttc_index(hiragino_path, ("W6",)))
        elif arial_uni.exists():
            black_spec = FontSpec(str(arial_uni), 0)
        else:
            raise FileNotFoundError("No usable CJK heavy font found; pass --font-black explicitly.")

    if font_sans_override:
        sans_spec = FontSpec(font_sans_override, 0)
    elif pingfang_path and pingfang_path.exists():
        sans_spec = FontSpec(str(pingfang_path), _probe_ttc_index(pingfang_path, ("Medium", "Regular")))
    elif hiragino_path.exists():
        sans_spec = FontSpec(str(hiragino_path), _probe_ttc_index(hiragino_path, ("W3",)))
    else:
        sans_spec = black_spec

    if menlo_path.exists():
        mono_spec = FontSpec(str(menlo_path), 0)
    elif courier_path.exists():
        mono_spec = FontSpec(str(courier_path), 0)
    else:
        mono_spec = sans_spec

    return black_spec, sans_spec, mono_spec


def fit_cover_image(src: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Resize and center-crop source artwork cleanly to fill target_w x target_h."""
    src_rgb = src.convert("RGB")
    src_ratio = src_rgb.width / src_rgb.height
    target_ratio = target_w / target_h
    if abs(src_ratio - target_ratio) < 0.01:
        return src_rgb.resize((target_w, target_h), Image.Resampling.LANCZOS)

    if src_ratio > target_ratio:
        new_h = target_h
        new_w = round(new_h * src_ratio)
    else:
        new_w = target_w
        new_h = round(new_w / src_ratio)

    resized = src_rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = max(0, (new_w - target_w) // 2)
    top = max(0, (new_h - target_h) // 2)
    return resized.crop((left, top, left + target_w, top + target_h))


def render_solid_canvas(preset: RatioPreset, palette: ThemePalette) -> Image.Image:
    """Create a clean studio backdrop when --solid-bg is used."""
    im = Image.new("RGB", (preset.width, preset.height), palette.bg_hex)
    draw = ImageDraw.Draw(im)
    # Subtle architectural hairline grid for pure typographic mode
    step = 120
    for gx in range(preset.margin_x, preset.width - preset.margin_x + 1, step):
        draw.line((gx, preset.margin_y, gx, preset.height - preset.margin_y), fill=palette.rule_hex, width=1)
    # Single accent optical scan line on right half or lower half
    if preset.width > preset.height:
        draw.line(
            (int(preset.width * 0.54), int(preset.height * 0.52), preset.width - preset.margin_x, int(preset.height * 0.52)),
            fill=palette.accent_hex,
            width=2,
        )
    else:
        draw.line(
            (preset.margin_x, int(preset.height * 0.62), preset.width - preset.margin_x, int(preset.height * 0.62)),
            fill=palette.accent_hex,
            width=2,
        )
    return im


def draw_crisp_text(
    canvas: Image.Image,
    text: str,
    spec: FontSpec,
    size: int,
    left: int,
    baseline_y: int,
    color_hex: str,
    tracking: int = 0,
) -> int:
    """Render supersampled 3x text onto canvas and return right-edge X coordinate."""
    scale = 3
    font = ImageFont.truetype(spec.path, size * scale, index=spec.index)
    if tracking == 0:
        l, t, r, b = font.getbbox(text, anchor="ls")
        mask = Image.new("L", (max(1, r - l + 12), max(1, b - t + 12)), 0)
        ImageDraw.Draw(mask).text((6 - l, 6 - t), text, font=font, fill=255, anchor="ls")
        w_out = max(1, round(mask.width / scale))
        h_out = max(1, round(mask.height / scale))
        down = mask.resize((w_out, h_out), Image.Resampling.LANCZOS)
        top_y = baseline_y + round((t - 6) / scale)
        canvas.paste(color_hex, (left, top_y, left + w_out, top_y + h_out), down)
        return left + round((r - l) / scale)

    cursor = float(left)
    for ch in text:
        adv = font.getlength(ch) / scale
        if not ch.isspace():
            draw_crisp_text(canvas, ch, spec, size, round(cursor), baseline_y, color_hex, tracking=0)
        cursor += adv + tracking
    return round(cursor - tracking)


def measure_text_width(text: str, spec: FontSpec, size: int, tracking: int = 0) -> float:
    font = ImageFont.truetype(spec.path, size * 3, index=spec.index)
    if tracking == 0:
        l, _, r, _ = font.getbbox(text, anchor="ls")
        return (r - l) / 3.0
    total = 0.0
    for idx, ch in enumerate(text):
        total += font.getlength(ch) / 3.0
        if idx < len(text) - 1:
            total += tracking
    return total


def fit_size_to_safe_zone(text: str, spec: FontSpec, base_size: int, max_width: int) -> int:
    """Shrink font size up to 38% if text exceeds safe width; raise if still too wide."""
    size = base_size
    min_size = max(24, int(base_size * 0.62))
    while size >= min_size:
        if measure_text_width(text, spec, size) <= max_width:
            return size
        size -= 2
    raise ValueError(
        f"Text '{text}' still exceeds safe zone width ({max_width}px) even at minimum size {min_size}px; shorten copy."
    )


def draw_registration_ticks(draw: ImageDraw.ImageDraw, preset: RatioPreset, color_hex: str) -> None:
    mx, my, arm = preset.margin_x // 2, preset.margin_y, preset.tick_arm
    corners = [
        (mx, my),
        (preset.width - mx, my),
        (mx, preset.height - my),
        (preset.width - mx, preset.height - my),
    ]
    for cx, cy in corners:
        draw.line((cx - arm, cy, cx + arm, cy), fill=color_hex, width=1)
        draw.line((cx, cy - arm, cx, cy + arm), fill=color_hex, width=1)


def compose_cover(
    *,
    bg_path: Optional[Path],
    solid_bg: bool,
    out_path: Path,
    ratio_name: str,
    theme_name: str,
    eyebrow: str,
    line1: str,
    line2: str,
    subtitle: str,
    accent_override: Optional[str] = None,
    thumb_out: Optional[Path] = None,
    font_black_override: Optional[str] = None,
    font_sans_override: Optional[str] = None,
) -> dict[str, object]:
    preset = RATIOS[ratio_name]
    base_palette = THEMES[theme_name]
    palette = (
        ThemePalette(
            bg_hex=base_palette.bg_hex,
            accent_hex=accent_override,
            eyebrow_hex=base_palette.eyebrow_hex,
            line1_hex=base_palette.line1_hex,
            line2_hex=base_palette.line2_hex,
            subtitle_hex=base_palette.subtitle_hex,
            rule_hex=base_palette.rule_hex,
            tick_hex=base_palette.tick_hex,
        )
        if accent_override
        else base_palette
    )

    if solid_bg or bg_path is None:
        canvas = render_solid_canvas(preset, palette)
    else:
        with Image.open(bg_path) as src:
            canvas = fit_cover_image(src, preset.width, preset.height)

    black_spec, sans_spec, mono_spec = discover_fonts(font_black_override, font_sans_override)
    draw = ImageDraw.Draw(canvas)
    draw_registration_ticks(draw, preset, palette.tick_hex)

    left = preset.margin_x
    max_w = preset.text_max_x - left

    # Eyebrow indicator dot + tracked monospace metadata
    if eyebrow.strip():
        sq = 8
        sq_top = preset.eyebrow_y - 12
        draw.rectangle((left, sq_top, left + sq, sq_top + sq), fill=palette.accent_hex)
        eyebrow_right = draw_crisp_text(
            canvas,
            eyebrow.strip(),
            mono_spec,
            preset.eyebrow_size,
            left + sq + 14,
            preset.eyebrow_y,
            palette.eyebrow_hex,
            tracking=2,
        )
        draw.line((left, preset.eyebrow_rule_y, min(preset.text_max_x, eyebrow_right), preset.eyebrow_rule_y), fill=palette.rule_hex, width=1)

    l1_size = fit_size_to_safe_zone(line1, sans_spec, preset.line1_size, max_w)
    l2_size = fit_size_to_safe_zone(line2, black_spec, preset.line2_size, max_w)

    r1 = draw_crisp_text(canvas, line1, sans_spec, l1_size, left, preset.line1_y, palette.line1_hex)
    r2 = draw_crisp_text(canvas, line2, black_spec, l2_size, left, preset.line2_y, palette.line2_hex)
    assert max(r1, r2) <= preset.text_max_x

    div_end = min(preset.text_max_x, max(r1, r2))
    draw.line((left, preset.divider_y, div_end, preset.divider_y), fill=palette.rule_hex, width=1)

    if subtitle.strip():
        sub_size = fit_size_to_safe_zone(subtitle.strip(), sans_spec, preset.subtitle_size, max_w)
        draw_crisp_text(canvas, subtitle.strip(), sans_spec, sub_size, left, preset.subtitle_y, palette.subtitle_hex)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    canvas.save(out_path, format="PNG", icc_profile=icc)

    if thumb_out is not None:
        thumb_out.parent.mkdir(parents=True, exist_ok=True)
        thumb_w = 450
        thumb_h = round(preset.height * (thumb_w / preset.width))
        canvas.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS).save(thumb_out, format="PNG", icc_profile=icc)

    return {
        "out": str(out_path),
        "width": preset.width,
        "height": preset.height,
        "ratio": ratio_name,
        "theme": theme_name,
        "line1_size": l1_size,
        "line2_size": l2_size,
        "headline_right_x": max(r1, r2),
        "text_max_x": preset.text_max_x,
        "thumb_out": str(thumb_out) if thumb_out else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Swiss-editorial cover compositor")
    parser.add_argument("--bg", help="Path to text-free artwork PNG/JPG")
    parser.add_argument("--solid-bg", action="store_true", help="Render solid architectural Swiss backdrop instead of artwork")
    parser.add_argument("--out", required=True, help="Output PNG path")
    parser.add_argument("--ratio", choices=sorted(RATIOS.keys()), default="wechat", help="Target aspect preset")
    parser.add_argument("--theme", choices=sorted(THEMES.keys()), default="dark-editorial", help="Typography/background palette")
    parser.add_argument("--eyebrow", default="", help="Small monospace eyebrow tag")
    parser.add_argument("--line1", required=True, help="Headline line 1")
    parser.add_argument("--line2", required=True, help="Headline line 2 (heavy focus)")
    parser.add_argument("--subtitle", default="", help="One-line subtitle below hairline rule")
    parser.add_argument("--accent", default=None, help="Optional hex accent override, e.g. #ff4526")
    parser.add_argument("--thumb-out", default=None, help="Optional 450px wide preview thumbnail output path")
    parser.add_argument("--font-black", default=None, help="Optional explicit path to heavy CJK font")
    parser.add_argument("--font-sans", default=None, help="Optional explicit path to regular/medium CJK font")
    args = parser.parse_args(argv)

    if not args.solid_bg and not args.bg:
        parser.error("Provide --bg <artwork_path> or --solid-bg.")

    info = compose_cover(
        bg_path=Path(args.bg) if args.bg else None,
        solid_bg=args.solid_bg,
        out_path=Path(args.out),
        ratio_name=args.ratio,
        theme_name=args.theme,
        eyebrow=args.eyebrow,
        line1=args.line1,
        line2=args.line2,
        subtitle=args.subtitle,
        accent_override=args.accent,
        thumb_out=Path(args.thumb_out) if args.thumb_out else None,
        font_black_override=args.font_black,
        font_sans_override=args.font_sans,
    )
    print(
        f"Cover composed: {info['out']} ({info['width']}x{info['height']}, ratio={info['ratio']}, "
        f"theme={info['theme']}, headline_right_x={info['headline_right_x']}/{info['text_max_x']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
