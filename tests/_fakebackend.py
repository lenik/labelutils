# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Minimal RasterBackend for tests (set bit = black, plain framing)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PIL import Image


@dataclass(frozen=True)
class Page:
    width_mm: float
    height_mm: float


class FakeBackend:
    default_post = "eject"

    def __init__(self, dpi: int = 300) -> None:
        self.dpi = dpi
        self.jobs: list[tuple[int, int, str]] = []

    def mm_to_dots(self, mm: float, *, dpi: Optional[int] = None) -> int:
        return int(round(mm * (dpi or self.dpi) / 25.4))

    def pack_1bit_rows(self, img: Image.Image) -> tuple[bytes, int, int]:
        w, h = img.size
        wb = (w + 7) // 8
        out = bytearray(wb * h)
        px = img.convert("1").load()
        for y in range(h):
            for x in range(w):
                if px[x, y] == 0:
                    out[y * wb + (x >> 3)] |= 0x80 >> (x & 7)
        return bytes(out), wb, h

    def build_job(self, mono, geo, plan, *, post: str) -> bytes:
        data, wb, h = self.pack_1bit_rows(mono)
        self.jobs.append((plan.placed_x_dots, plan.placed_y_dots, post))
        head = f"JOB {plan.placed_x_dots},{plan.placed_y_dots},{wb},{h} {post}\n"
        return head.encode("ascii") + data
