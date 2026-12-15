# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""CSS lengths (mm/cm/in/pt/pc/px/em/%), margins and readability floors."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional, Union


# Auto --fit-count: content fill on the paper cross-axis must be ≥ this
# (unless --scale-up is off and native size cannot reach it).
DEFAULT_MIN_FILL = 0.62

# Document CSS body size (see docprint._html_wrap); scale-down must keep
# effective body text ≥ DEFAULT_MIN_FONT_PT.
DEFAULT_DOC_BODY_FONT_PT = 11.0

DEFAULT_MIN_FONT_PT = 6.0


def min_scale_for_font(
    min_font_pt: float,
    *,
    base_font_pt: float = DEFAULT_DOC_BODY_FONT_PT,
) -> float:
    """Smallest uniform scale that keeps *base_font_pt* ≥ *min_font_pt*."""
    base = float(base_font_pt)
    need = float(min_font_pt)
    if base <= 0 or need <= 0:
        return 0.0
    return min(1.0, need / base)

# CSS-like lengths: number + optional unit (default depends on caller).
_LENGTH_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*"
    r"([a-zA-Z%]+)?\s*$"
)

# Absolute / font-relative units → millimetres (px = CSS reference pixel @ 96dpi).
_MM_PER_UNIT = {
    "mm": 1.0,
    "cm": 10.0,
    "q": 0.25,  # CSS Q = 1/4 mm
    "in": 25.4,
    "pc": 25.4 / 6.0,
    "pt": 25.4 / 72.0,
    "px": 25.4 / 96.0,
}


def parse_length_token(
    text: str,
    *,
    default_unit: str = "mm",
) -> tuple[float, str]:
    """Parse ``12``, ``12mm``, ``0.5in``, ``11pt``, ``10%``, ``1.2em`` → (value, unit)."""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("empty length")
    m = _LENGTH_RE.match(raw)
    if not m:
        raise ValueError(f"invalid length {text!r}")
    value = float(m.group(1))
    unit = (m.group(2) or default_unit).lower()
    if unit in ("", "mm", "cm", "q", "in", "pc", "pt", "px", "em", "rem", "%"):
        return value, unit if unit else default_unit
    raise ValueError(
        f"unknown unit {unit!r} in {text!r} "
        "(use mm/cm/q/in/pc/pt/px/em/rem/%)"
    )


def length_to_mm(
    value: float,
    unit: str,
    *,
    ref_mm: Optional[float] = None,
    font_pt: float = DEFAULT_DOC_BODY_FONT_PT,
) -> float:
    """Convert a parsed length to millimetres."""
    u = (unit or "mm").lower()
    if u == "%":
        if ref_mm is None or ref_mm <= 0:
            raise ValueError("% length needs a reference size (label width)")
        return float(value) * float(ref_mm) / 100.0
    if u in ("em", "rem"):
        # 1em = current body font size (pt) → mm
        return float(value) * float(font_pt) * (25.4 / 72.0)
    if u not in _MM_PER_UNIT:
        raise ValueError(f"unknown unit {unit!r}")
    return float(value) * _MM_PER_UNIT[u]


def length_to_pt(
    value: float,
    unit: str,
    *,
    font_pt: float = DEFAULT_DOC_BODY_FONT_PT,
) -> float:
    """Convert a parsed length to typographic points (for ``--font-size``)."""
    u = (unit or "pt").lower()
    if u == "%":
        return float(value) * float(font_pt) / 100.0
    if u in ("em", "rem"):
        return float(value) * float(font_pt)
    if u == "pt":
        return float(value)
    if u == "pc":
        return float(value) * 12.0
    if u == "px":
        return float(value) * 72.0 / 96.0
    if u in _MM_PER_UNIT:
        return length_to_mm(value, u) * 72.0 / 25.4
    raise ValueError(f"unknown unit {unit!r}")


def parse_length_mm(
    text: str,
    *,
    default_unit: str = "mm",
    ref_mm: Optional[float] = None,
    font_pt: float = DEFAULT_DOC_BODY_FONT_PT,
) -> float:
    value, unit = parse_length_token(text, default_unit=default_unit)
    return length_to_mm(value, unit, ref_mm=ref_mm, font_pt=font_pt)


def parse_length_pt(
    text: Union[str, float, int, None],
    *,
    default_unit: str = "pt",
    default: Optional[float] = None,
    font_pt: float = DEFAULT_DOC_BODY_FONT_PT,
) -> Optional[float]:
    """Parse a font-size-like CLI value to points; ``None`` → *default*."""
    if text is None:
        return default
    if isinstance(text, (int, float)):
        return length_to_pt(float(text), default_unit, font_pt=font_pt)
    raw = str(text).strip()
    if not raw:
        return default
    value, unit = parse_length_token(raw, default_unit=default_unit)
    return length_to_pt(value, unit, font_pt=font_pt)


# Default CSS margin for label docs/images when tools omit ``-m``/``--margin``.
DEFAULT_MARGIN_MM = 1.0


@dataclass
class MarginsMm:
    left: float = DEFAULT_MARGIN_MM
    top: float = DEFAULT_MARGIN_MM
    right: float = DEFAULT_MARGIN_MM
    bottom: float = DEFAULT_MARGIN_MM

    @classmethod
    def parse(
        cls,
        text: Optional[str],
        *,
        uniform: Optional[float] = None,
        ref_mm: Optional[float] = None,
        font_pt: float = DEFAULT_DOC_BODY_FONT_PT,
        default_unit: str = "mm",
    ) -> "MarginsMm":
        """Parse CSS margin shorthand ``T[,R[,B[,L]]]`` (default unit mm).

        Used by label-tool ``-m``/``--margin``. Omit / empty → all sides
        :data:`DEFAULT_MARGIN_MM` (1 mm). 1 value → all sides; 2 → T/B, L/R;
        3 → T, L/R, B; 4 → T, R, B, L. *uniform* is a deprecated alias for a
        single bare millimetre value.
        """
        if uniform is not None and text:
            raise ValueError("use either --margin or --margins, not both")
        if uniform is not None:
            u = float(uniform)
            return cls(left=u, top=u, right=u, bottom=u)
        if not text or not str(text).strip():
            return cls()
        # Allow spaces around commas: "2mm, 1em, 4, 8px"
        raw_parts = [p.strip() for p in str(text).split(",")]
        if any(p == "" for p in raw_parts):
            raise ValueError(
                "--margin needs CSS shorthand T[,R[,B[,L]]] "
                f"(got {text!r})"
            )
        parts = raw_parts
        if len(parts) not in (1, 2, 3, 4):
            raise ValueError(
                "--margin needs CSS shorthand T[,R[,B[,L]]] "
                "(1–4 lengths; default unit mm)"
            )

        def _mm(tok: str) -> float:
            return parse_length_mm(
                tok, default_unit=default_unit, ref_mm=ref_mm, font_pt=font_pt
            )

        if len(parts) == 1:
            v = _mm(parts[0])
            return cls(left=v, top=v, right=v, bottom=v)
        if len(parts) == 2:
            tb, lr = _mm(parts[0]), _mm(parts[1])
            return cls(left=lr, top=tb, right=lr, bottom=tb)
        if len(parts) == 3:
            t, lr, b = _mm(parts[0]), _mm(parts[1]), _mm(parts[2])
            return cls(left=lr, top=t, right=lr, bottom=b)
        t, r, b, left = (_mm(parts[0]), _mm(parts[1]), _mm(parts[2]), _mm(parts[3]))
        return cls(left=left, top=t, right=r, bottom=b)
