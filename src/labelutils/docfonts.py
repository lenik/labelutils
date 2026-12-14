# Copyright (C) 2026 Lenik <labelutils@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Document font stacks (sans/serif/mono + CJK fallbacks)."""

from __future__ import annotations

from dataclasses import dataclass

from .lengths import DEFAULT_DOC_BODY_FONT_PT


# Latin + CJK (+ emoji) stacks so md/txt without embedded fonts still render i18n.
DEFAULT_FONT_SANS = (
    "'Segoe UI', Tahoma, Geneva, Verdana, sans-serif, "
    "'Apple Color Emoji', 'Segoe UI Emoji', 'Noto Color Emoji', "
    '"Noto Sans CJK SC", "Noto Sans CJK TC", "Noto Sans CJK JP", '
    '"Noto Sans CJK KR", "Noto Sans CJK HK"'
)

DEFAULT_FONT_SERIF = (
    "Georgia, 'Times New Roman', Times, "
    "'Noto Serif CJK SC', 'Noto Serif CJK', 'Songti SC', SimSun, "
    "'Apple Color Emoji', 'Segoe UI Emoji', 'Noto Color Emoji', serif"
)

DEFAULT_FONT_MONO = (
    "'PT Mono Regular', 'PT Mono', 'Fira Code Light', 'Fira Code', monospace"
)

# Optional global fallback appended to sans/serif/mono (--font-family).
DEFAULT_FONT_FAMILY = ""

# Back-compat alias: older callers treated "family" as the body stack.
DEFAULT_FONT_BODY = DEFAULT_FONT_SANS


def _css_font_stack(*parts: str) -> str:
    """Join CSS font-family fragments; skip empties; keep first occurrence."""
    seen: list[str] = []
    for part in parts:
        frag = (part or "").strip().rstrip(",")
        if not frag or frag in seen:
            continue
        seen.append(frag)
    return ", ".join(seen)


@dataclass
class DocFonts:
    """CSS fonts for docs that do not carry their own typeface settings.

    * ``sans`` — body / UI text (``--font-sans``)
    * ``serif`` — blockquote / ``.serif`` (``--font-serif``)
    * ``mono`` — ``pre`` / ``code`` (``--font-mono``)
    * ``family`` — optional fallback appended to all three (``--font-family``)
    """

    family: str = DEFAULT_FONT_FAMILY
    sans: str = DEFAULT_FONT_SANS
    serif: str = DEFAULT_FONT_SERIF
    mono: str = DEFAULT_FONT_MONO
    size_pt: float = DEFAULT_DOC_BODY_FONT_PT
    mono_size_pt: float = 9.0
    line_height: float = 1.35

    def clamp(self) -> "DocFonts":
        return DocFonts(
            family=(self.family or "").strip(),
            sans=(self.sans or DEFAULT_FONT_SANS).strip() or DEFAULT_FONT_SANS,
            serif=(self.serif or DEFAULT_FONT_SERIF).strip() or DEFAULT_FONT_SERIF,
            mono=(self.mono or DEFAULT_FONT_MONO).strip() or DEFAULT_FONT_MONO,
            size_pt=max(1.0, float(self.size_pt)),
            mono_size_pt=max(1.0, float(self.mono_size_pt)),
            line_height=max(1.0, float(self.line_height)),
        )

    def body_stack(self) -> str:
        return _css_font_stack(self.sans, self.family)

    def serif_stack(self) -> str:
        return _css_font_stack(self.serif, self.family)

    def mono_stack(self) -> str:
        return _css_font_stack(self.mono, self.family)
