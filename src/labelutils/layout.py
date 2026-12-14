# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Page orientation, scale/fit, fit-count tiling and render plans."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from PIL import Image

from ._pilcompat import _RESAMPLE_LANCZOS, _TRANSPOSE_ROTATE_90
from .lengths import DEFAULT_MIN_FILL, MarginsMm
from .names import (
    FIT_MODES,
    SCALE_NAMES,
    ChannelName,
    DitherName,
    FitCountArg,
    FitMode,
    OrientationName,
    ScaleName,
    Tonality,
)


@dataclass
class ImageRenderPlan:
    path: str
    orientation: OrientationName
    rotated: bool
    dither: DitherName
    margins: MarginsMm
    label_w_mm: float
    label_h_mm: float
    printable_w_mm: float
    printable_h_mm: float
    image_w_px: int
    image_h_px: int
    placed_x_dots: int
    placed_y_dots: int
    placed_w_dots: int
    placed_h_dots: int
    copies: int
    scale: ScaleName = "fit"
    fit: FitMode = "cover"
    scale_factor: float = 1.0
    page_index: int = 1
    page_count: int = 1
    brightness: float = 0.0
    contrast: float = 0.0
    exposure: float = 0.0
    channel: ChannelName = "v"
    threshold: int = 128
    tonality: Optional[Tonality] = None
    histo_mean: float = 0.0
    histo_median: float = 0.0
    waterline: int = 128
    # 1-bit content bitmap for --preview PDF (not part of equality/repr).
    preview_mono: Optional[Image.Image] = field(
        default=None, repr=False, compare=False
    )


def default_orientation(label_w_mm: float, label_h_mm: float) -> OrientationName:
    """Paper wider than tall → landscape; else portrait."""
    return "landscape" if label_w_mm >= label_h_mm else "portrait"


def is_square_paper(label_w_mm: float, label_h_mm: float) -> bool:
    """Square page (linerless default height = width): rotation gains nothing."""
    return abs(float(label_w_mm) - float(label_h_mm)) < 0.01


def auto_orientation(
    content_size: tuple[int, int], label_w_mm: float, label_h_mm: float
) -> OrientationName:
    """Auto orientation: match the paper, or keep native aspect on square paper."""
    if is_square_paper(label_w_mm, label_h_mm):
        w, h = content_size
        return "landscape" if w >= h else "portrait"
    return default_orientation(label_w_mm, label_h_mm)


def resolve_orientation(
    requested: Optional[str],
    *,
    label_w_mm: float,
    label_h_mm: float,
    default: OrientationName | str = "paper",
) -> OrientationName:
    """Resolve CLI orientation.

    *default*:
      - ``paper`` — follow label aspect (images historically).
      - ``portrait`` / ``landscape`` — fixed content default (documents).
      - ``native`` — do not rotate; keep source aspect (images).
    """
    if requested in ("landscape", "portrait"):
        return requested  # type: ignore[return-value]
    if default in ("portrait", "landscape"):
        return default  # type: ignore[return-value]
    if default == "native":
        # Caller skips rotation when orientation stays "auto" + apply_orientation
        # uses native; we return paper only as a label for the plan.
        return default_orientation(label_w_mm, label_h_mm)
    return default_orientation(label_w_mm, label_h_mm)


def maybe_rotate_native(img: Image.Image) -> tuple[Image.Image, bool]:
    """No-op rotate — keep the image's native orientation."""
    return img, False


def resolve_scale_fit(
    *,
    scale: Optional[str],
    fit: Optional[str],
    scale_up: bool = False,
    default_scale: ScaleName = "fit",
) -> tuple[ScaleName, FitMode]:
    """Resolve CLI --scale/--fit/--scale-up into (scale, object-fit).

    * ``--fit <object-fit>`` alone implies ``--scale fit``.
    * ``--scale fit|fit-width|fit-height`` kept as-is (not overwritten by --fit).
    * Object-fit default is ``cover`` when scaling; ``none`` when ``--scale none``.
    * ``--scale-up`` allows ``contain`` / fit-width / fit-height to enlarge
      (without it, contain never upscales).
    """
    del scale_up  # used by callers via allow_upscale; kept for API stability
    fit_arg = fit
    scale_arg = scale
    if fit_arg is not None and scale_arg is None:
        scale_arg = "fit"
    if scale_arg is None:
        scale_arg = default_scale
    if scale_arg not in SCALE_NAMES:
        raise ValueError(f"unknown --scale {scale_arg!r}")
    scale_n: ScaleName = scale_arg  # type: ignore[assignment]
    if scale_n == "none":
        return "none", "none"
    mode: FitMode = fit_arg if fit_arg is not None else "cover"  # type: ignore[assignment]
    if mode not in FIT_MODES:
        raise ValueError(f"unknown --fit {mode!r}")
    return scale_n, mode


