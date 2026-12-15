# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Document font stacks (sans/serif/mono + CJK fallbacks)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Literal, Sequence, Union

from .lengths import DEFAULT_DOC_BODY_FONT_PT

# Which stack feeds the document body (``--sans`` / ``-T/--serif`` / ``-M/--monospace``).
BodyFontRole = Literal["sans", "serif", "mono"]
BODY_FONT_ROLES: tuple[BodyFontRole, ...] = ("sans", "serif", "mono")
DEFAULT_BODY_FONT_ROLE: BodyFontRole = "sans"

# CSS ``font-weight`` default (Regular / 400).
DEFAULT_FONT_WEIGHT = "400"

# Named weights → CSS numeric (OpenType / CSS Fonts Level 4 common aliases).
_FONT_WEIGHT_NAMES: dict[str, int] = {
    "thin": 100,
    "hairline": 100,
    "extralight": 200,
    "ultralight": 200,
    "extra-light": 200,
    "ultra-light": 200,
    "light": 300,
    "regular": 400,
    "normal": 400,
    "book": 400,
    "roman": 400,
    "medium": 500,
    "semibold": 600,
    "semi-bold": 600,
    "demibold": 600,
    "demi-bold": 600,
    "demi": 600,
    "bold": 700,
    "extrabold": 800,
    "extra-bold": 800,
    "ultrabold": 800,
    "ultra-bold": 800,
    "black": 900,
    "heavy": 900,
}


def parse_font_weight(
    text: Union[str, int, float, None],
    *,
    default: str = DEFAULT_FONT_WEIGHT,
) -> str:
    """Parse ``--font-weight`` to a CSS ``font-weight`` token.

    Accepts CSS keywords (``light``, ``regular``, ``bold``, …) and integers
    in ``1..1000`` (``200``, ``400``, ``600``, …). Matching is done by the
    renderer (WeasyPrint + fontconfig): labelutils only emits the CSS value;
    the installed family must provide that face (or the engine may synthesize).
    """
    if text is None:
        return default
    if isinstance(text, bool):
        return default
    if isinstance(text, (int, float)):
        n = int(round(float(text)))
        if not 1 <= n <= 1000:
            raise ValueError(f"font-weight must be in 1..1000, got {n}")
        return str(n)
    raw = str(text).strip()
    if not raw:
        return default
    key = raw.lower().replace("_", "-")
    key_nospace = key.replace(" ", "")
    key_compact = key_nospace.replace("-", "")
    if key_nospace in _FONT_WEIGHT_NAMES:
        return str(_FONT_WEIGHT_NAMES[key_nospace])
    compact_map = {k.replace("-", ""): v for k, v in _FONT_WEIGHT_NAMES.items()}
    if key_compact in compact_map:
        return str(compact_map[key_compact])
    if key_nospace.isdigit() or (
        len(key_nospace) > 1
        and key_nospace[0] in "+-"
        and key_nospace[1:].isdigit()
    ):
        n = int(key_nospace)
        if not 1 <= n <= 1000:
            raise ValueError(f"font-weight must be in 1..1000, got {n}")
        return str(n)
    raise ValueError(
        f"unknown font-weight {text!r} "
        "(use light/regular/bold/… or 100..900)"
    )


# Latin + CJK family names (joined to CSS at use site via format_font_stack).
#
# Do **not** put color-emoji faces (Noto Color Emoji, Apple Color Emoji, …)
# in these stacks: WeasyPrint then substitutes Amiri Quran Colored for the
# whole document, which blows out Latin word spacing on narrow labels.
# Prefer faces WeasyPrint embeds cleanly on Linux (Noto/DejaVu/Liberation)
# before Segoe UI (fontconfig often aliases that to Cantarell VF).
#
# Preview/PDF path uses WeasyPrint ``full_fonts=True`` (see ``html_to_pdf``):
# temporary PDFs are deleted immediately, so embedding full faces beats
# slow CJK subsetting — do not swap in lower-quality fallback faces for
# speed.
# Sans CJK: 霞鹜文楷 (LXGW WenKai) from Debian fonts-lxgw-wenkai, then Noto.
LXGW_WENKAI_TTF = "LXGWWenKai-Regular.ttf"
LXGW_WENKAI_FAMILY = "LXGW WenKai"
LXGW_WENKAI_FAMILY_ZH = "霞鹜文楷"
# Debian/Ubuntu: fonts-lxgw-wenkai → /usr/share/fonts/truetype/lxgw-wenkai/
_LXGW_WENKAI_PATHS: tuple[Path, ...] = (
    Path("/usr/share/fonts/truetype/lxgw-wenkai") / LXGW_WENKAI_TTF,
    Path("/usr/local/share/fonts/truetype/lxgw-wenkai") / LXGW_WENKAI_TTF,
)

