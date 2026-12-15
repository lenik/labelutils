# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Continuous stock + fit-width must stay one strip (no width-tiling)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

import labelutils as lu
from _fakebackend import FakeBackend


class _ContGeo:
    width_mm = 60.0
    height_mm = 5000.0
    continuous = True


class ContinuousFitWidthTests(unittest.TestCase):
    def test_square_image_is_single_strip(self) -> None:
        """Square content on a tall virtual page used to yield fit_count=3."""
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sq.png"
            Image.new("RGB", (1254, 1254), (40, 40, 40)).save(path)
            jobs = lu.render_images(
                [path],
                _ContGeo(),
                backend=FakeBackend(dpi=203),
                scale="fit-width",
                fit="cover",
                fit_count="min",
                margins=lu.MarginsMm(2, 2, 2, 2),
                scale_up=False,
            )
        self.assertEqual(len(jobs), 1)
        _job, plan = jobs[0]
        self.assertEqual(plan.page_count, 1)
        self.assertEqual(plan.scale, "fit-width")

    def test_document_fit_width_skips_tall_page_pad(self) -> None:
        """Docs must not pad fit-width tiles to CONTINUOUS 5000 mm height."""
        from unittest import mock

        content = Image.new("RGB", (400, 200), (30, 30, 30))

        def _fake_pdf(path, work, **kwargs):
            out = Path(work) / "x.pdf"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"%PDF-fake")
            return out

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "note.md"
            path.write_text("# hi\n", encoding="utf-8")
            with mock.patch(
                "labelutils.docconvert.document_to_pdf", side_effect=_fake_pdf
            ), mock.patch(
                "labelutils.docconvert.pdf_to_images", return_value=[content]
            ):
                jobs = lu.render_document_pages(
                    path,
                    _ContGeo(),
                    backend=FakeBackend(dpi=203),
                    scale="fit-width",
                    fit="cover",
                    fit_count="min",
                    margins=lu.MarginsMm(1, 1, 1, 1),
                )
        self.assertEqual(len(jobs), 1)
        _job, plan = jobs[0]
        self.assertEqual(plan.page_count, 1)
        self.assertEqual(plan.scale, "fit-width")
        # Content-sized (plus margins), not ~40k dots of virtual page height.
        self.assertLess(plan.image_h_px, 2000)
        self.assertLess(plan.placed_h_dots, 2000)


if __name__ == "__main__":
    unittest.main()
