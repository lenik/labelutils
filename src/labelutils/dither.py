# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""1-bit dithering kernels (Floyd/Atkinson/…, blue-noise, Ostromoukhov, Zhou-Fang, structure-aware)."""

from __future__ import annotations

from typing import Sequence

from PIL import Image, ImageOps

from ._pilcompat import _DITHER_FLOYD
from .names import DitherName
from .tone import extract_channel


def _error_diffuse_gray(
    gray: Image.Image,
    offsets: Sequence[tuple[int, int, int]],
    divisor: int,
    *,
    threshold: int = 128,
) -> Image.Image:
    """Serpentine error-diffusion → mode ``1`` (0=black, 255=white).

    *offsets*: (dx, dy, weight) relative to current pixel; only +y / ±x ahead.
    """
    if gray.mode != "L":
        gray = gray.convert("L")
    w, h = gray.size
    # float buffer so diffused error accumulates
    buf = [[float(gray.getpixel((x, y))) for x in range(w)] for y in range(h)]
    out = Image.new("1", (w, h))
    op = out.load()
    thr = float(threshold)
    for y in range(h):
        # Serpentine: alternate scan direction to break worm artifacts.
        x_range = range(w) if (y % 2 == 0) else range(w - 1, -1, -1)
        mirror = -1 if (y % 2 == 1) else 1
        for x in x_range:
            old = buf[y][x]
            new = 0.0 if old < thr else 255.0
            op[x, y] = 0 if new < 128 else 255
            err = old - new
            for dx, dy, weight in offsets:
                nx = x + dx * mirror
                ny = y + dy
                if 0 <= nx < w and 0 <= ny < h:
                    buf[ny][nx] += err * (weight / divisor)
    return out

# Ostromoukhov (SIGGRAPH 2001) key intensities → (→, ↙, ↓) weights (sum=1).
# Intermediate levels are linearly interpolated.
_OSTRO_KEYS: tuple[tuple[int, float, float, float], ...] = (
    (0, 0.4375, 0.1875, 0.3125),
    (64, 0.5000, 0.1875, 0.3125),
    (85, 0.5625, 0.1875, 0.2500),
    (96, 0.6250, 0.1875, 0.1875),
    (112, 0.6875, 0.1875, 0.1250),
    (128, 0.4375, 0.1875, 0.3125),
    (144, 0.3750, 0.2500, 0.3750),
    (160, 0.3125, 0.3125, 0.3750),
    (170, 0.2500, 0.3750, 0.3750),
    (192, 0.1875, 0.4375, 0.3750),
    (213, 0.1250, 0.4375, 0.4375),
    (255, 0.4375, 0.1875, 0.3125),
)


def _ostro_weights(level: int) -> tuple[float, float, float]:
    g = max(0, min(255, int(level)))
    for i in range(len(_OSTRO_KEYS) - 1):
        g0, a0, b0, c0 = _OSTRO_KEYS[i]
        g1, a1, b1, c1 = _OSTRO_KEYS[i + 1]
        if g0 <= g <= g1:
            if g1 == g0:
                return a0, b0, c0
            t = (g - g0) / (g1 - g0)
            return (
                a0 + (a1 - a0) * t,
                b0 + (b1 - b0) * t,
                c0 + (c1 - c0) * t,
            )
    return _OSTRO_KEYS[-1][1], _OSTRO_KEYS[-1][2], _OSTRO_KEYS[-1][3]


def _sobel_mag(gray: Image.Image) -> list[list[float]]:
    """Normalized 0..1 Sobel magnitude for structure-aware diffusion."""
    if gray.mode != "L":
        gray = gray.convert("L")
    w, h = gray.size
    px = gray.load()
    # Pad by clamping
    def at(x: int, y: int) -> float:
        return float(px[max(0, min(w - 1, x)), max(0, min(h - 1, y))])

    mag = [[0.0] * w for _ in range(h)]
    peak = 1e-6
    for y in range(h):
        for x in range(w):
            gx = (
                -at(x - 1, y - 1)
                + at(x + 1, y - 1)
                - 2 * at(x - 1, y)
                + 2 * at(x + 1, y)
                - at(x - 1, y + 1)
                + at(x + 1, y + 1)
            )
            gy = (
                -at(x - 1, y - 1)
                - 2 * at(x, y - 1)
                - at(x + 1, y - 1)
                + at(x - 1, y + 1)
                + 2 * at(x, y + 1)
                + at(x + 1, y + 1)
            )
            m = (gx * gx + gy * gy) ** 0.5
            mag[y][x] = m
            if m > peak:
                peak = m
    inv = 1.0 / peak
    for y in range(h):
        for x in range(w):
            mag[y][x] *= inv
    return mag


