# Support & Help — ToA Translator Studio (Beta)

Thank you for using **ToA Translator Studio**!

> **Beta Notice:** This project is currently in **Beta** and has not yet been tested end-to-end across the complete game or every game update. Your test reports and feedback are essential for improving compatibility. If you test a generated translation pack, please let me know what worked, what broke, or what changed in newer game versions—and if you'd like to help support testing on the full game and future releases (via feedback, gifting a copy, or voluntary support on [f9j.itch.io](https://f9j.itch.io)), I'd truly appreciate it!

Here is how to troubleshoot common issues, get help, or support the project.

---

## Common Questions & Troubleshooting

### 1. Text appears as boxes (`□□□`) in-game
The default game fonts only include Latin characters.
- Download an open-source Unicode `.ttf` font for your language (such as **Noto Sans Arabic**, **Noto Sans CJK**, **Noto Sans**, or **DejaVu Sans**).
- Select it in the **Custom Font (.ttf)** field before clicking **Start / Resume Translation**.
- The tool will automatically install it into all 6 UI font slots (`assets/ui/`).

### 2. Translation paused or slowed down (Rate Limit)
When using the free Google Translate mode on ~38,000+ lines, occasional temporary rate limits are normal.
- Lower **Workers** from `4` to `2` or `3`.
- You can safely click **Pause / Stop Safely** at any time—all completed lines are saved automatically in `.toa_translator_cache/<locale>/` and will resume right where you left off.
- For faster or higher-quality literary translation, switch **Engine** to **OpenAI-Compatible AI API** and use your own API key (OpenAI, Gemini, OpenRouter, DeepSeek, Groq, or local Ollama).

### 3. Does this modify my `TalesOfAndrogyny.jar`?
**No.** The tool opens `TalesOfAndrogyny.jar` in read-only mode and writes only to `translations/<locale>/` (plus an optional shareable `.zip`).

---

## How to Reach Me

- **Bug Reports & Feature Requests:** [GitHub Issues](https://github.com/QLBNOBE/toa-translator-studio/issues)
- **Direct Contact & Custom Translation Requests:** `zxxz14371@gmail.com`
- **Official Releases & Voluntary Support (Pay What You Want):** [f9j.itch.io](https://f9j.itch.io)
- **Developer Profile:** [github.com/QLBNOBE](https://github.com/QLBNOBE)

