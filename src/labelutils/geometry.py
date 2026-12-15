# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Page geometry and raster backend protocols (protocol-agnostic)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional, Protocol, runtime_checkable

from PIL import Image

if TYPE_CHECKING:
    from .layout import ImageRenderPlan


@runtime_checkable
class PageGeometry(Protocol):
    """Physical page (label / paper) size in millimetres."""

    @property
    def width_mm(self) -> float: ...

    @property
    def height_mm(self) -> float: ...


def is_continuous_geo(geo: object) -> bool:
    """True for unfixed-length / infinite-roll stock (``geo.continuous``).

    Callers may use a tall virtual ``height_mm`` for layout only; emit paths
    size the strip to content. Continuous + ``fit-width`` must stay one
    page — ``resolve_fit_count`` on a very tall page can otherwise treat
    square/wide content as needing multiple *width* tiles.
    """
    return bool(getattr(geo, "continuous", False))


@runtime_checkable
class RasterBackend(Protocol):
    """Printer-language backend: dot pitch, 1-bit packing and job framing.

    Bit polarity of :meth:`pack_1bit_rows` is backend-specific (TSPL BITMAP
    burns *cleared* bits, ESC/POS GS v 0 burns *set* bits), so packing never
    lives in labelutils.
    """

    dpi: int
    default_post: str

    def mm_to_dots(self, mm: float, *, dpi: Optional[int] = None) -> int: ...

    def pack_1bit_rows(self, img: Image.Image) -> tuple[bytes, int, int]: ...

    def build_job(
        self,
        mono: Image.Image,
        geo: PageGeometry,
        plan: "ImageRenderPlan",
        *,
        post: str,
    ) -> bytes: ...


def page_box_dots(
    geo: PageGeometry,
    margins,
    *,
    backend: RasterBackend,
    dpi: Optional[int] = None,
) -> tuple[int, int, int, int, int, int, int, int]:
    """Return ``(page_w, page_h, ml, mt, mr, mb, box_w, box_h)`` in dots."""
    d = dpi or backend.dpi
    page_w = backend.mm_to_dots(geo.width_mm, dpi=d)
    page_h = backend.mm_to_dots(geo.height_mm, dpi=d)
    ml = backend.mm_to_dots(margins.left, dpi=d)
    mt = backend.mm_to_dots(margins.top, dpi=d)
    mr = backend.mm_to_dots(margins.right, dpi=d)
    mb = backend.mm_to_dots(margins.bottom, dpi=d)
    box_w = max(1, page_w - ml - mr)
    box_h = max(1, page_h - mt - mb)
    return page_w, page_h, ml, mt, mr, mb, box_w, box_h
