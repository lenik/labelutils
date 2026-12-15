# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Locate bundled font/data files under ``assets/`` (dev tree or install)."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator


def assets_dirs() -> list[Path]:
    """Candidate directories that may hold shipped fonts / data files."""
    here = Path(__file__).resolve().parent
    # src/labelutils → repo/assets; installed → …/site-packages/labelutils/assets
    return [
        here / "assets",
        here.parent.parent / "assets",
        Path("/usr/local/share/labelutils/fonts"),
        Path("/usr/share/labelutils/fonts"),
    ]


def iter_asset_files(name: str) -> Iterator[Path]:
    for root in assets_dirs():
        path = root / name
        if path.is_file():
            yield path


def find_asset(name: str) -> Path | None:
    """Return the first existing asset path named *name*, or ``None``."""
    for path in iter_asset_files(name):
        return path
    return None
