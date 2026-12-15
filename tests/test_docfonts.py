# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import labelutils as lu
from labelutils import docconvert


class DocFontsTests(unittest.TestCase):
    def test_defaults_have_cjk_fallbacks(self) -> None:
        fonts = lu.DocFonts()
        self.assertEqual(
            fonts.sans, lu.format_font_stack(lu.DEFAULT_FONT_SANS)
        )
        self.assertIn("LXGW WenKai", fonts.sans)
        self.assertIn("霞鹜文楷", fonts.sans)
        self.assertIn("Noto Sans CJK SC", fonts.sans)
        self.assertIn("Noto Serif SC", fonts.serif)
        self.assertIn("Noto Serif CJK SC", fonts.serif)
        self.assertNotIn("LXGW WenKai", fonts.serif)
        self.assertIn("Fira Code", fonts.mono)
        self.assertEqual(fonts.family, "")
        self.assertEqual(fonts.size_pt, lu.DEFAULT_DOC_BODY_FONT_PT)
        self.assertIn("LXGW WenKai", fonts.body_stack())
        self.assertIn("Fira Code", fonts.mono_stack())
        # Reliable WeasyPrint faces first; no color-emoji (triggers Amiri).
        self.assertTrue(isinstance(lu.DEFAULT_FONT_SANS, tuple))
        self.assertEqual(lu.DEFAULT_FONT_SANS[0], "Noto Sans")
        self.assertTrue(fonts.sans.strip().startswith("'Noto Sans'"))
        self.assertLess(fonts.sans.find("Noto Sans"), fonts.sans.find("Segoe UI"))
        # Quality CJK faces — do not prefer low-quality substitutes for speed.
        self.assertNotIn("Droid Sans Fallback", fonts.sans)
        self.assertNotIn("迷你简平黑", fonts.sans)
        self.assertNotIn("Color Emoji", fonts.sans)
        self.assertNotIn("Color Emoji", fonts.serif)
        # Sans CJK: 霞鹜文楷 ahead of Noto Sans CJK and before generic
        # sans-serif (fontconfig OTC); serif CJK: Noto Serif SC.
        self.assertLess(
            fonts.sans.find("LXGW WenKai"),
            fonts.sans.find("Noto Sans CJK SC"),
        )
        self.assertLess(
            fonts.sans.find("LXGW WenKai"),
            fonts.sans.find("sans-serif"),
        )
        self.assertLess(
            fonts.serif.find("Noto Serif SC"),
            fonts.serif.find("Noto Serif CJK SC"),
        )

    def test_lxgw_system_font_present(self) -> None:
        """Requires Debian fonts-lxgw-wenkai (or equivalent) installed."""
        path = lu.lxgw_wenkai_path()
        self.assertIsNotNone(path)
        assert path is not None
        self.assertTrue(path.is_file())
        self.assertIn("@font-face", lu.bundled_font_face_css())
        self.assertIn("LXGW WenKai", lu.bundled_font_face_css())

    def test_format_font_stack_quotes_and_generics(self) -> None:
        self.assertEqual(
            lu.format_font_stack("Noto Sans", "sans-serif"),
            "'Noto Sans', sans-serif",
        )
        self.assertEqual(
            lu.format_font_stack(["DejaVu Sans", "monospace"]),
            "'DejaVu Sans', monospace",
        )

    def test_html_wrap_left_aligns_body(self) -> None:
        html = docconvert._html_wrap("<p>x</p>", fonts=lu.DocFonts())
        self.assertIn("text-align:left", html)
        self.assertIn("word-spacing:normal", html)
        # body rule must close with a single `}` (not `}}`) before pre/code.
        self.assertIn("letter-spacing:normal;}pre,code,kbd,samp{", html)
        self.assertNotIn("letter-spacing:normal;}}pre", html)
        self.assertIn("@font-face", html)
        self.assertIn("LXGW WenKai", html)

    def test_clamp_restores_blank_stacks_and_floors_sizes(self) -> None:
        fonts = lu.DocFonts(
            family="  ",
            sans="",
            serif=" ",
            mono="",
            size_pt=0,
            line_height=0.2,
        ).clamp()
        self.assertEqual(fonts.family, "")
        self.assertEqual(fonts.sans, lu.format_font_stack(lu.DEFAULT_FONT_SANS))
        self.assertEqual(fonts.serif, lu.format_font_stack(lu.DEFAULT_FONT_SERIF))
        self.assertEqual(fonts.mono, lu.format_font_stack(lu.DEFAULT_FONT_MONO))
        self.assertEqual(fonts.size_pt, 1.0)
        self.assertEqual(fonts.line_height, 1.0)

    def test_clamp_accepts_name_tuples(self) -> None:
        """Callers may pass DEFAULT_FONT_* tuples (pre-format_font_stack)."""
        fonts = lu.DocFonts(
            sans=lu.DEFAULT_FONT_SANS,
            serif=lu.DEFAULT_FONT_SERIF,
            mono=lu.DEFAULT_FONT_MONO,
        ).clamp()
        self.assertEqual(fonts.sans, lu.format_font_stack(lu.DEFAULT_FONT_SANS))
        self.assertEqual(fonts.serif, lu.format_font_stack(lu.DEFAULT_FONT_SERIF))
        self.assertEqual(fonts.mono, lu.format_font_stack(lu.DEFAULT_FONT_MONO))
        self.assertIsInstance(fonts.sans, str)

    def test_family_appended_as_fallback(self) -> None:
        fonts = lu.DocFonts(
            family="Last Resort",
            sans="Foo Sans",
            serif="Foo Serif",
            mono="Foo Mono",
        ).clamp()
        self.assertEqual(fonts.body, "sans")
        self.assertEqual(fonts.body_stack(), "'Foo Sans', 'Last Resort'")
        self.assertEqual(fonts.serif_stack(), "'Foo Serif', 'Last Resort'")
        self.assertEqual(fonts.mono_stack(), "'Foo Mono', 'Last Resort'")

    def test_parse_font_weight(self) -> None:
        self.assertEqual(lu.parse_font_weight(None), "400")
        self.assertEqual(lu.parse_font_weight("light"), "300")
        self.assertEqual(lu.parse_font_weight("Regular"), "400")
        self.assertEqual(lu.parse_font_weight("bold"), "700")
        self.assertEqual(lu.parse_font_weight("semi-bold"), "600")
        self.assertEqual(lu.parse_font_weight(200), "200")
        self.assertEqual(lu.parse_font_weight("600"), "600")
        with self.assertRaises(ValueError):
            lu.parse_font_weight("huge")
        with self.assertRaises(ValueError):
            lu.parse_font_weight(0)
        fonts = lu.DocFonts(weight="Light").clamp()
        self.assertEqual(fonts.weight, "300")
        html = docconvert._html_wrap(
            "<p>x</p>",
            fonts=lu.DocFonts(weight="bold").clamp(),
        )
        self.assertIn("font-weight:700;", html)

    def test_body_role_selects_stack(self) -> None:
        base = dict(sans="Foo Sans", serif="Foo Serif", mono="Foo Mono")
        self.assertEqual(
            lu.DocFonts(**base, body="sans").clamp().body_stack(), "'Foo Sans'"
        )
        self.assertEqual(
            lu.DocFonts(**base, body="serif").clamp().body_stack(), "'Foo Serif'"
        )
        self.assertEqual(
            lu.DocFonts(**base, body="mono").clamp().body_stack(), "'Foo Mono'"
        )
        # Invalid role falls back to sans.
        self.assertEqual(
            lu.DocFonts(**base, body="comic").clamp().body,  # type: ignore[arg-type]
            "sans",
        )
        html = docconvert._html_wrap(
            "<p>x</p>",
            fonts=lu.DocFonts(**base, body="serif").clamp(),
        )
        self.assertIn("body{font-family:'Foo Serif';", html)

    def test_html_wrap_uses_fonts(self) -> None:
        html = docconvert._html_wrap(
            "<p>x</p>",
            page_w_mm=60,
            page_h_mm=60,
            fonts=lu.DocFonts(
                sans="Foo Sans",
                serif="Foo Serif",
                mono="Foo Mono",
                family="Fallback",
                size_pt=8,
                line_height=1.5,
            ),
        )
        self.assertIn("font-family:'Foo Sans', 'Fallback'", html)
        self.assertIn("font-family:'Foo Mono', 'Fallback'", html)
        self.assertIn("font-family:'Foo Serif', 'Fallback'", html)
        self.assertIn("font-size:8pt", html)
        self.assertIn("line-height:1.5", html)
        self.assertIn("size:60mm 60mm", html)

    def test_min_scale_for_font(self) -> None:
        self.assertAlmostEqual(lu.min_scale_for_font(6.0), 6.0 / 11.0)
        self.assertEqual(lu.min_scale_for_font(20.0), 1.0)


class ClassifyTests(unittest.TestCase):
    def test_classify(self) -> None:
        imgs, docs, unk = lu.classify_inputs(["a.png", "b.PDF", "c.md", "d.xyz"])
        self.assertEqual([p.suffix.lower() for p in imgs], [".png"])
        self.assertEqual(sorted(p.suffix.lower() for p in docs), [".md", ".pdf"])
        self.assertEqual([p.suffix for p in unk], [".xyz"])

    def test_looks_like_text(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            txt = Path(td) / "README"
            txt.write_text("hello 你好\n", encoding="utf-8")
            gbk = Path(td) / "NOTES"
            gbk.write_bytes("中文".encode("gb18030"))
            binary = Path(td) / "blob"
            binary.write_bytes(b"\x89PNG\r\n\x1a\n\0\0")
            self.assertTrue(lu.looks_like_text(txt))
            self.assertTrue(lu.looks_like_text(gbk))
            self.assertFalse(lu.looks_like_text(binary))
            self.assertFalse(lu.looks_like_text(Path(td) / "missing"))


if __name__ == "__main__":
    unittest.main()
