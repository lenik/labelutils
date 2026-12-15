# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Document font stacks (sans/serif/mono + CJK fallbacks)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence

from .lengths import DEFAULT_DOC_BODY_FONT_PT


# Latin + CJK family names (joined to CSS at use site via format_font_stack).
#
# Do **not** put color-emoji faces (Noto Color Emoji, Apple Color Emoji, …)
# in these stacks: WeasyPrint then substitutes Amiri Quran Colored for the
# whole document, which blows out Latin word spacing on narrow labels.
# Prefer faces WeasyPrint embeds cleanly on Linux (Noto/DejaVu/Liberation)
# before Segoe UI (fontconfig often aliases that to Cantarell VF).
DEFAULT_FONT_SANS: tuple[str, ...] = (
    "Noto Sans",
    "DejaVu Sans",
    "Liberation Sans",
    "Segoe UI",
    "Tahoma",
    "Geneva",
    "Verdana",
    "sans-serif",
    "Noto Sans CJK SC",
    "Noto Sans CJK TC",
    "Noto Sans CJK JP",
    "Noto Sans CJK KR",
    "Noto Sans CJK HK",
)

DEFAULT_FONT_SERIF: tuple[str, ...] = (
    "Noto Serif",
    "Liberation Serif",
    "Georgia",
    "Times New Roman",
    "Times",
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


@dataclass
class DocFonts:
    """CSS fonts for docs that do not carry their own typeface settings.

    * ``sans`` — body / UI text (``--font-sans``); empty ⇒ :data:`DEFAULT_FONT_SANS`
    * ``serif`` — blockquote / ``.serif`` (``--font-serif``)
    * ``mono`` — ``pre`` / ``code`` (``--font-mono``)
    * ``family`` — optional fallback appended to all three (``--font-family``)
    """

    family: str = DEFAULT_FONT_FAMILY
    sans: str = field(default_factory=_default_sans_css)
    serif: str = field(default_factory=_default_serif_css)
    mono: str = field(default_factory=_default_mono_css)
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

    def clamp(self) -> "DocFonts":
        family = self.family
        if not isinstance(family, str):
            family = format_font_stack(family) if family else ""
        else:
            family = family.strip()
        return DocFonts(
            family=family,
            sans=self._stack_css(self.sans, DEFAULT_FONT_SANS),
            serif=self._stack_css(self.serif, DEFAULT_FONT_SERIF),
            mono=self._stack_css(self.mono, DEFAULT_FONT_MONO),
            size_pt=max(1.0, float(self.size_pt)),
            mono_size_pt=max(1.0, float(self.mono_size_pt)),
            line_height=max(1.0, float(self.line_height)),
        )

    def body_stack(self) -> str:
        return format_font_stack(self.sans, self.family)

    def serif_stack(self) -> str:
        return format_font_stack(self.serif, self.family)

    def mono_stack(self) -> str:
        return format_font_stack(self.mono, self.family)