def parse_fit_count(value: object, *, default: FitCountArg = "min") -> FitCountArg:
    """Parse ``--fit-count``: positive int, ``min``, or ``normal``."""
    if value is None:
        return default
    if isinstance(value, bool):
        raise ValueError(f"invalid --fit-count {value!r}")
    if isinstance(value, int):
        if value < 1:
            raise ValueError("--fit-count must be ≥ 1")
        return value
    if isinstance(value, float):
        if not value.is_integer() or value < 1:
            raise ValueError("--fit-count must be ≥ 1")
        return int(value)
    text = str(value).strip().lower()
    if text in ("min", "normal"):
        return text  # type: ignore[return-value]
    try:
        n = int(text, 10)
    except ValueError as e:
        raise ValueError(
            f"invalid --fit-count {value!r}; use a positive int, 'min', or 'normal'"
        ) from e
    if n < 1:
        raise ValueError("--fit-count must be ≥ 1")
    return n


def resolve_fit_count(
    content_w: float,
    content_h: float,
    page_w: float,
    page_h: float,
    *,
    mode: FitCountArg = "min",
    min_fill: float = DEFAULT_MIN_FILL,
    scale_up: bool = False,
    min_scale: float = 0.0,
) -> int:
    """Choose page count for ``--scale fit`` from content vs one label page.

    *page_w*/*page_h* are one label in the **same orientation as content**
    (e.g. portrait content on landscape stock ⇒ page is ``paper_h × paper_w``).

    ``normal``
        Maximize paper use without extra scale-down: about
        ``aspect × page_cross / page_along`` pages (ceil). Example: aspect
        1:9, page 63×100 → ``9 × 63/100 ≈ 5.67`` → **6** pages.

    ``min`` (default)
        Fewest pages whose cross-axis fill is still ≥ *min_fill* (default
        0.62). Same example → ``ceil(0.62 × 5.67) = 4``.
        Also respects *min_scale* (from ``--min-font-size``) so scale-down
        cannot shrink body text below the floor.

    Without ``--scale-up``, never ask for more pages than native size needs
    (cannot enlarge ink to meet *min_fill*).
    """
    if isinstance(mode, int):
        return max(1, int(mode))

    cw, ch = float(content_w), float(content_h)
    pw, ph = float(page_w), float(page_h)
    if cw <= 0 or ch <= 0 or pw <= 0 or ph <= 0:
        return 1

    fill = max(0.0, min(1.0, float(min_fill)))
    floor = max(0.0, min(1.0, float(min_scale)))

    # Tall vs wide relative to the page aspect → stack axis.
    tall = ch * pw >= cw * ph
    if tall:
        aspect = ch / cw
        n_full = aspect * pw / ph
        native_factor = min(1.0, pw / cw)
        n_native = max(1, math.ceil(ch * native_factor / ph - 1e-12))
    else:
        aspect = cw / ch
        n_full = aspect * ph / pw
        native_factor = min(1.0, ph / ch)
        n_native = max(1, math.ceil(cw * native_factor / pw - 1e-12))

    if mode == "normal":
        n = max(1, math.ceil(n_full - 1e-12))
    else:
        # min: fill floor + optional font-size floor (more pages ⇒ less shrink).
        n = max(1, math.ceil(fill * n_full - 1e-12))
        if floor > 0:
            n = max(n, max(1, math.ceil(floor * n_full - 1e-12)))

    if not scale_up:
        n = min(n, n_native)
    return max(1, int(n))