DEFAULT_FONT_SANS: tuple[str, ...] = (
    "Noto Sans",
    "DejaVu Sans",
    "Liberation Sans",
    "Segoe UI",
    "Tahoma",
    "Geneva",
    "Verdana",
    # Named CJK faces before the generic: fontconfig's sans-serif often
    # resolves to a huge Noto Sans CJK OTC and never reaches LXGW.
    LXGW_WENKAI_FAMILY,
    LXGW_WENKAI_FAMILY_ZH,
    "Noto Sans CJK SC",
    "Noto Sans CJK TC",
    "Noto Sans CJK JP",
    "Noto Sans CJK KR",
    "Noto Sans CJK HK",
    "sans-serif",
)

# Serif CJK: Noto Serif SC (Debian fonts-noto-cjk → Noto Serif CJK SC).
DEFAULT_FONT_SERIF: tuple[str, ...] = (
    "Noto Serif",
    "Liberation Serif",
    "Georgia",
    "Times New Roman",
    "Times",
    "Noto Serif SC",
    "Noto Serif CJK SC",
    "Noto Serif CJK",
    "Songti SC",
    "SimSun",
    "serif",
)

DEFAULT_FONT_MONO: tuple[str, ...] = (
    "PT Mono Regular",
    "PT Mono",
    "Fira Code Light",
    "Fira Code",
    "monospace",
)

# Optional global fallback appended to sans/serif/mono (--font-family).
DEFAULT_FONT_FAMILY = ""

_CSS_FONT_GENERICS = frozenset(
    {
        "serif",
        "sans-serif",
        "monospace",
        "cursive",
        "fantasy",
        "system-ui",
        "ui-serif",
        "ui-sans-serif",
        "ui-monospace",
        "ui-rounded",
        "emoji",
        "math",
        "fangsong",
    }
)


def _css_family_token(name: str) -> str:
    """One CSS ``font-family`` item: generics bare, others single-quoted."""
    fam = (name or "").strip().strip("'\"")
    if not fam:
        return ""
    if fam.lower() in _CSS_FONT_GENERICS:
        return fam.lower()
    return f"'{fam}'"


def format_font_stack(*parts: str | Sequence[str]) -> str:
    """Join family names / CSS fragments into a ``font-family`` value.

    Accepts bare names (``\"Noto Sans\"``), generics (``sans-serif``), or
    already-joined fragments (``\"Foo, Bar\"``). Skips empties; first wins
    on duplicates.
    """
    seen: list[str] = []
    for part in parts:
        if part is None:
            continue
        if isinstance(part, str):
            chunks: Iterable[str] = (part,)
        else:
            chunks = part
        for chunk in chunks:
            raw = (chunk or "").strip().rstrip(",")
            if not raw:
                continue
            # Already a multi-family CSS fragment from --font-sans / family.
            if "," in raw:
                for piece in raw.split(","):
                    tok = _css_family_token(piece) if _looks_bare_family(piece) else piece.strip()
                    if tok and tok not in seen:
                        seen.append(tok)
                continue
            tok = _css_family_token(raw) if _looks_bare_family(raw) else raw
            if tok and tok not in seen:
                seen.append(tok)
    return ", ".join(seen)


def _looks_bare_family(text: str) -> bool:
    """True if *text* is a single family name, not a pre-quoted CSS token."""
    s = (text or "").strip()
    if not s or "," in s:
        return False
    if s.startswith(("'", '"')) and s.endswith(("'", '"')):
        return False
    return True


# Older name used internally / by callers that joined fragments.
def _css_font_stack(*parts: str | Sequence[str]) -> str:
    return format_font_stack(*parts)


def _default_sans_css() -> str:
    return format_font_stack(DEFAULT_FONT_SANS)


def _default_serif_css() -> str:
    return format_font_stack(DEFAULT_FONT_SERIF)


def _default_mono_css() -> str:
    return format_font_stack(DEFAULT_FONT_MONO)


