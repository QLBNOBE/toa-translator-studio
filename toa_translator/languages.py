"""Supported language registry with locale metadata, RTL flags, and font guidance."""

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class LanguagePreset:
    locale_id: str          # Folder & manifest localeId (e.g., "ar", "es", "zh-CN")
    google_code: str        # Target language code for Google Translate
    display_name: str       # Manifest languageName shown in game Options menu
    ui_label: str           # Dropdown label inside Translator Studio
    is_rtl: bool = False
    needs_unicode_font: bool = False


LANGUAGE_PRESETS: List[LanguagePreset] = [
    LanguagePreset("ar", "ar", "العربية (Arabic)", "Arabic (ar) [RTL]", is_rtl=True, needs_unicode_font=True),
    LanguagePreset("es", "es", "Español (Spanish)", "Spanish (es)"),
    LanguagePreset("fr", "fr", "Français (French)", "French (fr)"),
    LanguagePreset("de", "de", "Deutsch (German)", "German (de)"),
    LanguagePreset("pt-BR", "pt", "Português (Portuguese)", "Portuguese (pt-BR)"),
    LanguagePreset("ru", "ru", "Русский (Russian)", "Russian (ru)", needs_unicode_font=True),
    LanguagePreset("tr", "tr", "Türkçe (Turkish)", "Turkish (tr)", needs_unicode_font=True),
    LanguagePreset("it", "it", "Italiano (Italian)", "Italian (it)"),
    LanguagePreset("pl", "pl", "Polski (Polish)", "Polish (pl)", needs_unicode_font=True),
    LanguagePreset("uk", "uk", "Українська (Ukrainian)", "Ukrainian (uk)", needs_unicode_font=True),
    LanguagePreset("zh-CN", "zh-CN", "简体中文 (Chinese Simplified)", "Chinese Simplified (zh-CN)", needs_unicode_font=True),
    LanguagePreset("zh-TW", "zh-TW", "繁體中文 (Chinese Traditional)", "Chinese Traditional (zh-TW)", needs_unicode_font=True),
    LanguagePreset("ja", "ja", "日本語 (Japanese)", "Japanese (ja)", needs_unicode_font=True),
    LanguagePreset("ko", "ko", "한국어 (Korean)", "Korean (ko)", needs_unicode_font=True),
    LanguagePreset("id", "id", "Bahasa Indonesia (Indonesian)", "Indonesian (id)"),
    LanguagePreset("vi", "vi", "Tiếng Việt (Vietnamese)", "Vietnamese (vi)", needs_unicode_font=True),
    LanguagePreset("th", "th", "ไทย (Thai)", "Thai (th)", needs_unicode_font=True),
    LanguagePreset("hi", "hi", "हिन्दी (Hindi)", "Hindi (hi)", needs_unicode_font=True),
    LanguagePreset("fa", "fa", "فارسی (Persian)", "Persian (fa) [RTL]", is_rtl=True, needs_unicode_font=True),
    LanguagePreset("ur", "ur", "اردو (Urdu)", "Urdu (ur) [RTL]", is_rtl=True, needs_unicode_font=True),
    LanguagePreset("he", "iw", "עברית (Hebrew)", "Hebrew (he) [RTL]", is_rtl=True, needs_unicode_font=True),
    LanguagePreset("nl", "nl", "Nederlands (Dutch)", "Dutch (nl)"),
]

PRESETS_BY_UI_LABEL: Dict[str, LanguagePreset] = {p.ui_label: p for p in LANGUAGE_PRESETS}
PRESETS_BY_LOCALE: Dict[str, LanguagePreset] = {p.locale_id: p for p in LANGUAGE_PRESETS}
