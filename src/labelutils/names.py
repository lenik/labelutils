# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Literal option names shared by the label raster pipeline."""

from __future__ import annotations

from typing import Literal, Union


FitCountMode = Literal["min", "normal"]

FitCountArg = Union[int, FitCountMode]

DitherName = Literal[
    "none",
    "threshold",
    "floyd",
    "ordered",
    "bluenoise",
    "atkinson",
    "jarvis",
    "stucki",
    "ostromoukhov",
    "zhoufang",
    "structure",
]

OrientationName = Literal["auto", "landscape", "portrait"]

ScaleName = Literal["none", "fit", "fit-width", "fit-height"]

FitMode = Literal["fill", "cover", "contain", "none"]

ChannelName = Literal["r", "g", "b", "c", "m", "y", "k", "h", "s", "v"]

ImageType = Literal[
    "portrait",
    "animal",
    "food",
    "landscape",
    "product",
    "scan",
    "anime",
]

Tonality = Literal["high-key", "low-key", "mid-key", "high-contrast"]

SCALE_NAMES: tuple[ScaleName, ...] = ("none", "fit", "fit-width", "fit-height")

FIT_MODES: tuple[FitMode, ...] = ("fill", "cover", "contain", "none")

DITHER_NAMES: tuple[DitherName, ...] = (
    "none",
    "threshold",
    "floyd",
    "ordered",
    "bluenoise",
    "atkinson",
    "jarvis",
    "stucki",
    "ostromoukhov",
    "zhoufang",
    "structure",
)

CHANNEL_NAMES: tuple[ChannelName, ...] = (
    "r",
    "g",
    "b",
    "c",
    "m",
    "y",
    "k",
    "h",
    "s",
    "v",
)

IMAGE_TYPE_NAMES: tuple[ImageType, ...] = (
    "portrait",
    "animal",
    "food",
    "landscape",
    "product",
    "scan",
    "anime",
)

# English aliases → canonical ImageType.
IMAGE_TYPE_ALIASES: dict[str, ImageType] = {
    "portrait": "portrait",
    "animal": "animal",
    "pet": "animal",
    "food": "food",
    "landscape": "landscape",
    "scenery": "landscape",
    "product": "product",
    "scan": "scan",
    "document": "scan",
    "anime": "anime",
    "illustration": "anime",
}
