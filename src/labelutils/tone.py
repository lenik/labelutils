# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Image-type presets, tone adjustment and histogram waterline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PIL import Image, ImageEnhance

from ._pilcompat import _RESAMPLE_BILINEAR
from .names import (
    CHANNEL_NAMES,
    DITHER_NAMES,
    IMAGE_TYPE_ALIASES,
    IMAGE_TYPE_NAMES,
    ChannelName,
    DitherName,
    ImageType,
    Tonality,
)


@dataclass
class ImageAdjust:
    """Tone / channel controls applied before dither (images)."""

    brightness: float = 0.0  # -1 .. 1
    contrast: float = 0.0  # -1 .. 1
    exposure: float = 0.0  # -1 .. 1 (EV-like, ×2^exposure)
    channel: ChannelName = "v"

    def clamp(self) -> "ImageAdjust":
        def _c(v: float) -> float:
            return max(-1.0, min(1.0, float(v)))

        ch = self.channel.lower()  # type: ignore[assignment]
        if ch not in CHANNEL_NAMES:
            raise ValueError(f"channel must be one of {', '.join(CHANNEL_NAMES)}")
        return ImageAdjust(
            brightness=_c(self.brightness),
            contrast=_c(self.contrast),
            exposure=_c(self.exposure),
            channel=ch,  # type: ignore[arg-type]
        )


@dataclass(frozen=True)
class ImagePreset:
    """Dither + tone defaults for a subject type (thermal 1-bit)."""

    dither: DitherName
    brightness: float = 0.0
    contrast: float = 0.0
    exposure: float = 0.0
    channel: ChannelName = "v"
    threshold: int = 128
    note: str = ""

# Tuned for 203 dpi thermal dot-gain. Presets prefer modern kernels where they
# beat classic FS/Atkinson on the subject class (see docs dither gallery).
IMAGE_PRESETS: dict[ImageType, ImagePreset] = {
    "portrait": ImagePreset(
        dither="zhoufang",
        brightness=0.05,
        contrast=0.08,
        note="skin/faces: Zhou–Fang threshold modulation → clean tone, few worms",
    ),
    "animal": ImagePreset(
        dither="zhoufang",
        brightness=0.10,
        contrast=0.12,
        note="fur/eyes: Zhou–Fang keeps midtone texture without muddy FS worms",
    ),
    "food": ImagePreset(
        dither="ostromoukhov",
        brightness=0.10,
        contrast=0.08,
        note="gloss/texture: Ostromoukhov variable weights reduce worming vs FS",
    ),
    "landscape": ImagePreset(
        dither="ostromoukhov",
        brightness=0.12,
        contrast=0.05,
        note="skies/gradients: Ostromoukhov smooths continuous tone without worms",
    ),
    "product": ImagePreset(
        dither="structure",
        brightness=0.12,
        contrast=0.10,
        note="product edges on light bg: structure-aware keeps outlines sharp",
    ),
    "scan": ImagePreset(
        dither="structure",
        brightness=0.0,
        contrast=0.18,
        threshold=140,
        note="text/diagrams: structure-aware preserves strokes; threshold for pure B/W",
    ),
    "anime": ImagePreset(
        dither="structure",
        brightness=0.04,
        contrast=0.10,
        note="line art + soft shade: structure-aware; bluenoise for cel/screentone",
    ),
}

# Back-compat aliases
PhotoPreset = ImagePreset

PHOTO_PRESETS = IMAGE_PRESETS

PHOTO_TYPE_NAMES = IMAGE_TYPE_NAMES


@dataclass(frozen=True)
class HistogramTone:
    """Luminance histogram summary used to set the binarization waterline."""

    tonality: Tonality
    mean: float
    median: float
    p10: float
    p90: float
    stdev: float
    waterline: int  # effective threshold after tonality shift


def analyze_histogram(gray: Image.Image) -> HistogramTone:
    """Classify high-key / low-key / mid-key / high-contrast from an ``L`` image."""
    if gray.mode != "L":
        gray = gray.convert("L")
    # Downsample for speed on large photos.
    sample = gray
    w, h = gray.size
    if w * h > 400_000:
        scale = (400_000 / (w * h)) ** 0.5
        sample = gray.resize(
            (max(1, int(w * scale)), max(1, int(h * scale))),
            _RESAMPLE_BILINEAR,
        )
    hist = sample.histogram()[:256]
    total = sum(hist) or 1
    # Cumulative for percentiles.
    cum = 0
    p10 = p50 = p90 = 0
    mean_acc = 0.0
    for i, c in enumerate(hist):
        mean_acc += i * c
        cum += c
        if cum >= total * 0.10 and p10 == 0 and i > 0:
            p10 = i
        if cum >= total * 0.50 and p50 == 0:
            p50 = i
        if cum >= total * 0.90 and p90 == 0:
            p90 = i
    mean = mean_acc / total
    # Population stdev.
    var = sum(((i - mean) ** 2) * c for i, c in enumerate(hist)) / total
    stdev = var**0.5
    spread = p90 - p10

    if stdev >= 72 and spread >= 160:
        tonality: Tonality = "high-contrast"
    elif mean >= 168 or p50 >= 175:
        tonality = "high-key"
    elif mean <= 88 or p50 <= 80:
        tonality = "low-key"
    else:
        tonality = "mid-key"

    return HistogramTone(
        tonality=tonality,
        mean=round(mean, 2),
        median=float(p50),
        p10=float(p10),
        p90=float(p90),
        stdev=round(stdev, 2),
        waterline=128,  # filled by waterline_from_tone
    )


