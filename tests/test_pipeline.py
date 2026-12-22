"""Automated test suite for ToA Translator Studio (tokenizer, RTL, JAR inspection, and end-to-end pack build)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import tempfile
import threading
from typing import List, Optional
import zipfile

from toa_translator.pack_builder import (
    BuildConfig,
    UI_FONT_FILES,
    build_translation_pack,
    inspect_game_jar,
)
from toa_translator.providers import TranslationProvider
from toa_translator.rtl import RTL_AVAILABLE, shape_rtl_text
from toa_translator.tokenizer import (
    needs_translation,
    protect_text,
    restore_text,
    verify_and_fix_braces,
)


class MockProvider(TranslationProvider):
    name = "MockProvider"

    def translate_batch(self, texts: List[str], target_lang: str, source_lang: str = "en") -> List[Optional[str]]:
        if target_lang == "ar":
            return [f"مرحبا {t}" for t in texts]
        return [f"[{target_lang}] {t}" for t in texts]


def test_tokenizer_and_icu_protection():
    sample = "Hello <PLAYER>! [RED]{0, select, you{You are} other{{1} is}}[CLEARCOLOR] ready\\nGo!"
    prot, toks = protect_text(sample, prefix="T", unescape_props=True)
    assert "<PLAYER>" not in prot
    assert "[RED]" not in prot
    assert "{0, select," not in prot
    # Simulate translator introducing spaces & case shifts around placeholders
    mangled = prot.replace("__T0__", "__ t 0 __")
    restored = restore_text(mangled, toks, prefix="T")
    assert restored == sample, f"Mismatch:\n{restored}\nvs\n{sample}"

    fixed, changed = verify_and_fix_braces("You gain {0} gold!", "تحصل على {0 ذهب!")
    assert changed is True and "{0}" in fixed and fixed.count("{") == fixed.count("}")

    assert needs_translation("Begin") is True
    assert needs_translation("{0} <PLAYER> [CLEARCOLOR]") is False
    print("[PASS] test_tokenizer_and_icu_protection")


def test_rtl_shaping_preserves_tags():
    assert RTL_AVAILABLE, "arabic-reshaper / python-bidi must be installed"
    raw = "مرحباً <PLAYER> لديك {0} قطعة ذهب [RED]تحذير[CLEARCOLOR]\nسطر ثاني"
    shaped = shape_rtl_text(raw)
    assert "<PLAYER>" in shaped
    assert "{0}" in shaped
    assert "[RED]" in shaped and "[CLEARCOLOR]" in shaped
    assert "\n" in shaped
    assert shaped != raw  # Actually reshaped Arabic glyphs

    # Regression: mixed RTL + nested ICU select + trailing LTR English must preserve ICU block
    mixed = "مرحبا {0, select, you{You are} other{{1} is}} tired."
    shaped_mixed = shape_rtl_text(mixed)
    assert "{0, select, you{You are} other{{1} is}}" in shaped_mixed, f"ICU lost: {shaped_mixed}"
    print("[PASS] test_rtl_shaping_preserves_tags")


def test_end_to_end_pack_build_and_zip():
    tmp = Path(tempfile.mkdtemp(prefix="toa_studio_test_"))
    try:
        # Build a miniature valid ToA JAR structure
        fake_jar = tmp / "TalesOfAndrogyny.jar"
        fake_strings = (
            "# Header comment\n"
            "mainmenu.begin=Begin\n"
            "mainmenu.options=Options\n"
            "msg.gold=You found {0} gold\\!\n"
            "msg.icu={0, select, you{You are} other{{1} is}} tired.\n"
        )
        fake_enc = {
            "INTRO": [
                {"text": "Welcome <PLAYER> to [RED]Androgyny[CLEARCOLOR]!", "speaker": "Guide", "chatter": "Hello!"},
                {"text": "Step forward.", "speaker": "<PLAYER>"},
            ]
        }
        with zipfile.ZipFile(fake_jar, "w") as zf:
            zf.writestr("translation/strings.properties", fake_strings)
            zf.writestr("script/encounters.json", json.dumps(fake_enc))

        # Dummy custom TTF font & glossary
        dummy_font = tmp / "CustomArabic.ttf"
        dummy_font.write_bytes(b"\x00\x01\x00\x00DUMMYTTF")
        glossary = tmp / "glossary.json"
        glossary.write_text(json.dumps({"mainmenu.begin": "ابدأ المغامرة"}, ensure_ascii=False), encoding="utf-8")

        info = inspect_game_jar(fake_jar)
        assert info.has_strings and info.has_encounters
        assert info.strings_count == 4 and info.encounters_keys == 1

        logs: List[str] = []
        cfg = BuildConfig(
            jar_path=fake_jar,
            output_dir=tmp / "out",
            locale_id="ar",
            language_name="العربية (Arabic)",
            target_lang_code="ar",
            translate_ui=True,
            translate_encounters=True,
            apply_rtl_shaping=True,
            custom_font_path=dummy_font,
            glossary_path=glossary,
            export_zip=True,
            max_workers=2,
        )
        pack_dir = build_translation_pack(
            cfg=cfg,
            provider=MockProvider(),
            stop_event=threading.Event(),
            log=logs.append,
            progress=lambda _p, _s: None,
        )
        assert pack_dir is not None and (pack_dir / "manifest.json").is_file()
        manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
        assert manifest == {"languageName": "العربية (Arabic)", "localeId": "ar"}

        # Check strings.properties
        props_txt = (pack_dir / "assets" / "translation" / "strings.properties").read_text(encoding="utf-8")
        assert "mainmenu.begin=" in props_txt
        assert "{0}" in props_txt
        assert "{0, select, you{You are} other{{1} is}}" in props_txt

        # Check encounters.json preserves <PLAYER> speaker untouched and tags intact
        enc_out = json.loads((pack_dir / "assets" / "script" / "encounters.json").read_text(encoding="utf-8"))
        assert enc_out["INTRO"][1]["speaker"] == "<PLAYER>"
        assert "<PLAYER>" in enc_out["INTRO"][0]["text"]
        assert "[RED]" in enc_out["INTRO"][0]["text"]

        # Check all 6 UI font slots populated
        for fn in UI_FONT_FILES:
            assert (pack_dir / "assets" / "ui" / fn).is_file()

        # Check shareable ZIP export
        zip_path = cfg.output_dir / "ToA_TranslationPack_ar.zip"
        assert zip_path.is_file()
        with zipfile.ZipFile(zip_path, "r") as zchk:
            znames = set(zchk.namelist())
            assert "translations/ar/manifest.json" in znames
            assert "translations/ar/assets/translation/strings.properties" in znames
            assert "translations/ar/assets/script/encounters.json" in znames

        print("[PASS] test_end_to_end_pack_build_and_zip")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_real_jar_inspection_if_present():
    real_jar = Path(r"C:\Users\Admin\Desktop\Tales of Androgyny Arabic\TalesOfAndrogyny.jar")
    if not real_jar.is_file():
        print("[SKIP] Real JAR not present")
        return
    info = inspect_game_jar(real_jar)
    assert info.has_strings and info.has_encounters
    assert info.strings_count > 1000 and info.encounters_keys > 1000
    print(
        f"[PASS] test_real_jar_inspection: {info.strings_count:,} UI strings, "
        f"{info.encounters_keys:,} scenes ({info.encounters_unique_strings:,} unique lines)"
    )


if __name__ == "__main__":
    test_tokenizer_and_icu_protection()
    test_rtl_shaping_preserves_tags()
    test_end_to_end_pack_build_and_zip()
    test_real_jar_inspection_if_present()
    print("ALL_TESTS_PASSED=4/4")