# Back-compat alias: older callers treated "family" as the body stack.
DEFAULT_FONT_BODY = DEFAULT_FONT_SANS


def lxgw_wenkai_path() -> Path | None:
    """Path to system LXGW WenKai Regular (``fonts-lxgw-wenkai``), if installed."""
    for path in _LXGW_WENKAI_PATHS:
        if path.is_file():
            return path
    return None


def bundled_font_face_css() -> str:
    """``@font-face`` rules for system LXGW WenKai (may be empty if missing)."""
    path = lxgw_wenkai_path()
    if path is None:
        return ""
    uri = path.resolve().as_uri()
    # Register both English and Simplified Chinese family names.
    rules: list[str] = []
    for family in (LXGW_WENKAI_FAMILY, LXGW_WENKAI_FAMILY_ZH):
        rules.append(
            f"@font-face{{font-family:'{family}';src:url('{uri}');"
            f"font-weight:normal;font-style:normal;}}"
        )
    return "".join(rules)


@dataclass
class DocFonts:
    """CSS fonts for docs that do not carry their own typeface settings.

    * ``body`` — which stack feeds the document body
      (``--sans`` / ``-T/--serif`` / ``-M/--monospace``; default ``sans``)
    * ``sans`` — sans stack (``--font-sans``); empty ⇒ :data:`DEFAULT_FONT_SANS`
    * ``serif`` — serif stack (``--font-serif``); also blockquote / ``.serif``
    * ``mono`` — mono stack (``--font-mono``); also ``pre`` / ``code``
    * ``family`` — optional fallback appended to all three (``--font-family``)
    * ``weight`` — CSS ``font-weight`` (``--font-weight``; default ``400``)
    * ``size_pt`` — body ``font-size`` in points (``--font-size``)
    """

    family: str = DEFAULT_FONT_FAMILY
    sans: str = field(default_factory=_default_sans_css)
    serif: str = field(default_factory=_default_serif_css)
    mono: str = field(default_factory=_default_mono_css)
    body: BodyFontRole = DEFAULT_BODY_FONT_ROLE
    weight: str = DEFAULT_FONT_WEIGHT
    size_pt: float = DEFAULT_DOC_BODY_FONT_PT
    mono_size_pt: float = 9.0
    line_height: float = 1.35

    @staticmethod
    def _stack_css(value: str | Sequence[str] | None, default: Sequence[str]) -> str:
        """Normalize a CLI/CSS stack (str or name tuple) to a CSS ``font-family``."""
        if value is None:
            return format_font_stack(default)
        if isinstance(value, str):
            text = value.strip()
            return text or format_font_stack(default)
        # Tuple/list of family names (e.g. DEFAULT_FONT_SANS passed by callers).
        stacked = format_font_stack(value)
        return stacked or format_font_stack(default)

    @staticmethod
    def _body_role(value: object) -> BodyFontRole:
        role = str(value or DEFAULT_BODY_FONT_ROLE).strip().lower()
        if role in BODY_FONT_ROLES:
            return role  # type: ignore[return-value]
        return DEFAULT_BODY_FONT_ROLE

    def clamp(self) -> "DocFonts":
        family = self.family
        if not isinstance(family, str):
            family = format_font_stack(family) if family else ""
        else:
            family = family.strip()
        try:
            weight = parse_font_weight(self.weight)
        except ValueError:
            weight = DEFAULT_FONT_WEIGHT
        return DocFonts(
            family=family,
            sans=self._stack_css(self.sans, DEFAULT_FONT_SANS),
            serif=self._stack_css(self.serif, DEFAULT_FONT_SERIF),
            mono=self._stack_css(self.mono, DEFAULT_FONT_MONO),
            body=self._body_role(self.body),
            weight=weight,
            size_pt=max(1.0, float(self.size_pt)),
            mono_size_pt=max(1.0, float(self.mono_size_pt)),
            line_height=max(1.0, float(self.line_height)),
        )

    def body_stack(self) -> str:
        """CSS ``font-family`` for the document body (respects ``body`` role)."""
        role = self._body_role(self.body)
        if role == "serif":
            return format_font_stack(self.serif, self.family)
        if role == "mono":
            return format_font_stack(self.mono, self.family)
        return format_font_stack(self.sans, self.family)

    def serif_stack(self) -> str:
        return format_font_stack(self.serif, self.family)

    def mono_stack(self) -> str:
        return format_font_stack(self.mono, self.family)
