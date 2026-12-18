"""
Token/placeholder protection and ICU/LibGDX markup validation for Tales of Androgyny.

Preserves:
- Nested ICU MessageFormat blocks: {0}, {name}, {0, select, ...}, {1, plural, ...}
- Speaker/game tags: <PLAYER>, <ENEMY>, <HER>, etc.
- LibGDX color/markup tags: [RED], [#FF0000], [CLEARCOLOR], [%120], [-BLUE], etc.
- Escaped newlines (\n) and literal newlines
"""

from __future__ import annotations

import re
from typing import List, Tuple

# Matches <TAG>, LibGDX [markup] tags, or literal/escaped newlines
ENCOUNTER_NON_BRACE_RE = re.compile(
    r"(<[A-Za-z0-9_]+>|\[(?:%|#[0-9A-Fa-f]{6,8}|-[A-Za-z]+|CLEARCOLOR|[A-Z_]{2,})[^\]]*\]|\\n|\n)"
)
SIMPLE_BRACE_RE = re.compile(r"\{[^{}]*\}")


def _extract_top_level_braces(text: str, tokens: List[str], prefix: str) -> str:
    """Replace top-level {...} blocks (including nested ICU select/plural) with __<prefix><idx>__."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "{":
            depth = 1
            j = i + 1
            while j < n and depth > 0:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                j += 1
            if depth == 0:
                idx = len(tokens)
                tokens.append(text[i:j])
                out.append(f"__{prefix}{idx}__")
                i = j
                continue
        out.append(text[i])
        i += 1
    return "".join(out)


def protect_text(text: str, prefix: str = "T", unescape_props: bool = False) -> Tuple[str, List[str]]:
    """
    Protect all game variables, ICU blocks, speaker tags, LibGDX color markup,
    and line breaks before sending text to any translation engine.
    """
    s = text
    if unescape_props:
        s = s.replace(r"\!", "!").replace(r"\:", ":").replace(r"\=", "=")

    tokens: List[str] = []
    # First protect balanced {...} blocks (handles nested select/plural safely)
    s = _extract_top_level_braces(s, tokens, prefix)

    # Next protect <TAGS>, LibGDX [markup], and newlines
    def repl(match: re.Match) -> str:
        idx = len(tokens)
        tokens.append(match.group(0))
        return f"__{prefix}{idx}__"

    s = ENCOUNTER_NON_BRACE_RE.sub(repl, s)
    return s, tokens


def restore_text(translated: str, tokens: List[str], prefix: str = "T") -> str:
    """Restore protected tokens even if the translator added spaces or changed letter case."""
    s = translated
    p_low = prefix.lower()
    p_up = prefix.upper()
    for idx, tok in enumerate(tokens):
        pat = re.compile(rf"__\s*[{p_low}{p_up}]\s*{idx}\s*__")
        s = pat.sub(lambda _, t=tok: t, s)
    return s


def verify_and_fix_braces(orig: str, translated: str) -> Tuple[str, bool]:
    """
    Verify brace integrity between original and translated string so LibGDX / ICU
    never crashes at runtime due to malformed placeholders.
    Returns (fixed_string, was_modified).
    """
    if "{" not in orig and "}" not in orig and "{" not in translated and "}" not in translated:
        return translated, False

    if ", select," in orig or ", plural," in orig:
        if orig.count("{") == translated.count("{") and orig.count("}") == translated.count("}"):
            return translated, False
        # Fallback safely to original if complex ICU expression got broken
        return orig, True

    orig_braces = SIMPLE_BRACE_RE.findall(orig)
    tr_braces = SIMPLE_BRACE_RE.findall(translated)
    if (
        orig.count("{") == orig.count("}") == translated.count("{") == translated.count("}")
        and sorted(orig_braces) == sorted(tr_braces)
    ):
        return translated, False

    fixed = translated.replace("{", "").replace("}", "")
    if orig_braces:
        fixed = f"{fixed} {' '.join(orig_braces)}".strip()
    return fixed, True


def needs_translation(text: str) -> bool:
    """Return False if text has no translatable letters after stripping tokens/markup."""
    if not text or not text.strip():
        return False
    prot, _ = protect_text(text)
    stripped = re.sub(r"__T\d+__", "", prot)
    return bool(re.search(r"[A-Za-z]{2,}", stripped))
