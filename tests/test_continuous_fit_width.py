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


if __name__ == "__main__":
    unittest.main()
