"""
Translation engine providers:
1. GoogleTranslateFreeProvider — Fast, zero-config batch translation (no API key required).
2. OpenAICompatibleProvider   — Optional AI translation (OpenAI, Gemini OpenAI endpoint,
                                OpenRouter, DeepSeek, Groq, or local Ollama) using the user's own key.
"""

from __future__ import annotations

import itertools
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from typing import List, Optional


class TranslationProvider(ABC):
    name: str = "Base"

    @abstractmethod
    def translate_batch(self, texts: List[str], target_lang: str, source_lang: str = "en") -> List[Optional[str]]:
        """Translate a batch of single-line strings, returning a list of equal length."""
        raise NotImplementedError


class GoogleTranslateFreeProvider(TranslationProvider):
    """Uses Google Translate's public single endpoint with adaptive batch splitting."""

    name = "Google Translate (Free - No API Key)"

    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self._clients = itertools.cycle(["gtx", "at", "it"])

    def _call_single(self, text: str, target_lang: str, source_lang: str) -> Optional[str]:
        for attempt in range(4):
            client = next(self._clients)
            url = (
                f"https://translate.googleapis.com/translate_a/single"
                f"?client={client}&sl={urllib.parse.quote(source_lang)}"
                f"&tl={urllib.parse.quote(target_lang)}&dt=t"
            )
            data = urllib.parse.urlencode({"q": text}).encode("utf-8")
            try:
                req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                out = "".join(part[0] for part in res[0] if part and part[0] is not None)
                return out.replace("\r", "").replace("\n", " ")
            except Exception:
                time.sleep(0.5 * (attempt + 1))
        return None

    def translate_batch(self, texts: List[str], target_lang: str, source_lang: str = "en") -> List[Optional[str]]:
        if not texts:
            return []
        cleaned = [t.replace("\r", " ").replace("\n", " ").strip() for t in texts]
        joined = "\n".join(cleaned)

        for attempt in range(4):
            client = next(self._clients)
            url = (
                f"https://translate.googleapis.com/translate_a/single"
                f"?client={client}&sl={urllib.parse.quote(source_lang)}"
                f"&tl={urllib.parse.quote(target_lang)}&dt=t"
            )
            data = urllib.parse.urlencode({"q": joined}).encode("utf-8")
            try:
                req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                lines: List[str] = []
                cur: List[str] = []
                for part in res[0]:
                    if not part:
                        continue
                    tr_seg = part[0] or ""
                    orig_seg = part[1] or ""
                    cur.append(tr_seg.rstrip("\r\n"))
                    if orig_seg.endswith("\n"):
                        lines.append("".join(cur))
                        cur = []
                if cur:
                    lines.append("".join(cur))
                if len(lines) == len(texts):
                    return lines
                break
            except Exception:
                time.sleep(0.5 * (attempt + 1))

        # Binary split on line-count mismatch or transient failure
        if len(texts) > 8:
            mid = len(texts) // 2
            return (
                self.translate_batch(texts[:mid], target_lang, source_lang)
                + self.translate_batch(texts[mid:], target_lang, source_lang)
            )

        return [self._call_single(t, target_lang, source_lang) for t in cleaned]


class OpenAICompatibleProvider(TranslationProvider):
    """
    Optional AI provider using any OpenAI-compatible Chat Completions endpoint
    (OpenAI, Gemini OpenAI compatibility endpoint, OpenRouter, DeepSeek, Groq, or local Ollama).
    """

    name = "AI API (OpenAI / Gemini / Ollama)"

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout: int = 45,
    ):
        self.api_key = (api_key or "").strip()
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.model = (model or "gpt-4o-mini").strip()
        self.timeout = timeout

    def translate_batch(self, texts: List[str], target_lang: str, source_lang: str = "en") -> List[Optional[str]]:
        if not texts:
            return []
        payload_items = [t.replace("\r", " ").replace("\n", " ").strip() for t in texts]
        system_msg = (
            f"You are an expert RPG game localizer translating from {source_lang} to {target_lang}. "
            "Translate the JSON array of strings naturally for a fantasy RPG. "
            "CRITICAL: Keep EVERY placeholder token like __T0__, __T1__, __E0__, etc. EXACTLY unchanged! "
            "Return ONLY a valid JSON array of strings with the exact same length and order."
        )
        body = json.dumps(
            {
                "model": self.model,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": json.dumps(payload_items, ensure_ascii=False)},
                ],
            },
            ensure_ascii=False,
        ).encode("utf-8")

        headers = {"Content-Type": "application/json", "User-Agent": "ToA-Translator-Studio/1.0"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        url = f"{self.base_url}/chat/completions"
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, data=body, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"].strip()
                if content.startswith("```"):
                    content = content.strip("`")
                    if content.lower().startswith("json"):
                        content = content[4:].strip()
                parsed = json.loads(content)
                if isinstance(parsed, list) and len(parsed) == len(texts):
                    return [str(x) if x is not None else None for x in parsed]
            except Exception:
                time.sleep(1.0 * (attempt + 1))

        if len(texts) > 6:
            mid = len(texts) // 2
            return (
                self.translate_batch(texts[:mid], target_lang, source_lang)
                + self.translate_batch(texts[mid:], target_lang, source_lang)
            )
        return [None for _ in texts]