def slice_grid(
    img: Image.Image,
    tile_w: int,
    tile_h: int,
    *,
    max_tiles: Optional[int] = None,
) -> list[Image.Image]:
    """Slice *img* into tile_w×tile_h pages (row-major). Pads the last cells white."""
    if tile_w <= 0 or tile_h <= 0:
        raise ValueError("invalid tile size")
    cols = max(1, (img.size[0] + tile_w - 1) // tile_w)
    rows = max(1, (img.size[1] + tile_h - 1) // tile_h)
    canvas_w = cols * tile_w
    canvas_h = rows * tile_h
    if img.size != (canvas_w, canvas_h):
        canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
        canvas.paste(img.convert("RGB"), (0, 0))
        img = canvas
    else:
        img = img.convert("RGB")
    tiles: list[Image.Image] = []
    for row in range(rows):
        for col in range(cols):
            if max_tiles is not None and len(tiles) >= max_tiles:
                return tiles
            x0 = col * tile_w
            y0 = row * tile_h
            tiles.append(img.crop((x0, y0, x0 + tile_w, y0 + tile_h)))
    return tiles or [Image.new("RGB", (tile_w, tile_h), (255, 255, 255))]


def layout_for_fit_count(
    img: Image.Image,
    box_w: int,
    box_h: int,
    *,
    scale: ScaleName,
    fit_count: int,
    allow_upscale: bool = True,
    min_scale: float = 0.0,
) -> tuple[list[Image.Image], float, tuple[int, int]]:
    """Scale *img* into label tiles according to --scale + --fit-count C.

    Returns ``(tiles, factor, (cols, rows))``.

    * ``fit`` — pack into ≤C labels along the **dominant** axis (tall →
      vertical stack, wide → horizontal). Used after orientation matching
      so long documents stay readable instead of a hairline on one label.
    * ``fit-width`` — target width = C·page_width; height from aspect → C×X tiles
      when upscaling is allowed.
    * ``fit-height`` — target height = C·page_height; width from aspect → Y×C tiles
      when upscaling is allowed.

    When *allow_upscale* is false, never enlarge (factor ≤ 1): keep the document's
    native size (e.g. rendered font size), but still shrink if it exceeds the
    C-page budget. *min_scale* (from ``--min-font-size``) floors scale-down.
    """
    src = img.convert("RGB")
    sw, sh = src.size
    if sw <= 0 or sh <= 0:
        raise ValueError("empty image for tiling")
    c = max(1, int(fit_count))
    floor = max(0.0, min(1.0, float(min_scale)))

    def _apply_floor(factor: float) -> float:
        if not allow_upscale:
            factor = min(factor, 1.0)
        if floor > 0:
            factor = max(factor, floor)
        return factor

    if scale == "fit":
        # Dominant axis: match how resolve_fit_count counts pages.
        tall = sh * box_w >= sw * box_h
        if tall:
            target_h = box_h * c
            factor = _apply_floor(min(box_w / sw, target_h / sh))
            dw = max(1, int(round(sw * factor)))
            dh = max(1, int(round(sh * factor)))
            scaled = src.resize((dw, dh), _RESAMPLE_LANCZOS)
            canvas_h = min(target_h, max(box_h, ((dh + box_h - 1) // box_h) * box_h))
            canvas = Image.new("RGB", (box_w, canvas_h), (255, 255, 255))
            canvas.paste(scaled, ((box_w - dw) // 2, 0))
            tiles = slice_grid(canvas, box_w, box_h, max_tiles=c)
            return tiles, factor, (1, len(tiles))

        # Wide strip (typical after rotating a long portrait doc onto landscape).
        target_w = box_w * c
        factor = _apply_floor(min(target_w / sw, box_h / sh))
        dw = max(1, int(round(sw * factor)))
        dh = max(1, int(round(sh * factor)))
        scaled = src.resize((dw, dh), _RESAMPLE_LANCZOS)
        cols = min(c, max(1, (dw + box_w - 1) // box_w))
        rows = max(1, (dh + box_h - 1) // box_h)
        canvas = Image.new("RGB", (cols * box_w, rows * box_h), (255, 255, 255))
        y0 = max(0, (box_h - dh) // 2) if rows == 1 else 0
        canvas.paste(scaled, (0, y0))
        return slice_grid(canvas, box_w, box_h, max_tiles=c), factor, (cols, rows)

    if scale == "fit-width":
        # Target width = C·page_width → C×X labels when upscaling.
        target_w = c * box_w
        factor = _apply_floor(target_w / sw)
        dw = max(1, int(round(sw * factor)))
        dh = max(1, int(round(sh * factor)))
        scaled = src.resize((dw, dh), _RESAMPLE_LANCZOS)
        if allow_upscale:
            cols = c  # width forced to C pages; don't lose a column to rounding
        else:
            cols = min(c, max(1, (dw + box_w - 1) // box_w))
        rows = max(1, (dh + box_h - 1) // box_h)
        canvas = Image.new("RGB", (cols * box_w, rows * box_h), (255, 255, 255))
        canvas.paste(scaled, (0, 0))
        return slice_grid(canvas, box_w, box_h), factor, (cols, rows)

    if scale == "fit-height":
        # Target height = C·page_height → Y×C labels when upscaling.
        target_h = c * box_h
        factor = _apply_floor(target_h / sh)
        dw = max(1, int(round(sw * factor)))
        dh = max(1, int(round(sh * factor)))
        scaled = src.resize((dw, dh), _RESAMPLE_LANCZOS)
        if allow_upscale:
            rows = c
        else:
            rows = min(c, max(1, (dh + box_h - 1) // box_h))
        cols = max(1, (dw + box_w - 1) // box_w)
        canvas = Image.new("RGB", (cols * box_w, rows * box_h), (255, 255, 255))
        canvas.paste(scaled, (0, 0))
        return slice_grid(canvas, box_w, box_h), factor, (cols, rows)

    raise ValueError(f"layout_for_fit_count: unsupported scale {scale!r}")


def maybe_rotate_for_orientation(
    img: Image.Image, orientation: OrientationName
) -> tuple[Image.Image, bool]:
    w, h = img.size
    is_landscape = w >= h
    if orientation == "landscape" and not is_landscape:
        return img.transpose(_TRANSPOSE_ROTATE_90), True
    if orientation == "portrait" and is_landscape:
        return img.transpose(_TRANSPOSE_ROTATE_90), True
    return img, False

# Back-compat alias
_maybe_rotate_for_orientation = maybe_rotate_for_orientation


def compute_fit_placement(
    src_w: int,
    src_h: int,
    box_w: int,
    box_h: int,
    *,
    fit: FitMode,
    allow_upscale: bool = True,
) -> tuple[int, int, float, tuple[int, int, int, int] | None]:
    """Return (dest_w, dest_h, factor, optional_center_crop_box_on_resized).

    *fill* — stretch to box (may distort).
    *cover* — scale to cover, center-crop.
    *contain* — scale to fit inside; upscales only when *allow_upscale*.
    *none* — 1:1; crop if larger than box.
    """
    if src_w <= 0 or src_h <= 0 or box_w <= 0 or box_h <= 0:
        raise ValueError("invalid fit dimensions")

    if fit == "fill":
        return box_w, box_h, (box_w / src_w + box_h / src_h) / 2.0, None

    if fit == "none":
        dw, dh = src_w, src_h
        crop = None
        if dw > box_w or dh > box_h:
            left = max(0, (dw - box_w) // 2)
            top = max(0, (dh - box_h) // 2)
            crop = (left, top, left + min(dw, box_w), top + min(dh, box_h))
            dw, dh = min(dw, box_w), min(dh, box_h)
        return dw, dh, 1.0, crop

    if fit == "cover":
        factor = max(box_w / src_w, box_h / src_h)
        rw = max(1, int(round(src_w * factor)))
        rh = max(1, int(round(src_h * factor)))
        left = max(0, (rw - box_w) // 2)
        top = max(0, (rh - box_h) // 2)
        crop = (left, top, left + box_w, top + box_h)
        return rw, rh, factor, crop

    # contain
    factor = min(box_w / src_w, box_h / src_h)
    if not allow_upscale:
        factor = min(factor, 1.0)
    dw = max(1, int(round(src_w * factor)))
    dh = max(1, int(round(src_h * factor)))
    return dw, dh, factor, None


def compute_scale_size(
    src_w: int,
    src_h: int,
    box_w: int,
    box_h: int,
    *,
    scale: ScaleName | str = "fit",
    fit: FitMode = "cover",
    scale_up: bool = False,
) -> tuple[int, int, float]:
    """Single-label size helper → (dest_w, dest_h, factor)."""
    scale_n, fit_n = resolve_scale_fit(
        scale=scale if scale in SCALE_NAMES else "fit",
        fit=None if scale == "none" else fit,
        scale_up=scale_up,
        default_scale="fit",
    )
    if scale_n == "none":
        fit_n = "none"
    # fit-width / fit-height on a *single* label ⇒ contain along that axis.
    if scale_n in ("fit-width", "fit-height"):
        dw, dh, factor, _ = compute_fit_placement(
            src_w,
            src_h,
            box_w,
            box_h,
            fit="contain",
            allow_upscale=scale_up,
        )
        return dw, dh, factor

    dw, dh, factor, _crop = compute_fit_placement(
        src_w,
        src_h,
        box_w,
        box_h,
        fit=fit_n,
        allow_upscale=scale_up or fit_n in ("cover", "fill"),
    )
    if fit_n == "cover":
        return box_w, box_h, factor
    return dw, dh, factor


def trim_whitespace(
    img: Image.Image,
    *,
    bg: tuple[int, int, int] = (255, 255, 255),
    tol: int = 8,
    pad: int = 2,
) -> Image.Image:
    """Crop near-background borders so fit can enlarge real content."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    px = rgb.load()
    br, bg_, bb = bg

    def _near(x: int, y: int) -> bool:
        r, g, b = px[x, y]
        return abs(r - br) <= tol and abs(g - bg_) <= tol and abs(b - bb) <= tol

    top = 0
    while top < h and all(_near(x, top) for x in range(w)):
        top += 1
    if top >= h:
        return img
    bottom = h - 1
    while bottom > top and all(_near(x, bottom) for x in range(w)):
        bottom -= 1
    left = 0
    while left < w and all(_near(left, y) for y in range(top, bottom + 1)):
        left += 1
    right = w - 1
    while right > left and all(_near(right, y) for y in range(top, bottom + 1)):
        right -= 1
    left = max(0, left - pad)
    top = max(0, top - pad)
    right = min(w - 1, right + pad)
    bottom = min(h - 1, bottom + pad)
    return img.crop((left, top, right + 1, bottom + 1))


def plan_summary(
    plan: ImageRenderPlan,
    *,
    size_label: str = "page_size",
    raster_label: str = "raster",
) -> list[str]:
    """Human-readable plan lines; consumers may rename the size/raster keys."""
    m = plan.margins
    lines = [
        f"file: {plan.path}",
        f"page: {plan.page_index}/{plan.page_count}",
        f"{size_label}: {plan.label_w_mm:g}x{plan.label_h_mm:g}mm",
        f"orientation: {plan.orientation}"
        + (" (rotated 90°)" if plan.rotated else ""),
        f"scale: {plan.scale} fit={plan.fit} factor={plan.scale_factor:g}",
        f"dither: {plan.dither}",
        f"channel: {plan.channel} brightness={plan.brightness:g} "
        f"contrast={plan.contrast:g} exposure={plan.exposure:g}",
    ]
    if plan.tonality:
        lines.append(
            f"tonality: {plan.tonality} mean={plan.histo_mean:g} "
            f"median={plan.histo_median:g} "
            f"base_thr={plan.threshold} waterline={plan.waterline}"
        )
    lines.extend(
        [
            f"margins_mm: L={m.left:g} T={m.top:g} R={m.right:g} B={m.bottom:g}",
            f"printable: {plan.printable_w_mm:g}x{plan.printable_h_mm:g}mm",
            f"{raster_label}: {plan.placed_w_dots}x{plan.placed_h_dots} dots "
            f"at ({plan.placed_x_dots},{plan.placed_y_dots}) (centered if smaller)",
            f"copies: {plan.copies}",
        ]
    )
    return lines
