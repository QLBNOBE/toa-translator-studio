"""
Optional RTL (Arabic/Persian/Urdu/Hebrew) visual shaping for LibGDX BitmapFont rendering.
Preserves all protected tags/placeholders (<TAG>, {0}, [COLOR], newlines) untouched.
"""

from __future__ import annotations

import re

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
    RTL_AVAILABLE = True
except ImportError:
    arabic_reshaper = None
    get_display = None
    RTL_AVAILABLE = False

from .tokenizer import protect_text

RTL_CHAR_RE = re.compile(r"[\u0590-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def contains_rtl(text: str) -> bool:
    return bool(RTL_CHAR_RE.search(text or ""))


def shape_rtl_text(text: str) -> str:
    """
    Shape Arabic/Persian/Urdu ligatures and apply BiDi visual reordering per line,
    keeping placeholders and LibGDX markup tags intact.
    """
    if not text or not RTL_AVAILABLE or not contains_rtl(text):
        return text

    # Preserve line breaks explicitly line-by-line
    lines = text.split("\n")
    shaped_lines = []
    for line in lines:
        if not contains_rtl(line):
            shaped_lines.append(line)
            continue
        prot, tokens = protect_text(line, prefix="R")
        # Replace underscore-delimited placeholders (__R0__) with pure strong-LTR
        # alphanumeric sentinels (ZXRTL0XZ) so the Unicode BiDi algorithm never
        # splits or reorders neutral underscores adjacent to RTL runs.
        for idx in range(len(tokens)):
            prot = prot.replace(f"__R{idx}__", f"ZXRTL{idx}XZ")
        reshaped = arabic_reshaper.reshape(prot)
        visual = get_display(reshaped)
        restored = visual
        for idx, tok in enumerate(tokens):
            restored = restored.replace(f"ZXRTL{idx}XZ", tok)
        shaped_lines.append(restored)
    return "\n".join(shaped_lines)
