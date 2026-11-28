#!/usr/bin/env python3
"""Automated unit tests for dunseek-cover-skill."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import compose_cover  # noqa: E402
import validate_skill  # noqa: E402


class DunseekCoverTests(unittest.TestCase):
    def test_all_ratios_and_thumbnail_export_exact_dimensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bg = root / "art.png"
            Image.new("RGB", (1792, 1024), "#080b12").save(bg)

            expected = {
                "wechat": (2256, 960),
                "x": (1600, 900),
                "xhs": (1200, 1600),
            }
            for ratio, (exp_w, exp_h) in expected.items():
                out = root / f"out-{ratio}.png"
                thumb = root / f"thumb-{ratio}.png"
                info = compose_cover.compose_cover(
                    bg_path=bg,
                    solid_bg=False,
                    out_path=out,
                    ratio_name=ratio,
                    theme_name="dark-editorial",
                    eyebrow="SECURITY AUDIT  //  10 AI TOOLS",
                    line1="T3 Code 暴雷后",
                    line2="我扒了10款AI工具",
                    subtitle="开源只读审计 Skill · 谁在背后偷传遥测？",
                    thumb_out=thumb,
                )
                self.assertEqual((info["width"], info["height"]), (exp_w, exp_h))
                with Image.open(out) as im_out, Image.open(thumb) as im_thumb:
                    self.assertEqual(im_out.size, (exp_w, exp_h))
                    self.assertEqual(im_thumb.width, 450)
                    self.assertEqual(im_thumb.height, round(exp_h * (450 / exp_w)))

    def test_all_themes_solid_bg_and_safe_zone_autofit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for theme in ("dark-editorial", "light-swiss", "cool-mono"):
                out = root / f"solid-{theme}.png"
                info = compose_cover.compose_cover(
                    bg_path=None,
                    solid_bg=True,
                    out_path=out,
                    ratio_name="wechat",
                    theme_name=theme,
                    eyebrow="SYSTEM BRIEF",
                    line1="实测拆解十款工具",
                    line2="10款工具谁在偷传数据",
                    subtitle="纯标准库零联网只读核验流程",
                )
                self.assertTrue(out.exists())
                self.assertLessEqual(info["headline_right_x"], info["text_max_x"])

            # Extremely long text beyond 70% scale limit must raise ValueError instead of colliding
            with self.assertRaises(ValueError):
                compose_cover.compose_cover(
                    bg_path=None,
                    solid_bg=True,
                    out_path=root / "overflow.png",
                    ratio_name="wechat",
                    theme_name="dark-editorial",
                    eyebrow="ERR",
                    line1="短行",
                    line2="这是一段故意写得无比冗长且绝对会冲出安全区边界的超长中文标题",
                    subtitle="副标题",
                )

    def test_validate_skill_passes_cleanly(self) -> None:
        ok, errors, meta = validate_skill.validate()
        self.assertTrue(ok, msg=f"Validation errors: {errors}")
        self.assertEqual(meta.get("name"), "dunseek-cover")


if __name__ == "__main__":
    unittest.main(verbosity=2)
