# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Pillow < 9.1 compatibility (Image.Resampling / Transpose / Dither)."""

from __future__ import annotations

from PIL import Image


# Pillow < 9.1 (e.g. Ubuntu 22.04) lacks Image.Resampling / Transpose / Dither.
_RESAMPLE_LANCZOS = getattr(
    getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS
)

_RESAMPLE_BILINEAR = getattr(
    getattr(Image, "Resampling", Image), "BILINEAR", Image.BILINEAR
)

_TRANSPOSE_ROTATE_90 = getattr(
    getattr(Image, "Transpose", Image), "ROTATE_90", Image.ROTATE_90
)

_DITHER_FLOYD = getattr(
    getattr(Image, "Dither", Image), "FLOYDSTEINBERG", Image.FLOYDSTEINBERG
)
