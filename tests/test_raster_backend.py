# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""render_images / place_raster drive any RasterBackend."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

import labelutils as lu

from _fakebackend import FakeBackend, Page


class OrientationTests(unittest.TestCase):
    def test_square_paper_keeps_native_aspect(self) -> None:
        self.assertTrue(lu.is_square_paper(60, 60))
        self.assertFalse(lu.is_square_paper(60, 40))
        self.assertEqual(lu.auto_orientation((40, 80), 60, 60), "portrait")
        self.assertEqual(lu.auto_orientation((80, 40), 60, 60), "landscape")
        self.assertEqual(lu.auto_orientation((40, 80), 60, 40), "landscape")


class BackendProtocolTests(unittest.TestCase):
    def test_fake_backend_satisfies_protocols(self) -> None:
        self.assertIsInstance(FakeBackend(), lu.RasterBackend)
        self.assertIsInstance(Page(10, 20), lu.PageGeometry)

    def test_page_box_dots_uses_backend_pitch(self) -> None:
        box = lu.page_box_dots(
            Page(25.4, 50.8), lu.MarginsMm(2.54, 0, 0, 0), backend=FakeBackend(100)
        )
        self.assertEqual(box, (100, 200, 10, 0, 0, 0, 90, 200))


class RenderImagesTests(unittest.TestCase):
    def _png(self, td: str, size=(200, 100)) -> Path:
        path = Path(td) / "x.png"
        Image.new("RGB", size, (0, 0, 0)).save(path)
        return path

    def test_default_post_and_dpi_come_from_backend(self) -> None:
        be = FakeBackend(203)
        with tempfile.TemporaryDirectory() as td:
            jobs = lu.render_images(
                [self._png(td)], Page(40, 30), backend=be, dither="threshold"
            )
        self.assertEqual(len(jobs), 1)
        job, plan = jobs[0]
        self.assertTrue(job.startswith(b"JOB "))
        self.assertEqual(be.jobs[0][2], "eject")
        self.assertLessEqual(plan.placed_w_dots, be.mm_to_dots(40))
        self.assertLessEqual(plan.placed_h_dots, be.mm_to_dots(30))

    def test_explicit_post_overrides_default(self) -> None:
        be = FakeBackend()
        with tempfile.TemporaryDirectory() as td:
            lu.render_images([self._png(td)], Page(40, 30), backend=be, post="cut")
        self.assertEqual(be.jobs[0][2], "cut")

    def test_place_raster_centers_with_margins(self) -> None:
        be = FakeBackend(100)
        img = Image.new("RGB", (10, 10), (0, 0, 0))
        mono, plan = lu.place_raster(
            img,
            Page(25.4, 25.4),
            backend=be,
            margins=lu.MarginsMm(0, 0, 0, 0),
            scale="none",
            dither="threshold",
        )
        self.assertEqual(mono.mode, "1")
        self.assertEqual((plan.placed_x_dots, plan.placed_y_dots), (45, 45))

    def test_preview_uses_backend(self) -> None:
        be = FakeBackend(100)
        img = Image.new("RGB", (10, 10), (0, 0, 0))
        _mono, plan = lu.place_raster(img, Page(25.4, 12.7), backend=be, scale="none")
        page = lu.compose_page_preview(plan, backend=be)
        self.assertEqual(page.size, (100, 50))
        with tempfile.TemporaryDirectory() as td:
            out = lu.write_preview_pdfs([plan], output=td + "/", backend=be)
            self.assertEqual([p.name for p in out], ["1.pdf"])
            self.assertTrue(out[0].exists())

    def test_plan_summary_labels(self) -> None:
        be = FakeBackend(100)
        img = Image.new("RGB", (10, 10), (0, 0, 0))
        _mono, plan = lu.place_raster(img, Page(30, 20), backend=be)
        lines = lu.plan_summary(plan)
        self.assertIn("page_size: 30x20mm", lines)
        lines = lu.plan_summary(plan, size_label="label", raster_label="bitmap")
        self.assertIn("label: 30x20mm", lines)
        self.assertTrue(any(s.startswith("bitmap: ") for s in lines))


if __name__ == "__main__":
    unittest.main()