def waterline_from_tone(
    tone: HistogramTone,
    *,
    base_threshold: int = 128,
) -> HistogramTone:
    """Shift the binarization waterline from histogram tonality.

    High-key (bright): raise waterline so only darker structure burns.
    Low-key (dark): lower waterline so midtones are not crushed to black.
    High-contrast: nudge toward Otsu-like mid between p10/p90.
    """
    base = max(0, min(255, int(base_threshold)))
    if tone.tonality == "high-key":
        # Bias toward keeping whites; print the darker features.
        wl = int(round(base + 0.35 * (tone.mean - 128) + 8))
    elif tone.tonality == "low-key":
        wl = int(round(base + 0.35 * (tone.mean - 128) - 8))
    elif tone.tonality == "high-contrast":
        mid = 0.5 * (tone.p10 + tone.p90)
        wl = int(round(0.5 * base + 0.5 * mid))
    else:
        wl = int(round(base + 0.20 * (tone.median - 128)))
    wl = max(48, min(208, wl))
    return HistogramTone(
        tonality=tone.tonality,
        mean=tone.mean,
        median=tone.median,
        p10=tone.p10,
        p90=tone.p90,
        stdev=tone.stdev,
        waterline=wl,
    )


def normalize_image_type(value: Optional[str]) -> Optional[ImageType]:
    if value is None or value == "":
        return None
    key = str(value).strip().lower()
    hit = IMAGE_TYPE_ALIASES.get(key)
    if hit is None:
        raise ValueError(
            f"unknown --image-type {value!r}; use one of: "
            + ", ".join(IMAGE_TYPE_NAMES)
        )
    return hit

# Back-compat
normalize_photo_type = normalize_image_type


def resolve_image_render(
    *,
    image_type: Optional[str] = None,
    dither: Optional[str] = None,
    threshold: Optional[int] = None,
    brightness: Optional[float] = None,
    contrast: Optional[float] = None,
    exposure: Optional[float] = None,
    channel: Optional[str] = None,
) -> tuple[DitherName, int, ImageAdjust, Optional[ImageType]]:
    """Merge --image-type preset with explicit CLI overrides.

    Explicit ``--dither`` / tone flags win over the preset. Without a type,
    dither defaults to floyd and tone to 0. ``threshold`` here is a *base*
    waterline; ``place_raster`` refines it from the image histogram unless
    the caller locked the threshold.
    """
    itype = normalize_image_type(image_type)
    preset = IMAGE_PRESETS[itype] if itype else None

    if dither is not None and dither != "":
        dname: DitherName = dither  # type: ignore[assignment]
    elif preset is not None:
        dname = preset.dither
    else:
        dname = "floyd"
    if dname not in DITHER_NAMES:
        raise ValueError(f"unknown --dither {dither!r}")

    thr = (
        int(threshold)
        if threshold is not None
        else (preset.threshold if preset else 128)
    )
    thr = max(0, min(255, thr))

    def _tone(cli: Optional[float], preset_v: float) -> float:
        return float(preset_v if cli is None else cli)

    adj = ImageAdjust(
        brightness=_tone(brightness, preset.brightness if preset else 0.0),
        contrast=_tone(contrast, preset.contrast if preset else 0.0),
        exposure=_tone(exposure, preset.exposure if preset else 0.0),
        channel=(  # type: ignore[arg-type]
            channel
            if channel is not None
            else (preset.channel if preset else "v")
        ),
    ).clamp()
    return dname, thr, adj, itype


def resolve_photo_render(
    *,
    photo_type: Optional[str] = None,
    image_type: Optional[str] = None,
    dither: Optional[str] = None,
    threshold: Optional[int] = None,
    brightness: Optional[float] = None,
    contrast: Optional[float] = None,
    exposure: Optional[float] = None,
    channel: Optional[str] = None,
) -> tuple[DitherName, int, ImageAdjust, Optional[ImageType]]:
    """Deprecated alias for :func:`resolve_image_render`."""
    return resolve_image_render(
        image_type=image_type or photo_type,
        dither=dither,
        threshold=threshold,
        brightness=brightness,
        contrast=contrast,
        exposure=exposure,
        channel=channel,
    )


def extract_channel(img: Image.Image, channel: ChannelName = "v") -> Image.Image:
    """Return an ``L`` image from the selected channel (default HSV value)."""
    ch = channel.lower()
    if ch not in CHANNEL_NAMES:
        raise ValueError(f"unknown channel {channel!r}")
    if ch in ("r", "g", "b"):
        rgb = img.convert("RGB")
        return rgb.getchannel({"r": 0, "g": 1, "b": 2}[ch])
    if ch in ("c", "m", "y", "k"):
        cmyk = img.convert("CMYK")
        return cmyk.getchannel({"c": 0, "m": 1, "y": 2, "k": 3}[ch])
    # h / s / v
    hsv = img.convert("HSV")
    return hsv.getchannel({"h": 0, "s": 1, "v": 2}[ch])


def adjust_gray(
    gray: Image.Image,
    *,
    brightness: float = 0.0,
    contrast: float = 0.0,
    exposure: float = 0.0,
) -> Image.Image:
    """Apply brightness/contrast/exposure in -1..1 on an ``L`` image."""
    if gray.mode != "L":
        gray = gray.convert("L")
    b = max(-1.0, min(1.0, float(brightness)))
    c = max(-1.0, min(1.0, float(contrast)))
    e = max(-1.0, min(1.0, float(exposure)))
    if abs(e) > 1e-9:
        mul = 2.0**e

        def _exp(p: int) -> int:
            return max(0, min(255, int(round(p * mul))))

        gray = gray.point(_exp)
    if abs(b) > 1e-9:
        gray = ImageEnhance.Brightness(gray).enhance(1.0 + b)
    if abs(c) > 1e-9:
        gray = ImageEnhance.Contrast(gray).enhance(1.0 + c)
    return gray
