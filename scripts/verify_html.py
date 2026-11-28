#!/usr/bin/env python3
"""Verify self-contained offline KaTeX HTML notes for integrity, strict LaTeX, and mobile rules."""

import argparse
import html
import json
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
KATEX_JS = SKILL_DIR / "assets" / "katex.min.js"

RTL_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
UNICODE_MATH_HACKS = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞]")


class MathExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.depth = 0
        self.current_kind: str | None = None
        self.buf: list[str] = []
        self.exprs: list[tuple[str, str]] = []
        self.nested_tag_errors: list[str] = []
        self.in_style_or_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("style", "script"):
            self.in_style_or_script = True
        if self.in_style_or_script:
            return
        attr_dict = dict(attrs)
        classes = (attr_dict.get("class") or "").split()
        if self.depth > 0:
            self.depth += 1
            self.nested_tag_errors.append(
                f"Unescaped '<' or nested <{tag}> inside math span near: {''.join(self.buf)[:60]!r}"
            )
            return
        if "tex-block" in classes or "tex" in classes:
            self.depth = 1
            self.current_kind = "block" if "tex-block" in classes else "inline"
            self.buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("style", "script"):
            self.in_style_or_script = False
            return
        if self.depth == 0:
            return
        self.depth -= 1
        if self.depth == 0:
            raw = html.unescape("".join(self.buf)).strip()
            self.exprs.append((self.current_kind or "inline", raw))
            self.current_kind = None
            self.buf = []

    def handle_data(self, data: str) -> None:
        if self.depth > 0:
            if "<" in data or ">" in data:
                self.nested_tag_errors.append(
                    f"Unescaped '<' or '>' inside math span near: {data[:60]!r} (use &lt; / &gt;)"
                )
            self.buf.append(data)

    def handle_entityref(self, name: str) -> None:
        if self.depth > 0:
            self.buf.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if self.depth > 0:
            self.buf.append(f"&#{name};")


def verify_file(path: Path) -> list[str]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")

    # 1. Self-containment & bundled fonts
    if "data:font/woff2;base64," not in text:
        errors.append("Missing embedded Base64 WOFF2 fonts.")
    if 'font-family: "Vazirmatn"' not in text and "font-family:'Vazirmatn'" not in text:
        errors.append("Missing embedded Vazirmatn @font-face rule.")
    if "url(fonts/" in text or 'url("fonts/' in text:
        errors.append("Found unresolved relative KaTeX font URL (url(fonts/...)).")
    if re.search(r"<(script|link)\b[^>]*(src|href)=[\"']https?://", text, re.I):
        errors.append("Found external CDN <script> or <link> dependency.")

    # 2. Readability floor & mobile reflow invariants
    if "0.92em" not in text:
        errors.append("Missing 0.92em dynamic math readability floor.")
    if ".math-seg" not in text:
        errors.append("Missing .math-seg relation-first grouping.")

    # 3. Stray ASCII control characters (e.g. \f or \t from unescaped LaTeX in Python strings)
    bad_ctrl = [
        (i, repr(ch))
        for i, ch in enumerate(text)
        if ord(ch) < 32 and ch not in "\n\r\t"
    ]
    if bad_ctrl:
        errors.append(f"Found {len(bad_ctrl)} stray ASCII control chars (first at offset {bad_ctrl[0][0]}: {bad_ctrl[0][1]}).")

    # 4. Extract body for content checks
    body_match = re.search(r"<main\b[^>]*>(.*?)</main>", text, re.S | re.I)
    body = body_match.group(1) if body_match else text

    # Check Unicode superscript/fraction hacks in main body
    hack_match = UNICODE_MATH_HACKS.search(re.sub(r"<svg\b.*?</svg>", "", body, flags=re.S))
    if hack_match:
        errors.append(f"Found raw Unicode math hack {hack_match.group(0)!r} in main body; use KaTeX instead.")

    extractor = MathExtractor()
    extractor.feed(body)
    errors.extend(extractor.nested_tag_errors)

    if not extractor.exprs:
        errors.append("No .tex or .tex-block math expressions found.")
        return errors

    # 5. Strict ASCII/LaTeX-only check inside KaTeX
    has_exp = False
    katex_payload: list[str] = []
    for kind, expr in extractor.exprs:
        if RTL_RE.search(expr):
            errors.append(f"RTL/Persian characters inside KaTeX {kind} expression: {expr[:80]!r}")
        if "\\exp" in expr:
            has_exp = True
        katex_payload.append(("\\displaystyle " + expr) if kind == "block" else expr)

    # 6. \exp equivalence note check
    if has_exp:
        plain_body = re.sub(r"<[^>]+>", " ", body)
        has_exp_note = (
            "exp" in plain_body
            and ("e^" in plain_body or "e^{" in plain_body)
            and any(k in plain_body.lower() for k in ("همان", "برابر", "معادل", "same", "equals", "notation"))
        )
        if not has_exp_note:
            errors.append("Used \\exp in math without a clarifying note stating that exp(u) = e^u.")

    # 7. Strict Node.js KaTeX parse validation
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(katex_payload, tf, ensure_ascii=False)
        payload_path = Path(tf.name)

    node_script = (
        f"const fs = require('fs');\n"
        f"const katex = require({str(KATEX_JS)!r});\n"
        f"const exprs = JSON.parse(fs.readFileSync({str(payload_path)!r}, 'utf8'));\n"
        f"const fails = [];\n"
        f"exprs.forEach((tex, i) => {{\n"
        f"  try {{ katex.renderToString(tex, {{ displayMode: false, throwOnError: true, strict: 'error' }}); }}\n"
        f"  catch (e) {{ fails.push({{ index: i, tex, err: String(e.message || e) }}); }}\n"
        f"}});\n"
        f"if (fails.length) {{ console.log(JSON.stringify(fails, null, 2)); process.exit(2); }}\n"
        f"console.log('KaTeX strict check passed for ' + exprs.length + ' expressions.');\n"
    )
    try:
        res = subprocess.run(["node", "-e", node_script], capture_output=True, text=True)
        if res.returncode != 0:
            errors.append(f"KaTeX strict parse failures:\n{res.stdout}\n{res.stderr}".strip())
        else:
            print(res.stdout.strip())
    finally:
        payload_path.unlink(missing_ok=True)

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify generated offline study HTML.")
    parser.add_argument("html_file", help="Path to generated .html file")
    args = parser.parse_args()

    errs = verify_file(Path(args.html_file))
    if errs:
        print("VERIFICATION FAILED:", file=sys.stderr)
        for e in errs:
            print(f" - {e}", file=sys.stderr)
        sys.exit(1)
    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
