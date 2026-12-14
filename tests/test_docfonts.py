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
        self.assertIn("Noto Sans CJK SC", fonts.sans)
        self.assertIn("Noto Serif CJK", fonts.serif)
        self.assertIn("Fira Code", fonts.mono)
        self.assertEqual(fonts.family, "")
        self.assertEqual(fonts.size_pt, lu.DEFAULT_DOC_BODY_FONT_PT)
        self.assertIn("Noto Sans CJK SC", fonts.body_stack())
        self.assertIn("Fira Code", fonts.mono_stack())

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
        self.assertEqual(fonts.sans, lu.DEFAULT_FONT_SANS)
        self.assertEqual(fonts.serif, lu.DEFAULT_FONT_SERIF)
        self.assertEqual(fonts.mono, lu.DEFAULT_FONT_MONO)
        self.assertEqual(fonts.size_pt, 1.0)
        self.assertEqual(fonts.line_height, 1.0)

    def test_family_appended_as_fallback(self) -> None:
        fonts = lu.DocFonts(
            family="Last Resort",
            sans="Foo Sans",
            serif="Foo Serif",
            mono="Foo Mono",
        ).clamp()
        self.assertEqual(fonts.body_stack(), "Foo Sans, Last Resort")
        self.assertEqual(fonts.serif_stack(), "Foo Serif, Last Resort")
        self.assertEqual(fonts.mono_stack(), "Foo Mono, Last Resort")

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
        self.assertIn("font-family:Foo Sans, Fallback", html)
        self.assertIn("font-family:Foo Mono, Fallback", html)
        self.assertIn("font-family:Foo Serif, Fallback", html)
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