def _bluenoise_gray(gray: Image.Image, *, threshold: int = 128) -> Image.Image:
    from ._bluenoise64 import BLUE_NOISE_64

    if gray.mode != "L":
        gray = gray.convert("L")
    px = gray.load()
    w, h = gray.size
    out = Image.new("1", (w, h))
    op = out.load()
    # Shift mask so *threshold* still maps mid-gray ≈ 50% dots.
    shift = float(threshold) - 128.0
    for y in range(h):
        row = BLUE_NOISE_64[y & 63]
        for x in range(w):
            t = row[x & 63] + shift
            op[x, y] = 0 if px[x, y] < t else 255
    return out


def _ostromoukhov_gray(gray: Image.Image, *, threshold: int = 128) -> Image.Image:
    """Variable-coefficient 3-neighbor error diffusion (Ostromoukhov)."""
    if gray.mode != "L":
        gray = gray.convert("L")
    w, h = gray.size
    buf = [[float(gray.getpixel((x, y))) for x in range(w)] for y in range(h)]
    out = Image.new("1", (w, h))
    op = out.load()
    thr = float(threshold)
    for y in range(h):
        forward = y % 2 == 0
        x_range = range(w) if forward else range(w - 1, -1, -1)
        for x in x_range:
            old = buf[y][x]
            # Tone used for coefficient lookup = original-ish (clamped).
            tone = int(max(0, min(255, round(old))))
            new = 0.0 if old < thr else 255.0
            op[x, y] = 0 if new < 128 else 255
            err = old - new
            c_right, c_dl, c_down = _ostro_weights(tone)
            dx = 1 if forward else -1
            nx = x + dx
            if 0 <= nx < w:
                buf[y][nx] += err * c_right
            if y + 1 < h:
                buf[y + 1][x] += err * c_down
                ndx = x - dx  # down-left relative to scan direction
                if 0 <= ndx < w:
                    buf[y + 1][ndx] += err * c_dl
    return out


def _zhoufang_gray(gray: Image.Image, *, threshold: int = 128) -> Image.Image:
    """Zhou–Fang style: FS diffusion + intensity-dependent threshold modulation."""
    from ._bluenoise64 import BLUE_NOISE_64

    if gray.mode != "L":
        gray = gray.convert("L")
    w, h = gray.size
    buf = [[float(gray.getpixel((x, y))) for x in range(w)] for y in range(h)]
    out = Image.new("1", (w, h))
    op = out.load()
    # FS weights / 16
    offsets = ((1, 0, 7), (-1, 1, 3), (0, 1, 5), (1, 1, 1))
    for y in range(h):
        forward = y % 2 == 0
        x_range = range(w) if forward else range(w - 1, -1, -1)
        mirror = 1 if forward else -1
        for x in x_range:
            old = buf[y][x]
            # Modulation amplitude peaks at midtones, low at extremes.
            mid = 1.0 - abs(old - 128.0) / 128.0
            bn = BLUE_NOISE_64[y & 63][x & 63] / 255.0  # 0..1
            thr = float(threshold) + (bn - 0.5) * 64.0 * mid
            new = 0.0 if old < thr else 255.0
            op[x, y] = 0 if new < 128 else 255
            err = old - new
            for dx, dy, weight in offsets:
                nx = x + dx * mirror
                ny = y + dy
                if 0 <= nx < w and 0 <= ny < h:
                    buf[ny][nx] += err * (weight / 16.0)
    return out


def _structure_gray(gray: Image.Image, *, threshold: int = 128) -> Image.Image:
    """Structure-aware ED: keep edges sharp, diffuse in smooth regions."""
    if gray.mode != "L":
        gray = gray.convert("L")
    edge = _sobel_mag(gray)
    w, h = gray.size
    buf = [[float(gray.getpixel((x, y))) for x in range(w)] for y in range(h)]
    out = Image.new("1", (w, h))
    op = out.load()
    offsets = ((1, 0, 7), (-1, 1, 3), (0, 1, 5), (1, 1, 1))
    for y in range(h):
        forward = y % 2 == 0
        x_range = range(w) if forward else range(w - 1, -1, -1)
        mirror = 1 if forward else -1
        for x in x_range:
            old = buf[y][x]
            e = edge[y][x]
            # Strong edges → harder threshold (less midtone dithering).
            thr = float(threshold) + (e - 0.35) * 40.0
            new = 0.0 if old < thr else 255.0
            op[x, y] = 0 if new < 128 else 255
            err = old - new
            # Reduce diffusion across structure so strokes stay crisp.
            diffuse = err * (1.0 - 0.85 * e)
            for dx, dy, weight in offsets:
                nx = x + dx * mirror
                ny = y + dy
                if 0 <= nx < w and 0 <= ny < h:
                    # Further attenuate if neighbor is also an edge.
                    scale = 1.0 - 0.5 * edge[ny][nx]
                    buf[ny][nx] += diffuse * (weight / 16.0) * scale
    return out


