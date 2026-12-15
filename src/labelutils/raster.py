# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Place images on a page and build backend raster jobs."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence, Union

from PIL import Image, ImageOps

from ._pilcompat import _RESAMPLE_LANCZOS
from .dither import _dither_gray
from .geometry import PageGeometry, RasterBackend, is_continuous_geo, page_box_dots
from .layout import (
    ImageRenderPlan,
    _maybe_rotate_for_orientation,
    auto_orientation,
    compute_fit_placement,
    layout_for_fit_count,
    maybe_rotate_for_orientation,
    parse_fit_count,
    resolve_fit_count,
    resolve_scale_fit,
)
from .lengths import DEFAULT_MIN_FILL, MarginsMm
from .names import DitherName, FitCountArg, FitMode, OrientationName, ScaleName
from .tone import (
    HistogramTone,
    ImageAdjust,
    adjust_gray,
    analyze_histogram,
    extract_channel,
    waterline_from_tone,
)


def place_raster(
    img: Image.Image,
    geo: PageGeometry,
    *,
    backend: RasterBackend,
    path: str = "",
    orientation: OrientationName = "auto",
    dither: DitherName = "floyd",
    margins: Optional[MarginsMm] = None,
    threshold: int = 128,
    dpi: Optional[int] = None,
    copies: int = 1,
    scale: ScaleName = "fit",
    fit: FitMode = "cover",
    scale_up: bool = False,
    adjust: Optional[ImageAdjust] = None,
    page_index: int = 1,
    page_count: int = 1,
    apply_orientation: bool = True,
    apply_tone: bool = True,
    auto_waterline: bool = True,
) -> tuple[Image.Image, ImageRenderPlan]:
    """Scale/dither a raster onto one page; return 1-bit image + plan.

    When *auto_waterline* is true, the luminance histogram sets tonality
    (high-key / low-key / …) and shifts the binarization waterline from
    *threshold* (the base). Pass ``auto_waterline=False`` when the user
    locked ``--threshold``.
    """
    dpi = dpi or backend.dpi
    margins = margins or MarginsMm()
    adj = (adjust or ImageAdjust()).clamp()
    scale_n, fit_n = resolve_scale_fit(
        scale=scale, fit=fit, scale_up=scale_up, default_scale="fit"
    )
    if scale_n == "none":
        fit_n = "none"

    if orientation in ("landscape", "portrait"):
        orient = orientation
    else:
        # auto: match paper (portrait photo → rotate onto landscape page).
        orient = auto_orientation(img.size, geo.width_mm, geo.height_mm)
    if apply_orientation:
        img, rotated = _maybe_rotate_for_orientation(img, orient)
    else:
        rotated = False

    _pw, _ph, ml, mt, mr, mb, box_w, box_h = page_box_dots(
        geo, margins, backend=backend, dpi=dpi
    )

    # Single-page object-fit (cover/contain/fill/…). Multi-tile layout is
    # handled by layout_for_fit_count in render_images / docconvert.
    place_fit = fit_n
    if scale_n in ("fit-width", "fit-height") and fit_n == "cover":
        place_fit = "contain"
    allow_up = scale_up or place_fit in ("cover", "fill")

    rw, rh, factor, crop = compute_fit_placement(
        img.size[0],
        img.size[1],
        box_w,
        box_h,
        fit=place_fit,
        allow_upscale=allow_up,
    )
    if place_fit == "none":
        placed = img
        if crop is not None:
            placed = img.crop(crop)
    elif place_fit == "cover":
        resized = img.resize((rw, rh), _RESAMPLE_LANCZOS)
        assert crop is not None
        placed = resized.crop(crop)
    else:
        placed = (
            img.resize((rw, rh), _RESAMPLE_LANCZOS)
            if (rw, rh) != img.size
            else img
        )

    content_w, content_h = placed.size
    # Center within the printable box; the raster canvas carries the offset.
    x = ml + max(0, (box_w - content_w) // 2)
    y = mt + max(0, (box_h - content_h) // 2)

    rgb = placed.convert("RGB")
    if apply_tone:
        gray = extract_channel(rgb, adj.channel)
        gray = adjust_gray(
            gray,
            brightness=adj.brightness,
            contrast=adj.contrast,
            exposure=adj.exposure,
        )
    else:
        gray = extract_channel(rgb, "v") if rgb.mode != "L" else rgb

    tone = analyze_histogram(gray)
    if auto_waterline:
        tone = waterline_from_tone(tone, base_threshold=threshold)
        effective_thr = tone.waterline
    else:
        effective_thr = max(0, min(255, int(threshold)))
        tone = HistogramTone(
            tonality=tone.tonality,
            mean=tone.mean,
            median=tone.median,
            p10=tone.p10,
            p90=tone.p90,
            stdev=tone.stdev,
            waterline=effective_thr,
        )

    mono = _dither_gray(gray, dither, threshold=effective_thr)

    plan = ImageRenderPlan(
        path=path,
        orientation=orient,
        rotated=rotated,
        dither=dither,
        margins=margins,
        label_w_mm=geo.width_mm,
        label_h_mm=geo.height_mm,
        printable_w_mm=round((box_w * 25.4) / dpi, 3),
        printable_h_mm=round((box_h * 25.4) / dpi, 3),
        image_w_px=content_w,
        image_h_px=content_h,
        placed_x_dots=x,
        placed_y_dots=y,
        placed_w_dots=content_w,
        placed_h_dots=content_h,
        copies=max(1, int(copies)),
        scale=scale_n,
        fit=fit_n,
        scale_factor=round(factor, 4),
        page_index=page_index,
        page_count=page_count,
        brightness=adj.brightness,
        contrast=adj.contrast,
        exposure=adj.exposure,
        channel=adj.channel,
        threshold=int(threshold),
        tonality=tone.tonality,
        histo_mean=tone.mean,
        histo_median=tone.median,
        waterline=effective_thr,
        preview_mono=mono,
    )
    return mono, plan


def prepare_image(
    path: Union[str, Path],
    geo: PageGeometry,
    *,
    backend: RasterBackend,
    orientation: OrientationName = "auto",
    dither: DitherName = "floyd",
    margins: Optional[MarginsMm] = None,
    threshold: int = 128,
    dpi: Optional[int] = None,
    copies: int = 1,
    scale: ScaleName = "fit",
    fit: FitMode = "cover",
    scale_up: bool = False,
    adjust: Optional[ImageAdjust] = None,
    auto_waterline: bool = True,
) -> tuple[Image.Image, ImageRenderPlan]:
    path = Path(path)
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    return place_raster(
        img,
        geo,
        backend=backend,
        path=str(path),
        orientation=orientation,
        dither=dither,
        margins=margins,
        threshold=threshold,
        dpi=dpi,
        copies=copies,
        scale=scale,
        fit=fit,
        scale_up=scale_up,
        adjust=adjust,
        auto_waterline=auto_waterline,
    )


def render_images(
    paths: Sequence[Union[str, Path]],
    geo: PageGeometry,
    *,
    backend: RasterBackend,
    orientation: OrientationName = "auto",
    dither: DitherName = "floyd",
    margins: Optional[MarginsMm] = None,
    threshold: int = 128,
    dpi: Optional[int] = None,
    copies: int = 1,
    post: Optional[str] = None,
    scale: ScaleName = "fit",
    fit: FitMode = "cover",
    scale_up: bool = False,
    fit_count: Optional[FitCountArg] = None,
    min_fill: float = DEFAULT_MIN_FILL,
    adjust: Optional[ImageAdjust] = None,
    auto_waterline: bool = True,
) -> list[tuple[bytes, ImageRenderPlan]]:
    scale_n, fit_n = resolve_scale_fit(
        scale=scale, fit=fit, scale_up=scale_up, default_scale="fit"
    )
    dpi = dpi or backend.dpi
    post = backend.default_post if post is None else post
    margins = margins or MarginsMm()
    fc_mode = parse_fit_count(fit_count, default="min")
    # Multi-tile for fit-width/height, or fit when auto/int asks for pages.
    multi = scale_n in ("fit", "fit-width", "fit-height")

    jobs: list[tuple[bytes, ImageRenderPlan]] = []
    for path in paths:
        if multi and scale_n != "none":
            img = ImageOps.exif_transpose(Image.open(path))
            if orientation in ("landscape", "portrait"):
                orient = orientation
            else:
                # Auto: match paper so the long edge uses the page's long edge.
                orient = auto_orientation(img.size, geo.width_mm, geo.height_mm)
            img, _rot = maybe_rotate_for_orientation(img, orient)
            _pw, _ph, ml, mt, mr, mb, box_w, box_h = page_box_dots(
                geo, margins, backend=backend, dpi=dpi
            )
            # Continuous / infinite-length stock: fit-width|fit-height → one
            # content-sized strip (no mid-pagination). Skipping resolve_fit_count
            # avoids multi-column tiles: on a tall virtual page, square/wide
            # content looks "wide" and min would yield C>1.
            if (
                is_continuous_geo(geo)
                and scale_n in ("fit-width", "fit-height")
                and not isinstance(fc_mode, int)
            ):
                mono, plan = place_raster(
                    img,
                    geo,
                    backend=backend,
                    path=str(path),
                    orientation=orient,
                    dither=dither,
                    margins=margins,
                    threshold=threshold,
                    dpi=dpi,
                    copies=copies,
                    scale=scale_n,
                    fit=fit_n,
                    scale_up=scale_up,
                    adjust=adjust,
                    apply_orientation=False,
                    auto_waterline=auto_waterline,
                )
                jobs.append((backend.build_job(mono, geo, plan, post=post), plan))
                continue
            c = resolve_fit_count(
                img.size[0],
                img.size[1],
                box_w,
                box_h,
                mode=fc_mode,
                min_fill=min_fill,
                scale_up=scale_up,
            )
            if scale_n == "fit" and c == 1 and not isinstance(fc_mode, int):
                # Short content: single-page object-fit (readable, no tiling).
                mono, plan = place_raster(
                    img,
                    geo,
                    backend=backend,
                    path=str(path),
                    orientation=orient,
                    dither=dither,
                    margins=margins,
                    threshold=threshold,
                    dpi=dpi,
                    copies=copies,
                    scale=scale_n,
                    fit=fit_n,
                    scale_up=scale_up,
                    adjust=adjust,
                    apply_orientation=False,
                    auto_waterline=auto_waterline,
                )
                jobs.append((backend.build_job(mono, geo, plan, post=post), plan))
                continue
            tiles, factor, _grid = layout_for_fit_count(
                img,
                box_w,
                box_h,
                scale=scale_n,
                fit_count=c,
                allow_upscale=scale_up,
            )
            page_count = len(tiles)
            for i, tile in enumerate(tiles, start=1):
                mono, plan = place_raster(
                    tile,
                    geo,
                    backend=backend,
                    path=str(path),
                    orientation=orient,
                    dither=dither,
                    margins=margins,
                    threshold=threshold,
                    dpi=dpi,
                    copies=copies,
                    scale="fit",
                    fit="fill",
                    scale_up=True,
                    adjust=adjust,
                    page_index=i,
                    page_count=page_count,
                    apply_orientation=False,
                    auto_waterline=auto_waterline,
                )
                plan.scale = scale_n
                plan.fit = fit_n
                plan.scale_factor = round(factor, 4)
                jobs.append((backend.build_job(mono, geo, plan, post=post), plan))
            continue

        mono, plan = prepare_image(
            path,
            geo,
            backend=backend,
            orientation=orientation,
            dither=dither,
            margins=margins,
            threshold=threshold,
            dpi=dpi,
            copies=copies,
            scale=scale_n,
            fit=fit_n,
            scale_up=scale_up,
            adjust=adjust,
            auto_waterline=auto_waterline,
        )
        jobs.append((backend.build_job(mono, geo, plan, post=post), plan))
    return jobs
