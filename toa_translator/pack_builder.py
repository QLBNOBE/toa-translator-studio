"""
Core Tales of Androgyny translation pack builder.

Reads translation/strings.properties and script/encounters.json directly from
the user's own TalesOfAndrogyny.jar (read-only), translates with resumable JSON
caches and token/brace validation, applies optional RTL shaping and custom TTF
fonts, and writes a clean official external translation pack under:
    <output_root>/translations/<locale_id>/
Plus an optional shareable ZIP archive for itch.io / GitHub sharing.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple
import zipfile

from .providers import TranslationProvider
from .rtl import shape_rtl_text
from .tokenizer import needs_translation, protect_text, restore_text, verify_and_fix_braces

UI_FONT_FILES = (
    "ArgosGeorge.ttf",
    "Arial.ttf",
    "Cagliostro-Regular.ttf",
    "Character Name.ttf",
    "Chunk.ttf",
    "Unifont.ttf",
)

STRINGS_JAR_PATH = "translation/strings.properties"
ENCOUNTERS_JAR_PATH = "script/encounters.json"


@dataclass
class JarInspection:
    jar_path: Path
    game_dir: Path
    has_strings: bool
    has_encounters: bool
    strings_count: int
    encounters_keys: int
    encounters_unique_strings: int


@dataclass
class BuildConfig:
    jar_path: Path
    output_dir: Path
    locale_id: str
    language_name: str
    target_lang_code: str
    translate_ui: bool = True
    translate_encounters: bool = True
    apply_rtl_shaping: bool = False
    custom_font_path: Optional[Path] = None
    glossary_path: Optional[Path] = None
    export_zip: bool = True
    max_workers: int = 4
    batch_max_items: int = 80
    batch_max_chars: int = 6000


LogCallback = Callable[[str], None]
ProgressCallback = Callable[[float, str], None]


def find_jar_in_path(selected: Path) -> Optional[Path]:
    """Resolve either a selected .jar file directly or a game directory containing TalesOfAndrogyny.jar."""
    if selected.is_file() and selected.suffix.lower() == ".jar":
        return selected
    if selected.is_dir():
        direct = selected / "TalesOfAndrogyny.jar"
        if direct.is_file():
            return direct
        jars = sorted(selected.glob("*.jar"))
        if jars:
            return jars[0]
    return None


def inspect_game_jar(jar_path: Path) -> JarInspection:
    """Inspect a TalesOfAndrogyny.jar archive without modifying it."""
    if not jar_path.is_file():
        raise FileNotFoundError(f"JAR file not found: {jar_path}")

    with zipfile.ZipFile(jar_path, "r") as zf:
        names = set(zf.namelist())
        has_strings = STRINGS_JAR_PATH in names
        has_encounters = ENCOUNTERS_JAR_PATH in names

        strings_count = 0
        if has_strings:
            raw = zf.read(STRINGS_JAR_PATH).decode("utf-8", errors="replace")
            for ln in raw.splitlines():
                if ln and not ln.startswith("#") and "=" in ln:
                    _, val = ln.split("=", 1)
                    if val.strip():
                        strings_count += 1

        encounters_keys = 0
        unique_strings = set()
        if has_encounters:
            data = json.loads(zf.read(ENCOUNTERS_JAR_PATH).decode("utf-8"))
            encounters_keys = len(data)
            for arr in data.values():
                for item in arr:
                    for fld in ("text", "speaker", "chatter"):
                        val = item.get(fld)
                        if isinstance(val, str) and val.strip():
                            if fld == "speaker" and val.startswith("<") and val.endswith(">"):
                                continue
                            unique_strings.add(val)

    return JarInspection(
        jar_path=jar_path,
        game_dir=jar_path.parent,
        has_strings=has_strings,
        has_encounters=has_encounters,
        strings_count=strings_count,
        encounters_keys=encounters_keys,
        encounters_unique_strings=len(unique_strings),
    )


def _load_json_dict(path: Path) -> Dict[str, str]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_json_dict(path: Path, data: Dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _chunk_batches(items: list, text_getter, max_items: int, max_chars: int) -> List[list]:
    batches: List[list] = []
    cur: list = []
    cur_chars = 0
    for it in items:
        s = text_getter(it)
        ilen = len(s) + 1
        if cur and (len(cur) >= max_items or cur_chars + ilen > max_chars):
            batches.append(cur)
            cur = []
            cur_chars = 0
        cur.append(it)
        cur_chars += ilen
    if cur:
        batches.append(cur)
    return batches


def build_translation_pack(
    cfg: BuildConfig,
    provider: TranslationProvider,
    stop_event: threading.Event,
    log: LogCallback,
    progress: ProgressCallback,
) -> Optional[Path]:
    """
    Execute the end-to-end translation pipeline with safe pause/resume caching.
    Returns the path to the generated pack directory (or None if stopped before completion).
    """
    t_start = time.time()
    pack_dir = cfg.output_dir / "translations" / cfg.locale_id
    assets_dir = pack_dir / "assets"
    cache_dir = cfg.output_dir / ".toa_translator_cache" / cfg.locale_id
    cache_dir.mkdir(parents=True, exist_ok=True)

    glossary: Dict[str, str] = {}
    if cfg.glossary_path and cfg.glossary_path.is_file():
        glossary = _load_json_dict(cfg.glossary_path)
        log(f"Loaded custom glossary: {len(glossary)} entries.")

    # Write manifest.json first
    pack_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "languageName": cfg.language_name.strip() or cfg.locale_id,
        "localeId": cfg.locale_id.strip(),
    }
    (pack_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    log(f"Created manifest.json for locale '{cfg.locale_id}' ({cfg.language_name}).")

    # Apply optional custom TTF font to all 6 UI font slots
    if cfg.custom_font_path and cfg.custom_font_path.is_file():
        ui_dir = assets_dir / "ui"
        ui_dir.mkdir(parents=True, exist_ok=True)
        for font_name in UI_FONT_FILES:
            shutil.copy2(cfg.custom_font_path, ui_dir / font_name)
        log(f"Installed custom font '{cfg.custom_font_path.name}' across {len(UI_FONT_FILES)} UI font slots.")

    with zipfile.ZipFile(cfg.jar_path, "r") as zf:
        raw_strings = zf.read(STRINGS_JAR_PATH).decode("utf-8", errors="replace") if cfg.translate_ui else None
        raw_encounters = (
            json.loads(zf.read(ENCOUNTERS_JAR_PATH).decode("utf-8"))
            if cfg.translate_encounters
            else None
        )

    # ------------------------------------------------------------------
    # Phase 1: UI & Menus (strings.properties)
    # ------------------------------------------------------------------
    if raw_strings is not None:
        progress(0.02, "Preparing UI strings (strings.properties)...")
        strings_cache_path = cache_dir / "strings_cache.json"
        cache = _load_json_dict(strings_cache_path)

        parsed_lines: List[Tuple[str, str, Optional[str]]] = []
        pending: List[Tuple[str, str, str, List[str]]] = []

        for line in raw_strings.splitlines():
            if not line or line.startswith("#") or "=" not in line:
                parsed_lines.append(("RAW", line, None))
                continue
            k, v = line.split("=", 1)
            k_strip = k.strip()
            v_clean = v.lstrip()
            parsed_lines.append(("KV", k_strip, v_clean))

            if k_strip in glossary:
                cache[k_strip] = glossary[k_strip]
            elif not v_clean or not needs_translation(v_clean):
                cache.setdefault(k_strip, v_clean)
            elif k_strip not in cache:
                prot, toks = protect_text(v_clean, prefix="T", unescape_props=True)
                pending.append((k_strip, v_clean, prot, toks))

        batches = _chunk_batches(pending, lambda x: x[2], cfg.batch_max_items, cfg.batch_max_chars)
        log(
            f"UI Strings: {len(cache)} cached, {len(pending)} to translate in {len(batches)} batches."
        )

        def write_strings_file():
            out_lines = []
            fixed_braces = 0
            for kind, k, v in parsed_lines:
                if kind == "RAW":
                    out_lines.append(k)
                else:
                    tr_val = cache.get(k, v or "")
                    tr_val, was_fixed = verify_and_fix_braces(v or "", tr_val)
                    if was_fixed:
                        fixed_braces += 1
                    if cfg.apply_rtl_shaping:
                        tr_val = shape_rtl_text(tr_val)
                    # Java .properties must remain single-line
                    tr_val = tr_val.replace("\r", "").replace("\n", r"\n")
                    out_lines.append(f"{k}={tr_val}")
            dst = assets_dir / "translation" / "strings.properties"
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
            return fixed_braces

        if batches:
            done_b = 0
            with ThreadPoolExecutor(max_workers=max(1, cfg.max_workers)) as pool:
                fut_map = {
                    pool.submit(
                        provider.translate_batch,
                        [item[2] for item in b],
                        cfg.target_lang_code,
                    ): b
                    for b in batches
                }
                for fut in as_completed(fut_map):
                    if stop_event.is_set():
                        _save_json_dict(strings_cache_path, cache)
                        write_strings_file()
                        log("Paused/stopped cleanly during UI strings. Progress saved to cache.")
                        return None
                    batch = fut_map[fut]
                    tr_list = fut.result()
                    for (k_strip, v_clean, _prot, toks), tr_text in zip(batch, tr_list):
                        if tr_text is not None:
                            cache[k_strip] = restore_text(tr_text, toks, prefix="T")
                    done_b += 1
                    frac = 0.02 + (0.28 if raw_encounters is not None else 0.90) * (done_b / len(batches))
                    progress(frac, f"UI Strings: batch {done_b}/{len(batches)}")
                    if done_b % 5 == 0 or done_b == len(batches):
                        _save_json_dict(strings_cache_path, cache)

        fixed_s = write_strings_file()
        _save_json_dict(strings_cache_path, cache)
        log(f"Finished strings.properties ({len(cache)} entries, {fixed_s} brace auto-fixes).")

    # ------------------------------------------------------------------
    # Phase 2: Encounters & Dialogue (encounters.json)
    # ------------------------------------------------------------------
    if raw_encounters is not None:
        if stop_event.is_set():
            return None
        base_frac = 0.30 if raw_strings is not None else 0.02
        progress(base_frac, "Scanning dialogue strings (encounters.json)...")
        enc_cache_path = cache_dir / "encounters_cache.json"
        enc_cache = _load_json_dict(enc_cache_path)

        unique_pending: Dict[str, Tuple[str, List[str]]] = {}
        for arr in raw_encounters.values():
            for item in arr:
                for fld in ("text", "speaker", "chatter"):
                    val = item.get(fld)
                    if not isinstance(val, str) or not val.strip():
                        continue
                    if fld == "speaker" and val.startswith("<") and val.endswith(">"):
                        continue
                    if val in glossary:
                        enc_cache[val] = glossary[val]
                        continue
                    if val in enc_cache:
                        continue
                    if not needs_translation(val):
                        enc_cache[val] = val
                        continue
                    if val not in unique_pending:
                        prot, toks = protect_text(val, prefix="E", unescape_props=False)
                        unique_pending[val] = (prot, toks)

        pending_list = [(orig, prot, toks) for orig, (prot, toks) in unique_pending.items()]
        batches = _chunk_batches(pending_list, lambda x: x[1], cfg.batch_max_items, cfg.batch_max_chars)
        log(
            f"Encounters: {len(enc_cache)} cached, {len(pending_list)} unique strings to translate in {len(batches)} batches."
        )

        if batches:
            done_b = 0
            t_enc = time.time()
            with ThreadPoolExecutor(max_workers=max(1, cfg.max_workers)) as pool:
                fut_map = {
                    pool.submit(
                        provider.translate_batch,
                        [item[1] for item in b],
                        cfg.target_lang_code,
                    ): b
                    for b in batches
                }
                for fut in as_completed(fut_map):
                    if stop_event.is_set():
                        _save_json_dict(enc_cache_path, enc_cache)
                        log("Paused/stopped cleanly during encounters. Cache saved — resume anytime!")
                        return None
                    batch = fut_map[fut]
                    tr_list = fut.result()
                    for (orig, _prot, toks), tr_text in zip(batch, tr_list):
                        if tr_text is not None:
                            enc_cache[orig] = restore_text(tr_text, toks, prefix="E")
                    done_b += 1
                    elapsed = max(0.1, time.time() - t_enc)
                    eta_s = int((elapsed / done_b) * (len(batches) - done_b))
                    frac = base_frac + (0.92 - base_frac) * (done_b / len(batches))
                    progress(frac, f"Encounters: batch {done_b}/{len(batches)} (ETA ~{eta_s}s)")
                    if done_b % 10 == 0 or done_b == len(batches):
                        _save_json_dict(enc_cache_path, enc_cache)
                        log(f"  Saved checkpoint: {done_b}/{len(batches)} batches ({len(enc_cache)} strings cached).")

        # Finalize encounters.json with brace verification & optional RTL shaping
        progress(0.94, "Validating placeholders & writing encounters.json...")
        out_data = {}
        fixed_enc = 0
        for k, arr in raw_encounters.items():
            loc_arr = []
            for item in arr:
                frag = {}
                for fld in ("text", "speaker", "chatter"):
                    if fld in item and item[fld] is not None:
                        orig = item[fld]
                        if fld == "speaker" and isinstance(orig, str) and orig.startswith("<") and orig.endswith(">"):
                            frag[fld] = orig
                        else:
                            tr_val = enc_cache.get(orig, orig)
                            tr_val, was_fixed = verify_and_fix_braces(orig, tr_val)
                            if was_fixed:
                                fixed_enc += 1
                            if cfg.apply_rtl_shaping and isinstance(tr_val, str):
                                tr_val = shape_rtl_text(tr_val)
                            frag[fld] = tr_val
                loc_arr.append(frag)
            out_data[k] = loc_arr

        dst_enc = assets_dir / "script" / "encounters.json"
        dst_enc.parent.mkdir(parents=True, exist_ok=True)
        dst_enc.write_text(json.dumps(out_data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        log(f"Finished encounters.json ({len(out_data)} scenes, {fixed_enc} brace auto-fixes).")

    # ------------------------------------------------------------------
    # Phase 3: Optional Shareable ZIP Pack Export
    # ------------------------------------------------------------------
    if cfg.export_zip:
        progress(0.97, "Packaging shareable .zip translation pack...")
        zip_path = cfg.output_dir / f"ToA_TranslationPack_{cfg.locale_id}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for file_path in sorted(pack_dir.rglob("*")):
                if file_path.is_file():
                    arcname = Path("translations") / cfg.locale_id / file_path.relative_to(pack_dir)
                    zout.write(file_path, arcname.as_posix())
        log(f"Exported shareable ZIP pack: {zip_path}")

    progress(1.0, f"Completed in {time.time() - t_start:.1f}s!")
    log(f"Translation pack ready at: {pack_dir}")
    return pack_dir