def _dither_gray(
    gray: Image.Image, method: DitherName, *, threshold: int = 128
) -> Image.Image:
    """Return mode '1' image (0=black, 255=white) from an ``L`` source."""
    if gray.mode != "L":
        gray = gray.convert("L")
    if method == "none" or method == "threshold":
        return gray.point(lambda p: 0 if p < threshold else 255, mode="1")
    if method == "floyd":
        # Pillow FS is fine; keep for speed. (Non-serpentine.)
        return gray.convert("1", dither=_DITHER_FLOYD)
    if method == "bluenoise":
        return _bluenoise_gray(gray, threshold=threshold)
    if method == "ostromoukhov":
        return _ostromoukhov_gray(gray, threshold=threshold)
    if method == "zhoufang":
        return _zhoufang_gray(gray, threshold=threshold)
    if method == "structure":
        return _structure_gray(gray, threshold=threshold)
    if method == "atkinson":
        # Bill Atkinson (Mac): diffuse 6/8, discard 1/4 → lighter, graphic.
        return _error_diffuse_gray(
            gray,
            (
                (1, 0, 1),
                (2, 0, 1),
                (-1, 1, 1),
                (0, 1, 1),
                (1, 1, 1),
                (0, 2, 1),
            ),
            8,
            threshold=threshold,
        )
    if method == "jarvis":
        # Jarvis–Judice–Ninke: wide kernel, smooth gradients.
        return _error_diffuse_gray(
            gray,
            (
                (1, 0, 7),
                (2, 0, 5),
                (-2, 1, 3),
                (-1, 1, 5),
                (0, 1, 7),
                (1, 1, 5),
                (2, 1, 3),
                (-2, 2, 1),
                (-1, 2, 3),
                (0, 2, 5),
                (1, 2, 3),
                (2, 2, 1),
            ),
            48,
            threshold=threshold,
        )
    if method == "stucki":
        return _error_diffuse_gray(
            gray,
            (
                (1, 0, 8),
                (2, 0, 4),
                (-2, 1, 2),
                (-1, 1, 4),
                (0, 1, 8),
                (1, 1, 4),
                (2, 1, 2),
                (-2, 2, 1),
                (-1, 2, 2),
                (0, 2, 4),
                (1, 2, 2),
                (2, 2, 1),
            ),
            42,
            threshold=threshold,
        )
    if method == "ordered":
        # 8×8 Bayer — better tonal steps than 4×4 for anime/halftone.
        bayer8 = (
            (0, 48, 12, 60, 3, 51, 15, 63),
            (32, 16, 44, 28, 35, 19, 47, 31),
            (8, 56, 4, 52, 11, 59, 7, 55),
            (40, 24, 36, 20, 43, 27, 39, 23),
            (2, 50, 14, 62, 1, 49, 13, 61),
            (34, 18, 46, 30, 33, 17, 45, 29),
            (10, 58, 6, 54, 9, 57, 5, 53),
            (42, 26, 38, 22, 41, 25, 37, 21),
        )
        px = gray.load()
        w, h = gray.size
        out = Image.new("1", (w, h))
        op = out.load()
        # Map threshold so 128 still ≈ mid-gray with matrix center.
        scale = (threshold / 128.0) if threshold else 1.0
        for y in range(h):
            for x in range(w):
                t = (bayer8[y & 7][x & 7] / 64.0) * 255.0 * scale
                op[x, y] = 0 if px[x, y] < t else 255
        return out
    raise ValueError(f"unknown dither {method!r}")


def _dither(img: Image.Image, method: DitherName, *, threshold: int = 128) -> Image.Image:
    """Return mode '1' image; uses HSV value unless *img* is already ``L``."""
    if img.mode == "L":
        gray = img
    else:
        gray = extract_channel(ImageOps.exif_transpose(img), "v")
    return _dither_gray(gray, method, threshold=threshold)


# Public names for the private kernels above.
dither_gray = _dither_gray
dither_image = _dither
