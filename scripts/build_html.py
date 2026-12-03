#!/usr/bin/env python3
"""Build a 100% self-contained, mobile-first offline KaTeX HTML file."""

import argparse
import base64
from dataclasses import dataclass
import html
from html.parser import HTMLParser
from pathlib import Path
import re

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = SKILL_DIR / "assets"

EXECUTABLE_SCRIPT_TYPES = frozenset(
    {
        "",
        "text/javascript",
        "application/javascript",
        "text/ecmascript",
        "application/ecmascript",
        "module",
    }
)
VOID_HTML_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
DEFAULT_GUIDE_TAB_KEYS = ("summary", "cheat", "qa")
BCP47_LANG_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8})*$")
RTL_LANG_PREFIXES = frozenset({"fa", "ar", "he", "ur", "ps", "sd", "yi"})


@dataclass(frozen=True)
class TabPanelSpec:
    key: str
    label: str | None
    active: bool

UI_TEXT = {
    "fa": {
        "dir": "rtl",
        "search_placeholder": "جستجو در مفاهیم، فرمول‌ها و تمرین‌ها...",
        "print_btn": "چاپ / PDF",
        "dark_btn": "🌙",
        "light_btn": "☀️",
        "tab_summary": "1. خلاصه و مفاهیم",
        "tab_cheat": "2. برگه فرمول",
        "tab_qa": "3. تمرین و خودآزمایی",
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


def _is_executable_script_type(script_type: str | None) -> bool:
    if not script_type:
        return True
    mime = script_type.split(";", 1)[0].strip().lower()
    return mime in EXECUTABLE_SCRIPT_TYPES


class FragmentExtractor(HTMLParser):
    """Extract non-SVG, non-template <style>, executable <script>, and top-level guide .tab-panel metadata."""

    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=False)
        self._source = source
        self._line_starts = [0]
        for i, ch in enumerate(source):
            if ch == "\n":
                self._line_starts.append(i + 1)
        self._svg_depth = 0
        self._template_depth = 0
        self._panel_depth = 0
        self._seen_tab_keys: set[str] = set()
        self._capture_tag: str | None = None
        self._capture_start: int | None = None
        self._in_ignored_raw_tag: str | None = None
        self.hoisted_styles: list[str] = []
        self.relocated_scripts: list[str] = []
        self.tab_panels: list[TabPanelSpec] = []
        self._remove_spans: list[tuple[int, int]] = []

    def _offset(self) -> int:
        line, col = self.getpos()
        return self._line_starts[line - 1] + col

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if self._capture_tag is not None or self._in_ignored_raw_tag is not None:
            return
        if tag_l == "svg":
            self._svg_depth += 1
            if self._panel_depth > 0:
                self._panel_depth += 1
            return
        if tag_l == "template":
            self._template_depth += 1
            if self._panel_depth > 0:
                self._panel_depth += 1
            return
        if self._svg_depth > 0 or self._template_depth > 0:
            if tag_l in ("style", "script"):
                self._in_ignored_raw_tag = tag_l
            return
        if tag_l == "style":
            self._capture_tag = "style"
            self._capture_start = self._offset()
            return
        if tag_l == "script":
            attr_map = {k.lower(): v for k, v in attrs}
            if _is_executable_script_type(attr_map.get("type")):
                self._capture_tag = "script"
                self._capture_start = self._offset()
            else:
                self._in_ignored_raw_tag = "script"
            return

        if self._panel_depth > 0:
            if tag_l not in VOID_HTML_TAGS:
                self._panel_depth += 1
            return

        attr_map = {k.lower(): (v or "") for k, v in attrs}
        classes = attr_map.get("class", "").split()
        el_id = attr_map.get("id", "")
        if "tab-panel" in classes and el_id.startswith("tab-") and len(el_id) > 4:
            key = el_id[4:]
            if key not in self._seen_tab_keys:
                self._seen_tab_keys.add(key)
                raw_label = html.unescape(attr_map.get("data-tab-label", "")).strip()
                self.tab_panels.append(
                    TabPanelSpec(
                        key=key,
                        label=raw_label or None,
                        active="active" in classes,
                    )
                )
            if tag_l not in VOID_HTML_TAGS:
                self._panel_depth = 1

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if self._in_ignored_raw_tag is not None:
            if tag_l == self._in_ignored_raw_tag:
                self._in_ignored_raw_tag = None
            return
        if self._capture_tag is not None:
            if tag_l == self._capture_tag and self._capture_start is not None:
                end_pos = self._offset()
                gt = self._source.find(">", end_pos)
                end_idx = (gt + 1) if gt != -1 else len(self._source)
                snippet = self._source[self._capture_start:end_idx]
                if self._capture_tag == "style":
                    self.hoisted_styles.append(snippet)
                else:
                    self.relocated_scripts.append(snippet)
                self._remove_spans.append((self._capture_start, end_idx))
                self._capture_tag = None
                self._capture_start = None
            return
        if tag_l == "svg" and self._svg_depth > 0:
            self._svg_depth -= 1
            if self._panel_depth > 0:
                self._panel_depth -= 1
            return
        if tag_l == "template" and self._template_depth > 0:
            self._template_depth -= 1
            if self._panel_depth > 0:
                self._panel_depth -= 1
            return
        if self._svg_depth == 0 and self._template_depth == 0 and self._panel_depth > 0:
            if tag_l not in VOID_HTML_TAGS:
                self._panel_depth -= 1

    def stripped_body(self) -> str:
        if not self._remove_spans:
            return self._source
        parts: list[str] = []
        cursor = 0
        for start, end in self._remove_spans:
            parts.append(self._source[cursor:start])
            cursor = end
        parts.append(self._source[cursor:])
        return "".join(parts)


def extract_fragment_assets(content_html: str) -> tuple[str, list[str], list[str], list[TabPanelSpec]]:
    extractor = FragmentExtractor(content_html)
    extractor.feed(content_html)
    extractor.close()
    return (
        extractor.stripped_body(),
        extractor.hoisted_styles,
        extractor.relocated_scripts,
        extractor.tab_panels,
    )


def _humanize_tab_key(key: str) -> str:
    parts = [p for p in re.split(r"[-_]+", key.strip()) if p]
    return " ".join(p.capitalize() for p in parts) if parts else key


def _build_guide_nav_controls(ui: dict[str, str], tab_panels: list[TabPanelSpec]) -> str:
    use_derived = bool(tab_panels) and (
        any(p.label is not None for p in tab_panels)
        or tuple(p.key for p in tab_panels) != DEFAULT_GUIDE_TAB_KEYS
    )
    panels = (
        tab_panels
        if use_derived
        else [
            TabPanelSpec(key=key, label=None, active=(idx == 0))
            for idx, key in enumerate(DEFAULT_GUIDE_TAB_KEYS)
        ]
    )

    default_labels = {
        "summary": ui["tab_summary"],
        "cheat": ui["tab_cheat"],
        "qa": ui["tab_qa"],
    }
    has_active = any(p.active for p in panels)
    buttons: list[str] = []
    for idx, panel in enumerate(panels):
        is_active = panel.active or (not has_active and idx == 0)
        cls = "tab-btn active" if is_active else "tab-btn"
        label = panel.label or default_labels.get(panel.key) or _humanize_tab_key(panel.key)
        buttons.append(
            f'<button class="{cls}" type="button" data-tab="{html.escape(panel.key, quote=True)}">'
            f"{html.escape(label)}</button>"
        )
    return "".join(buttons)


def _validate_lang_tag(lang: str) -> str:
    cleaned = lang.strip()
    if not BCP47_LANG_RE.match(cleaned):
        raise ValueError(f"Invalid BCP-47 language tag: {lang!r}")
    return cleaned


def _resolve_lang_and_dir(lang: str, direction: str) -> tuple[str, str, dict[str, str]]:
    cleaned = _validate_lang_tag(lang)
    primary = cleaned.split("-", 1)[0].lower()
    ui = UI_TEXT.get(primary, UI_TEXT["en"])
    if direction == "auto":
        doc_dir = "rtl" if primary in RTL_LANG_PREFIXES else "ltr"
    elif direction in ("rtl", "ltr"):
        doc_dir = direction
    else:
        raise ValueError(f"Invalid direction: {direction!r}")
    return cleaned, doc_dir, ui


def build_document(
    content_html: str,
    title: str,
    subtitle: str,
    lang: str,
    mode: str,
    dark_toggle: bool,
    direction: str = "auto",
) -> str:
    clean_lang, doc_dir, ui = _resolve_lang_and_dir(lang, direction)
    katex_css = (ASSETS_DIR / "katex-offline.min.css").read_text(encoding="utf-8")
    shell_css = (ASSETS_DIR / "study-shell.css").read_text(encoding="utf-8")
    vazirmatn_css = load_vazirmatn_css()
    katex_js = (ASSETS_DIR / "katex.min.js").read_text(encoding="utf-8")
    engine_js = (ASSETS_DIR / "study-engine.js").read_text(encoding="utf-8")
    body_html, hoisted_styles, relocated_scripts, tab_panels = extract_fragment_assets(content_html)
    hoisted_styles_block = ("\n" + "\n".join(f"  {s}" for s in hoisted_styles)) if hoisted_styles else ""
    relocated_scripts_block = ("\n" + "\n".join(f"  {s}" for s in relocated_scripts)) if relocated_scripts else ""

    dark_btn_html = ""
    if dark_toggle:
        dark_btn_html = (
            f'<button id="themeToggle" class="theme-btn" type="button" '
            f'data-dark-label="{ui["dark_btn"]}" data-light-label="{ui["light_btn"]}" '
            f'onclick="toggleTheme()">{ui["dark_btn"]}</button>'
        )

    if mode == "guide":
        nav_controls = _build_guide_nav_controls(ui, tab_panels)
    else:
        nav_controls = (
            f'<button class="tab-btn" type="button" onclick="toggleAllAnswers(true)">{ui["show_all"]}</button>'
            f'<button class="tab-btn" type="button" onclick="toggleAllAnswers(false)">{ui["hide_all"]}</button>'
        )

    esc_title = html.escape(title)
    esc_subtitle = html.escape(subtitle)
    esc_search = html.escape(ui["search_placeholder"])

    return f"""<!DOCTYPE html>
<html lang="{html.escape(clean_lang, quote=True)}" dir="{doc_dir}" data-theme="light">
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
  </style>{hoisted_styles_block}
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
{body_html}
  </main>

  <script>
{katex_js}
  </script>
  <script>
{engine_js}
  </script>{relocated_scripts_block}
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Bundle study content into offline mobile-first KaTeX HTML.")
    parser.add_argument("--input", required=True, help="Path to body HTML fragment")
    parser.add_argument("--output", required=True, help="Output self-contained .html path")
    parser.add_argument("--title", required=True, help="Document title")
    parser.add_argument("--subtitle", default="", help="Document subtitle / scope")
    parser.add_argument("--lang", default="fa", help="Primary prose BCP-47 language code (e.g. fa, en, de, ar)")
    parser.add_argument(
        "--dir",
        choices=["auto", "rtl", "ltr"],
        default="auto",
        help="Document text direction (default: inferred from --lang)",
    )
    parser.add_argument("--mode", choices=["guide", "notes"], default="guide", help="Output mode")
    parser.add_argument("--no-dark-toggle", action="store_true", help="Disable header dark-mode toggle")
    args = parser.parse_args()

    try:
        _validate_lang_tag(args.lang)
    except ValueError as exc:
        parser.error(str(exc))

    content = Path(args.input).read_text(encoding="utf-8")
    out_html = build_document(
        content_html=content,
        title=args.title,
        subtitle=args.subtitle,
        lang=args.lang,
        mode=args.mode,
        dark_toggle=not args.no_dark_toggle,
        direction=args.dir,
    )
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(out_html, encoding="utf-8")
    print(f"Built {out_path} ({len(out_html.encode('utf-8')) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
