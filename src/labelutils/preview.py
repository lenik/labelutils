# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Full-page PDF previews of rendered raster plans."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Optional, Sequence

from PIL import Image

from .geometry import RasterBackend
from .layout import ImageRenderPlan


def _resolve_dots(
    dpi: Optional[int],
    mm_to_dots: Optional[Callable[..., int]],
    backend: Optional[RasterBackend],
) -> tuple[int, Callable[..., int]]:
    if backend is not None:
        return int(dpi or backend.dpi), mm_to_dots or backend.mm_to_dots
    if dpi is None or mm_to_dots is None:
        raise ValueError("pass backend=, or both dpi= and mm_to_dots=")
    return int(dpi), mm_to_dots


def compose_page_preview(
    plan: ImageRenderPlan,
    *,
    dpi: Optional[int] = None,
    mm_to_dots: Optional[Callable[..., int]] = None,
    backend: Optional[RasterBackend] = None,
) -> Image.Image:
    """Full-page RGB preview (white page + black content) for PDF export."""
    dpi, mm_to_dots = _resolve_dots(dpi, mm_to_dots, backend)
    mono = plan.preview_mono
    if mono is None:
        raise ValueError(f"no preview raster for {plan.path!r} page {plan.page_index}")
    try:
        label_w = int(mm_to_dots(plan.label_w_mm, dpi))
        label_h = int(mm_to_dots(plan.label_h_mm, dpi))
    except TypeError:
        label_w = int(mm_to_dots(plan.label_w_mm, dpi=dpi))
        label_h = int(mm_to_dots(plan.label_h_mm, dpi=dpi))
    canvas = Image.new("1", (max(1, label_w), max(1, label_h)), 1)
    canvas.paste(mono.convert("1"), (plan.placed_x_dots, plan.placed_y_dots))
    return canvas.convert("RGB")


def preview_output_paths(
    prefix: str,
    count: int,
    *,
    ext: str = "pdf",
) -> list[Path]:
    """Map ``-o`` PREFIX to ``prefix_<seq>.ext`` or ``dir/<seq>.ext``."""
    if count < 1:
        return []
    ext = ext.lstrip(".") or "pdf"
    width = max(1, len(str(count)))
    raw = prefix
    as_dir = raw.endswith(("/", "\\")) or Path(raw).is_dir()
    if as_dir:
        directory = Path(raw)
        directory.mkdir(parents=True, exist_ok=True)
        return [directory / f"{i:0{width}d}.{ext}" for i in range(1, count + 1)]
    base = Path(raw)
    if base.parent and str(base.parent) not in ("", "."):
        base.parent.mkdir(parents=True, exist_ok=True)
    return [
        Path(f"{raw}_{i:0{width}d}.{ext}") for i in range(1, count + 1)
    ]


def _save_pdf_pages(
    pages: Sequence[Image.Image],
    path: Path,
    *,
    dpi: int,
) -> None:
    rgb = [p.convert("RGB") for p in pages]
    first, rest = rgb[0], rgb[1:]
    first.save(
        path,
        "PDF",
        resolution=float(dpi),
        save_all=bool(rest),
        append_images=rest,
    )


def open_preview_file(path: Path) -> None:
    """Open *path* with the desktop default handler (best-effort)."""
    path = Path(path)
    opener = shutil.which("xdg-open") or shutil.which("open")
    if opener:
        subprocess.Popen(
            [opener, str(path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return
    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]
        return
    raise RuntimeError(f"no viewer command to open {path}")


def write_preview_pdfs(
    plans: Sequence[ImageRenderPlan],
    *,
    output: Optional[str],
    dpi: Optional[int] = None,
    mm_to_dots: Optional[Callable[..., int]] = None,
    backend: Optional[RasterBackend] = None,
    open_viewer: bool = True,
    temp_prefix: str = "print-preview-",
) -> list[Path]:
    """Write preview PDF(s) from rendered plans.

    * ``output`` unset → one multi-page temp PDF; open it when *open_viewer*.
    * ``output`` set → one PDF per page: ``prefix_N.pdf`` or ``dir/N.pdf``.
    """
    dpi, mm_to_dots = _resolve_dots(dpi, mm_to_dots, backend)
    pages: list[Image.Image] = []
    for plan in plans:
        if plan.preview_mono is None:
            continue
        pages.append(compose_page_preview(plan, dpi=dpi, mm_to_dots=mm_to_dots))
    if not pages:
        return []

    written: list[Path] = []
    if output is None:
        fd, name = tempfile.mkstemp(prefix=temp_prefix, suffix=".pdf")
        os.close(fd)
        path = Path(name)
        _save_pdf_pages(pages, path, dpi=dpi)
        written.append(path)
        print(f"preview: {path}", file=sys.stderr)
        if open_viewer:
            try:
                open_preview_file(path)
            except Exception as e:
                print(f"preview: could not open viewer ({e})", file=sys.stderr)
        return written

    paths = preview_output_paths(output, len(pages), ext="pdf")
    for img, path in zip(pages, paths):
        _save_pdf_pages([img], path, dpi=dpi)
        written.append(path)
        print(f"preview: {path}", file=sys.stderr)
    return written
