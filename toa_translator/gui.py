"""Modern dark English GUI for ToA Translator Studio (CustomTkinter)."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Optional
import webbrowser

import customtkinter as ctk

try:
    from PIL import Image
except ImportError:
    Image = None

from . import __app_name__, __version__
from .languages import LANGUAGE_PRESETS, PRESETS_BY_UI_LABEL
from .pack_builder import BuildConfig, build_translation_pack, find_jar_in_path, inspect_game_jar
from .providers import GoogleTranslateFreeProvider, OpenAICompatibleProvider
from .rtl import RTL_AVAILABLE

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class TranslatorStudioApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{__app_name__} v{__version__}")
        self.geometry("920x740")
        self.minsize(820, 680)
        self._apply_window_icon()

        self._stop_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._detected_jar: Optional[Path] = None
        self._last_output_dir: Optional[Path] = None

        self._build_ui()

    def _asset_path(self, filename: str) -> Path:
        base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
        return base_dir / "assets" / filename

    def _apply_window_icon(self) -> None:
        try:
            ico_path = self._asset_path("app_icon.ico")
            if ico_path.is_file():
                ico_str = str(ico_path)
                self.iconbitmap(default=ico_str)
                # CustomTkinter re-applies its default icon ~200ms after init on Windows
                self.after(250, lambda: self.iconbitmap(ico_str))
        except Exception:
            pass

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        # Header
        header = ctk.CTkFrame(self, corner_radius=10)
        header.grid(row=0, column=0, padx=16, pady=(14, 8), sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text=f"{__app_name__}",
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, padx=14, pady=(10, 2), sticky="w")
        ctk.CTkLabel(
            header,
            text="Open-Source Multi-Language Translation Pack Generator for Tales of Androgyny (GPLv3)",
            font=ctk.CTkFont(size=12),
            text_color=("gray40", "gray70"),
        ).grid(row=1, column=0, padx=14, pady=(0, 10), sticky="w")

        # GitHub profile button (top-right of header)
        self._github_icon = None
        gh_icon_path = self._asset_path("github_icon.png")
        if Image is not None and gh_icon_path.is_file():
            try:
                pil_img = Image.open(gh_icon_path).convert("RGBA")
                self._github_icon = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(20, 20))
            except Exception:
                self._github_icon = None

        ctk.CTkButton(
            header,
            text="QLBNOBE",
            image=self._github_icon,
            compound="left",
            width=118,
            height=34,
            corner_radius=8,
            fg_color="#24292F",
            hover_color="#32383F",
            border_width=1,
            border_color="#444C56",
            font=ctk.CTkFont(size=13, weight="bold"),
            cursor="hand2",
            command=lambda: webbrowser.open("https://github.com/QLBNOBE"),
        ).grid(row=0, column=1, rowspan=2, padx=14, pady=10, sticky="e")

        # Step 1: Game JAR & Output Folder
        sec1 = ctk.CTkFrame(self, corner_radius=10)
        sec1.grid(row=1, column=0, padx=16, pady=6, sticky="ew")
        sec1.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(sec1, text="1. Game Folder / JAR", font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, columnspan=3, padx=12, pady=(8, 4), sticky="w"
        )

        ctk.CTkLabel(sec1, text="TalesOfAndrogyny.jar:").grid(row=1, column=0, padx=12, pady=4, sticky="w")
        self.jar_var = tk.StringVar()
        ctk.CTkEntry(sec1, textvariable=self.jar_var, placeholder_text="Select TalesOfAndrogyny.jar or game folder...").grid(
            row=1, column=1, padx=6, pady=4, sticky="ew"
        )
        ctk.CTkButton(sec1, text="Browse JAR", width=110, command=self._browse_jar).grid(
            row=1, column=2, padx=(4, 12), pady=4
        )

        ctk.CTkLabel(sec1, text="Output Folder:").grid(row=2, column=0, padx=12, pady=4, sticky="w")
        self.out_var = tk.StringVar()
        ctk.CTkEntry(sec1, textvariable=self.out_var, placeholder_text="Defaults to game folder (creates translations/<lang>/)").grid(
            row=2, column=1, padx=6, pady=4, sticky="ew"
        )
        ctk.CTkButton(sec1, text="Browse Dir", width=110, command=self._browse_output).grid(
            row=2, column=2, padx=(4, 12), pady=4
        )

        self.jar_info_lbl = ctk.CTkLabel(
            sec1,
            text="No game archive selected yet. Your original .jar is never modified.",
            font=ctk.CTkFont(size=11),
            text_color=("gray45", "gray65"),
        )
        self.jar_info_lbl.grid(row=3, column=0, columnspan=3, padx=12, pady=(2, 8), sticky="w")

        # Step 2: Language & Engine Settings
        sec2 = ctk.CTkFrame(self, corner_radius=10)
        sec2.grid(row=2, column=0, padx=16, pady=6, sticky="ew")
        sec2.grid_columnconfigure(1, weight=1)
        sec2.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(sec2, text="2. Target Language & Translation Engine", font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, columnspan=4, padx=12, pady=(8, 4), sticky="w"
        )

        ctk.CTkLabel(sec2, text="Target Language:").grid(row=1, column=0, padx=12, pady=4, sticky="w")
        preset_labels = [p.ui_label for p in LANGUAGE_PRESETS] + ["Custom..."]
        self.lang_var = tk.StringVar(value=preset_labels[0])
        self.lang_menu = ctk.CTkOptionMenu(sec2, values=preset_labels, variable=self.lang_var, command=self._on_lang_change)
        self.lang_menu.grid(row=1, column=1, padx=6, pady=4, sticky="ew")

        ctk.CTkLabel(sec2, text="Engine:").grid(row=1, column=2, padx=(12, 4), pady=4, sticky="w")
        self.engine_var = tk.StringVar(value="Google Translate (Free - No API Key)")
        self.engine_menu = ctk.CTkOptionMenu(
            sec2,
            values=["Google Translate (Free - No API Key)", "AI API (OpenAI / Gemini / Ollama)"],
            variable=self.engine_var,
            command=self._on_engine_change,
        )
        self.engine_menu.grid(row=1, column=3, padx=(4, 12), pady=4, sticky="ew")

        # Locale ID + Display Name row
        ctk.CTkLabel(sec2, text="Locale Code:").grid(row=2, column=0, padx=12, pady=4, sticky="w")
        self.locale_var = tk.StringVar(value="ar")
        ctk.CTkEntry(sec2, textvariable=self.locale_var, width=120).grid(row=2, column=1, padx=6, pady=4, sticky="ew")

        ctk.CTkLabel(sec2, text="In-Game Name:").grid(row=2, column=2, padx=(12, 4), pady=4, sticky="w")
        self.lang_name_var = tk.StringVar(value="العربية (Arabic)")
        ctk.CTkEntry(sec2, textvariable=self.lang_name_var).grid(row=2, column=3, padx=(4, 12), pady=4, sticky="ew")

        # Optional AI API Frame (hidden by default when Free Google Translate is selected)
        self.ai_frame = ctk.CTkFrame(sec2, fg_color=("gray88", "gray18"), corner_radius=8)
        self.ai_frame.grid_columnconfigure(1, weight=1)
        self.ai_frame.grid_columnconfigure(3, weight=1)

        ctk.CTkLabel(self.ai_frame, text="API Base URL:").grid(row=0, column=0, padx=10, pady=4, sticky="w")
        self.api_url_var = tk.StringVar(value="https://api.openai.com/v1")
        ctk.CTkEntry(self.ai_frame, textvariable=self.api_url_var).grid(row=0, column=1, padx=4, pady=4, sticky="ew")

        ctk.CTkLabel(self.ai_frame, text="Model:").grid(row=0, column=2, padx=(10, 4), pady=4, sticky="w")
        self.api_model_var = tk.StringVar(value="gpt-4o-mini")
        ctk.CTkEntry(self.ai_frame, textvariable=self.api_model_var).grid(row=0, column=3, padx=(4, 10), pady=4, sticky="ew")

        ctk.CTkLabel(self.ai_frame, text="API Key:").grid(row=1, column=0, padx=10, pady=(2, 6), sticky="w")
        self.api_key_var = tk.StringVar()
        ctk.CTkEntry(self.ai_frame, textvariable=self.api_key_var, show="*", placeholder_text="Your API key (optional for local Ollama)").grid(
            row=1, column=1, columnspan=3, padx=(4, 10), pady=(2, 6), sticky="ew"
        )

        # Step 3: Options (Scope, RTL, Custom Font, Glossary, Threads)
        sec3 = ctk.CTkFrame(self, corner_radius=10)
        sec3.grid(row=3, column=0, padx=16, pady=6, sticky="ew")
        sec3.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(sec3, text="3. Options, Fonts & Packaging", font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=0, columnspan=4, padx=12, pady=(8, 4), sticky="w"
        )

        cb_row = ctk.CTkFrame(sec3, fg_color="transparent")
        cb_row.grid(row=1, column=0, columnspan=4, padx=12, pady=4, sticky="ew")

        self.ui_var = tk.BooleanVar(value=True)
        self.enc_var = tk.BooleanVar(value=True)
        self.zip_var = tk.BooleanVar(value=True)
        self.rtl_var = tk.BooleanVar(value=True)  # Arabic is default preset

        ctk.CTkCheckBox(cb_row, text="Translate UI & Menus", variable=self.ui_var).pack(side="left", padx=(0, 14))
        ctk.CTkCheckBox(cb_row, text="Translate Dialogue & Encounters", variable=self.enc_var).pack(side="left", padx=(0, 14))
        ctk.CTkCheckBox(cb_row, text="Export Shareable .ZIP", variable=self.zip_var).pack(side="left", padx=(0, 14))
        self.rtl_cb = ctk.CTkCheckBox(
            cb_row,
            text="RTL Shaping (Arabic/Persian/Hebrew)",
            variable=self.rtl_var,
            state="normal" if RTL_AVAILABLE else "disabled",
        )
        self.rtl_cb.pack(side="left")

        ctk.CTkLabel(sec3, text="Custom Font (.ttf):").grid(row=2, column=0, padx=12, pady=4, sticky="w")
        self.font_var = tk.StringVar()
        ctk.CTkEntry(
            sec3,
            textvariable=self.font_var,
            placeholder_text="Optional: Unicode .ttf font (recommended for Arabic, CJK, Russian, Thai...)",
        ).grid(row=2, column=1, columnspan=2, padx=6, pady=4, sticky="ew")
        ctk.CTkButton(sec3, text="Choose TTF", width=110, command=self._browse_font).grid(
            row=2, column=3, padx=(4, 12), pady=4
        )

        ctk.CTkLabel(sec3, text="Custom Glossary (.json):").grid(row=3, column=0, padx=12, pady=(4, 8), sticky="w")
        self.glossary_var = tk.StringVar()
        ctk.CTkEntry(
            sec3,
            textvariable=self.glossary_var,
            placeholder_text="Optional: JSON key/phrase overrides",
        ).grid(row=3, column=1, padx=6, pady=(4, 8), sticky="ew")

        threads_frame = ctk.CTkFrame(sec3, fg_color="transparent")
        threads_frame.grid(row=3, column=2, padx=6, pady=(4, 8), sticky="e")
        ctk.CTkLabel(threads_frame, text="Workers:").pack(side="left", padx=(0, 4))
        self.workers_var = tk.StringVar(value="4")
        ctk.CTkOptionMenu(threads_frame, values=["1", "2", "4", "6"], width=65, variable=self.workers_var).pack(side="left")

        ctk.CTkButton(sec3, text="Choose JSON", width=110, command=self._browse_glossary).grid(
            row=3, column=3, padx=(4, 12), pady=(4, 8)
        )

        # Step 4: Progress, Actions & Live Log Console
        sec4 = ctk.CTkFrame(self, corner_radius=10)
        sec4.grid(row=4, column=0, padx=16, pady=(6, 14), sticky="nsew")
        sec4.grid_columnconfigure(0, weight=1)
        sec4.grid_rowconfigure(2, weight=1)

        btn_row = ctk.CTkFrame(sec4, fg_color="transparent")
        btn_row.grid(row=0, column=0, padx=12, pady=(10, 6), sticky="ew")

        self.start_btn = ctk.CTkButton(
            btn_row,
            text="Start / Resume Translation",
            height=38,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._start_translation,
        )
        self.start_btn.pack(side="left", padx=(0, 10))

        self.stop_btn = ctk.CTkButton(
            btn_row,
            text="Pause / Stop Safely",
            height=38,
            fg_color="#a83232",
            hover_color="#852626",
            state="disabled",
            command=self._stop_translation,
        )
        self.stop_btn.pack(side="left", padx=(0, 10))

        self.open_btn = ctk.CTkButton(
            btn_row,
            text="Open Output Folder",
            height=38,
            fg_color=("gray70", "gray30"),
            command=self._open_output,
        )
        self.open_btn.pack(side="right")

        prog_frame = ctk.CTkFrame(sec4, fg_color="transparent")
        prog_frame.grid(row=1, column=0, padx=12, pady=(0, 6), sticky="ew")
        prog_frame.grid_columnconfigure(0, weight=1)

        self.progress_bar = ctk.CTkProgressBar(prog_frame)
        self.progress_bar.set(0)
        self.progress_bar.grid(row=0, column=0, sticky="ew", pady=(0, 4))

        self.status_lbl = ctk.CTkLabel(prog_frame, text="Ready.", font=ctk.CTkFont(size=12))
        self.status_lbl.grid(row=1, column=0, sticky="w")

        self.log_box = ctk.CTkTextbox(sec4, font=ctk.CTkFont(family="Consolas", size=12))
        self.log_box.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="nsew")
        self.log_box.configure(state="disabled")

        self._log("Welcome to ToA Translator Studio! Select your TalesOfAndrogyny.jar to begin.")

    # ------------------------------------------------------------------
    # UI Helpers & Callbacks
    # ------------------------------------------------------------------
    def _log(self, msg: str) -> None:
        def _append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", msg + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.after(0, _append)

    def _set_progress(self, value: float, status: str) -> None:
        def _upd():
            self.progress_bar.set(max(0.0, min(1.0, value)))
            self.status_lbl.configure(text=status)
        self.after(0, _upd)

    def _on_lang_change(self, choice: str) -> None:
        preset = PRESETS_BY_UI_LABEL.get(choice)
        if preset:
            self.locale_var.set(preset.locale_id)
            self.lang_name_var.set(preset.display_name)
            self.rtl_var.set(preset.is_rtl and RTL_AVAILABLE)
            if preset.needs_unicode_font and not self.font_var.get().strip():
                self._log(
                    f"Tip: '{preset.ui_label}' uses non-Latin glyphs. Choosing a Unicode .ttf font (e.g. Noto Sans) is recommended."
                )

    def _on_engine_change(self, choice: str) -> None:
        if "AI API" in choice:
            self.ai_frame.grid(row=3, column=0, columnspan=4, padx=12, pady=(4, 8), sticky="ew")
        else:
            self.ai_frame.grid_forget()

    def _browse_jar(self) -> None:
        path = filedialog.askopenfilename(
            title="Select TalesOfAndrogyny.jar",
            filetypes=[("Java Archive", "*.jar"), ("All Files", "*.*")],
        )
        if not path:
            return
        jar = find_jar_in_path(Path(path))
        if not jar:
            messagebox.showerror("Invalid File", "Could not find a valid TalesOfAndrogyny.jar.")
            return
        self.jar_var.set(str(jar))
        if not self.out_var.get().strip():
            self.out_var.set(str(jar.parent))
        self._inspect_selected_jar(jar)

    def _inspect_selected_jar(self, jar: Path) -> None:
        self.jar_info_lbl.configure(text="Inspecting JAR archive...")
        def _work():
            try:
                info = inspect_game_jar(jar)
                self._detected_jar = info.jar_path
                txt = (
                    f"Verified JAR: {info.strings_count:,} UI strings | "
                    f"{info.encounters_keys:,} scenes ({info.encounters_unique_strings:,} unique lines)"
                )
                self.after(0, lambda: self.jar_info_lbl.configure(text=txt, text_color=("#1f8a4c", "#4ade80")))
                self._log(txt)
            except Exception as exc:
                self.after(0, lambda: self.jar_info_lbl.configure(text=f"Error reading JAR: {exc}", text_color="#f87171"))
                self._log(f"Error inspecting JAR: {exc}")
        threading.Thread(target=_work, daemon=True).start()

    def _browse_output(self) -> None:
        path = filedialog.askdirectory(title="Select Output Folder")
        if path:
            self.out_var.set(path)

    def _browse_font(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Custom Unicode TTF Font",
            filetypes=[("TrueType Font", "*.ttf"), ("All Files", "*.*")],
        )
        if path:
            self.font_var.set(path)

    def _browse_glossary(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Custom Glossary JSON",
            filetypes=[("JSON File", "*.json"), ("All Files", "*.*")],
        )
        if path:
            self.glossary_var.set(path)

    def _open_output(self) -> None:
        target = self._last_output_dir or (Path(self.out_var.get().strip()) if self.out_var.get().strip() else None)
        if target and target.exists():
            os.startfile(str(target))
        else:
            messagebox.showinfo("Output Folder", "Select an output folder or run a translation first.")

    def _start_translation(self) -> None:
        if self._worker_thread and self._worker_thread.is_alive():
            return

        jar_raw = self.jar_var.get().strip()
        if not jar_raw:
            messagebox.showwarning("Missing JAR", "Please select TalesOfAndrogyny.jar first.")
            return
        jar = find_jar_in_path(Path(jar_raw))
        if not jar or not jar.is_file():
            messagebox.showerror("Invalid JAR", "Selected JAR path does not exist.")
            return

        out_raw = self.out_var.get().strip() or str(jar.parent)
        out_dir = Path(out_raw)
        locale_id = self.locale_var.get().strip()
        lang_name = self.lang_name_var.get().strip() or locale_id
        if not locale_id:
            messagebox.showwarning("Missing Locale", "Please enter a Locale Code (e.g., es, ar, ru).")
            return
        if not self.ui_var.get() and not self.enc_var.get():
            messagebox.showwarning("Nothing Selected", "Select at least UI Strings or Encounters to translate.")
            return

        preset = PRESETS_BY_UI_LABEL.get(self.lang_var.get())
        target_code = preset.google_code if preset else locale_id

        if "AI API" in self.engine_var.get():
            provider = OpenAICompatibleProvider(
                api_key=self.api_key_var.get(),
                base_url=self.api_url_var.get(),
                model=self.api_model_var.get(),
            )
            batch_items, batch_chars = 25, 2800
        else:
            provider = GoogleTranslateFreeProvider()
            batch_items, batch_chars = 90, 6500

        font_path = Path(self.font_var.get().strip()) if self.font_var.get().strip() else None
        glossary_path = Path(self.glossary_var.get().strip()) if self.glossary_var.get().strip() else None

        cfg = BuildConfig(
            jar_path=jar,
            output_dir=out_dir,
            locale_id=locale_id,
            language_name=lang_name,
            target_lang_code=target_code,
            translate_ui=self.ui_var.get(),
            translate_encounters=self.enc_var.get(),
            apply_rtl_shaping=self.rtl_var.get(),
            custom_font_path=font_path,
            glossary_path=glossary_path,
            export_zip=self.zip_var.get(),
            max_workers=int(self.workers_var.get()),
            batch_max_items=batch_items,
            batch_max_chars=batch_chars,
        )

        self._stop_event.clear()
        self._last_output_dir = out_dir
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._set_progress(0.0, "Starting translation...")
        self._log(f"--- Starting build: locale={locale_id} | engine={provider.name} | workers={cfg.max_workers} ---")

        def _run():
            try:
                result_dir = build_translation_pack(
                    cfg=cfg,
                    provider=provider,
                    stop_event=self._stop_event,
                    log=self._log,
                    progress=self._set_progress,
                )
                if result_dir:
                    self._last_output_dir = result_dir.parent.parent
                    self.after(
                        0,
                        lambda: messagebox.showinfo(
                            "Translation Complete",
                            f"Translation pack generated successfully!\n\nFolder:\n{result_dir}\n\n"
                            "Open the game -> Options -> Language to select your new translation.",
                        ),
                    )
            except Exception as exc:
                self._log(f"ERROR: {exc}")
                self._set_progress(0.0, f"Error: {exc}")
                self.after(0, lambda: messagebox.showerror("Translation Error", str(exc)))
            finally:
                self.after(0, self._reset_buttons)

        self._worker_thread = threading.Thread(target=_run, daemon=True)
        self._worker_thread.start()

    def _stop_translation(self) -> None:
        self._stop_event.set()
        self.stop_btn.configure(state="disabled")
        self._set_progress(self.progress_bar.get(), "Pausing safely after active batches finish...")
        self._log("Pause requested. Waiting for current batch(es) to save checkpoint...")

    def _reset_buttons(self) -> None:
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")


def launch_gui() -> None:
    app = TranslatorStudioApp()
    app.mainloop()

