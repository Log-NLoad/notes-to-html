#!/usr/bin/env python3
"""Build a 100% self-contained, mobile-first offline KaTeX HTML file."""

import argparse
import base64
import html
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_DIR / "assets"

UI_TEXT = {
    "fa": {
        "dir": "rtl",
        "search_placeholder": "جستجو در مفاهیم، فرمول‌ها و تمرین‌ها...",
        "print_btn": "چاپ / PDF",
        "dark_btn": "🌙",
        "light_btn": "☀️",
        "tab_summary": "۱. خلاصه و مفاهیم",
        "tab_cheat": "۲. برگه فرمول",
        "tab_qa": "۳. تمرین و خودآزمایی",
        "show_all": "نمایش همه پاسخ‌ها",
        "hide_all": "پنهان کردن همه",
    },
    "en": {
        "dir": "ltr",
        "search_placeholder": "Search concepts, formulas, and problems...",
        "print_btn": "Print / PDF",
        "dark_btn": "🌙",
        "light_btn": "☀️",
        "tab_summary": "1. Summary",
        "tab_cheat": "2. Formula Sheet",
        "tab_qa": "3. Practice & Quiz",
        "show_all": "Show All Answers",
        "hide_all": "Hide All Answers",
    },
}


def load_vazirmatn_css() -> str:
    woff2_path = ASSETS_DIR / "vazirmatn-vf.woff2"
    b64 = base64.b64encode(woff2_path.read_bytes()).decode("ascii")
    return (
        "@font-face {\n"
        '  font-family: "Vazirmatn";\n'
        f'  src: url("data:font/woff2;base64,{b64}") format("woff2-variations"),\n'
        f'       url("data:font/woff2;base64,{b64}") format("woff2");\n'
        "  font-weight: 100 900;\n"
        "  font-style: normal;\n"
        "  font-display: swap;\n"
        "}\n"
    )


def build_document(
    content_html: str,
    title: str,
    subtitle: str,
    lang: str,
    mode: str,
    dark_toggle: bool,
) -> str:
    ui = UI_TEXT[lang]
    katex_css = (ASSETS_DIR / "katex-offline.min.css").read_text(encoding="utf-8")
    shell_css = (ASSETS_DIR / "study-shell.css").read_text(encoding="utf-8")
    vazirmatn_css = load_vazirmatn_css()
    katex_js = (ASSETS_DIR / "katex.min.js").read_text(encoding="utf-8")
    engine_js = (ASSETS_DIR / "study-engine.js").read_text(encoding="utf-8")

    dark_btn_html = ""
    if dark_toggle:
        dark_btn_html = (
            f'<button id="themeToggle" class="theme-btn" type="button" '
            f'data-dark-label="{ui["dark_btn"]}" data-light-label="{ui["light_btn"]}" '
            f'onclick="toggleTheme()">{ui["dark_btn"]}</button>'
        )

    if mode == "guide":
        nav_controls = (
            f'<button class="tab-btn active" type="button" data-tab="summary">{ui["tab_summary"]}</button>'
            f'<button class="tab-btn" type="button" data-tab="cheat">{ui["tab_cheat"]}</button>'
            f'<button class="tab-btn" type="button" data-tab="qa">{ui["tab_qa"]}</button>'
        )
    else:
        nav_controls = (
            f'<button class="tab-btn" type="button" onclick="toggleAllAnswers(true)">{ui["show_all"]}</button>'
            f'<button class="tab-btn" type="button" onclick="toggleAllAnswers(false)">{ui["hide_all"]}</button>'
        )

    esc_title = html.escape(title)
    esc_subtitle = html.escape(subtitle)
    esc_search = html.escape(ui["search_placeholder"])

    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{ui['dir']}" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc_title}</title>
  <style>
{vazirmatn_css}
{katex_css}
  </style>
  <style>
{shell_css}
  </style>
</head>
<body>
  <header>
    <div class="container">
      <div class="header-top">
        <div>
          <h1>{esc_title}</h1>
          <p class="subtitle">{esc_subtitle}</p>
        </div>
        <div class="header-actions">
          {dark_btn_html}
          <button class="print-btn" type="button" onclick="window.print()">{ui['print_btn']}</button>
        </div>
      </div>
      <div class="controls">
        {nav_controls}
        <div class="search-box">
          <input id="searchInput" type="search" placeholder="{esc_search}" autocomplete="off" />
        </div>
      </div>
    </div>
  </header>

  <main class="container">
{content_html}
  </main>

  <script>
{katex_js}
  </script>
  <script>
{engine_js}
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Bundle study content into offline mobile-first KaTeX HTML.")
    parser.add_argument("--input", required=True, help="Path to body HTML fragment")
    parser.add_argument("--output", required=True, help="Output self-contained .html path")
    parser.add_argument("--title", required=True, help="Document title")
    parser.add_argument("--subtitle", default="", help="Document subtitle / scope")
    parser.add_argument("--lang", choices=["fa", "en"], default="fa", help="Primary prose language")
    parser.add_argument("--mode", choices=["guide", "notes"], default="guide", help="Output mode")
    parser.add_argument("--no-dark-toggle", action="store_true", help="Disable header dark-mode toggle")
    args = parser.parse_args()

    content = Path(args.input).read_text(encoding="utf-8")
    out_html = build_document(
        content_html=content,
        title=args.title,
        subtitle=args.subtitle,
        lang=args.lang,
        mode=args.mode,
        dark_toggle=not args.no_dark_toggle,
    )
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out_html, encoding="utf-8")
    print(f"Built {out_path} ({len(out_html.encode('utf-8')) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
