<p align="center">
  <img src="assets/banner.jpg" alt="ToA Translator Studio" width="680">
</p>

# ToA Translator Studio (Beta)

An open-source, multi-language desktop GUI tool for generating official external translation packs (`translations/<locale>/`) for **Tales of Androgyny**.

Created by **QLB** — [GitHub](https://github.com/QLBNOBE) · [itch.io](https://f9j.itch.io) · [Email](mailto:zxxz14371@gmail.com)

> [!WARNING]
> **Beta Status:** This tool is currently in **Beta** and has **not yet been fully tested across the entire game** or every release version. While the pack builder and placeholder protection have been tested on the game's file structure, edge cases or formatting quirks may still occur in-game.
>
> **Testing & Feedback Appreciated:** If you try this tool, I would love to hear how it works for you! Please send your test feedback, bug reports, or compatibility updates via [GitHub Issues](https://github.com/QLBNOBE/toa-translator-studio/issues) or email (**zxxz14371@gmail.com**). If you would like to help me test and maintain compatibility with the full game and future updates (by sharing test results, gifting a copy, or supporting on [itch.io](https://f9j.itch.io)), it is greatly appreciated!

---

## Features

- **Zero modification to your original game archive:** Reads `TalesOfAndrogyny.jar` read-only and outputs a clean external translation pack folder + shareable `.zip`.
- **22+ Languages Out of the Box:** Arabic (RTL), Spanish, French, German, Portuguese, Russian, Turkish, Polish, Ukrainian, Chinese (Simplified/Traditional), Japanese, Korean, Indonesian, Vietnamese, Thai, Hindi, Persian, Urdu, Hebrew, Dutch, or any custom locale code.
- **Fast Free Mode + Optional AI Mode:**
  - **Google Translate (Free):** Works immediately with zero API key setup, adaptive batching, and automatic retry.
  - **AI API (Optional):** Bring your own key for OpenAI, Gemini (OpenAI-compatible endpoint), OpenRouter, DeepSeek, Groq, or local Ollama.
- **Safe Placeholder & Markup Protection:** Automatically protects `{0}`, nested ICU `{select/plural}` expressions, `<SPEAKER>` tags, LibGDX `[COLOR]` / `[%size]` markup, and `\n` line breaks, with post-translation brace validation so the game never crashes.
- **Resumable Checkpoints:** Pause or stop anytime—progress is saved in `.toa_translator_cache/<locale>/` and resumes instantly where you left off.
- **RTL & Custom Font Support:** Built-in Arabic/Persian/Urdu/Hebrew visual shaping (`arabic-reshaper` + `python-bidi`) plus one-click `.ttf` font installation across all 6 in-game UI font slots.

---


## Quick Start (Windows `.exe`)

1. Download **`ToA-Translator-Studio.exe`** from [GitHub Releases](https://github.com/QLBNOBE/toa-translator-studio/releases) or [itch.io](https://f9j.itch.io).
2. Double-click `ToA-Translator-Studio.exe` to launch—no Python or Java installation required.
3. Click **Browse JAR** and select your `TalesOfAndrogyny.jar`.
4. Choose your **Target Language** (and optionally a Unicode `.ttf` font if translating into Arabic, CJK, Russian, Thai, etc.).
5. Click **Start / Resume Translation**.
6. Once complete, launch *Tales of Androgyny* → **Options** → **Language** and select your new language!

---

## Running From Source

```bash
git clone https://github.com/QLBNOBE/toa-translator-studio.git
cd toa-translator-studio
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

### Building a Standalone Windows Executable

```bat
pip install pyinstaller pillow
build_exe.bat
```

Output will be created at `dist\ToA-Translator-Studio.exe`.

---

## Custom Glossary (Optional)

You can override specific UI keys or dialogue phrases by passing a JSON file (`glossary.example.json` included):

```json
{
  "mainmenu.begin": "Start Adventure",
  "mainmenu.options": "Settings",
  "stat.strength": "Strength"
}
```

---

## Font Recommendations for Non-Latin Scripts

The default game fonts cover Latin scripts. For Arabic, Cyrillic, CJK, Thai, Hindi, or Vietnamese, select a clean open-source Unicode `.ttf` font (for example, **Noto Sans**, **Noto Sans Arabic**, or **DejaVu Sans**) in the **Custom Font (.ttf)** field—the tool automatically installs it into `translations/<locale>/assets/ui/` for all 6 UI font slots.

---

## Support, Contact & Custom Translation Packs

This tool is free and open-source under **GPLv3**.

- **Support Development (Pay What You Want):** If this tool helped you enjoy the game in your language, you can voluntarily support updates on [itch.io (f9j.itch.io)](https://f9j.itch.io).
- **Custom / Ready-to-Play Translation Packs:** Prefer a ready-made, checked translation pack for your language or the latest game update without running the tool yourself? Contact me via email: **zxxz14371@gmail.com**.
- **Bug Reports & Help:** See [SUPPORT.md](SUPPORT.md) or open an issue on [GitHub Issues](https://github.com/QLBNOBE/toa-translator-studio/issues).

---

## Legal & Copyright Notice

This project is an independent community localization tool and is **not** affiliated with or endorsed by the creators of *Tales of Androgyny*. No copyrighted game assets, scripts, or JAR files are included in this repository. Users must supply their own legally obtained copy of `TalesOfAndrogyny.jar`.

Licensed under the **GNU General Public License v3.0 (GPL-3.0)** — see [LICENSE](LICENSE).
