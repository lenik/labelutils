# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Docs lay out into paper − margins (printable area)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import labelutils as lu
from _fakebackend import FakeBackend


class DocMarginTests(unittest.TestCase):
    def test_margin_fit_width_no_overflow_tile(self) -> None:
        """Full-paper PDF + margin box used to spill a blank second tile."""
        md = (
            "## Team\n\n"
            "- [x] one item here\n"
            "- [ ] another longer checklist row\n"
            "- [ ] third\n"
        )
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "note.md"
            path.write_text(md, encoding="utf-8")
            geo = type("G", (), {"width_mm": 60.0, "height_mm": 5000.0})()
            backend = FakeBackend(dpi=203)
            jobs = lu.render_document_pages(
                path,
                geo,
                backend=backend,
                scale="fit-width",
                fit="cover",
                fit_count="min",
                margins=lu.MarginsMm(2, 2, 2, 2),
                scale_up=False,
            )
        self.assertEqual(len(jobs), 1)
        _job, plan = jobs[0]
        # Placed inside the margin ring on a 60 mm / 203 dpi page.
        self.assertEqual(plan.placed_x_dots, backend.mm_to_dots(2))
        self.assertLessEqual(plan.image_w_px, backend.mm_to_dots(56) + 2)



    def test_default_margin_is_one_mm(self) -> None:
        m = lu.MarginsMm()
        self.assertEqual(m.left, lu.DEFAULT_MARGIN_MM)
        self.assertEqual(m.top, 1.0)
        self.assertEqual(lu.MarginsMm.parse(None).bottom, 1.0)
        self.assertEqual(lu.MarginsMm.parse("").right, 1.0)


if __name__ == "__main__":
    unittest.main()
