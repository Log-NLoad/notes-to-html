#!/usr/bin/env python3
"""Verify self-contained offline KaTeX HTML notes for integrity, strict LaTeX, and mobile rules."""

import argparse
from dataclasses import dataclass
import html
from html.entities import html5 as HTML5_ENTITIES
import json
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
KATEX_JS = SKILL_DIR / "assets" / "katex.min.js"

RTL_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
UNICODE_MATH_HACKS = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞]")
SVG_COLOR_ATTRS = ("fill", "stroke", "stop-color", "color")
SVG_ALLOWED_COLOR_RE = re.compile(
    r"^(?:none|transparent|currentcolor|inherit|var\(\s*--[a-zA-Z0-9_-]+\s*\)|url\(\s*#[^)]+\s*\))$",
    re.I,
)
SVG_VIEWBOX_RE = re.compile(r"^\s*[+-]?\d+(?:\.\d+)?(?:[\s,]+[+-]?\d+(?:\.\d+)?){3}\s*$")
NAMED_ENTITY_RE = re.compile(r"&([a-zA-Z][a-zA-Z0-9]+);")
XML_BUILTIN_ENTITIES = frozenset({"amp", "lt", "gt", "quot", "apos"})
EXTERNAL_URL_RE = re.compile(r"^(?:https?:)?//", re.I)
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
CSS_EXTERNAL_URL_RE = re.compile(
    r"""(?:@import(?:\s+|(?=["']))(?:url\(\s*)?["']?\s*|url\(\s*["']?\s*)((?:https?:)?//[^"')\s;]+)""",
    re.I,
)
NON_LOADING_LINK_RELS = frozenset(
    {"canonical", "alternate", "license", "author", "help", "prev", "next", "bookmark", "tag", "external"}
)
EXTERNAL_RESOURCE_ATTRS: dict[str, tuple[str, ...]] = {
    "img": ("src",),
    "iframe": ("src",),
    "audio": ("src",),
    "video": ("src", "poster"),
    "source": ("src",),
    "embed": ("src",),
    "object": ("data",),
    "track": ("src",),
}
SRCSET_TAGS = frozenset({"img", "source"})


@dataclass(frozen=True)
class VerificationReport:
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def passed(self, strict: bool = False) -> bool:
        if self.errors:
            return False
        if strict and self.warnings:
            return False
        return True


@dataclass(frozen=True)
class SvgTextBox:
    label: str
    anchor_x: float
    baseline_y: float
    font_size: float
    x0: float
    y0: float
    x1: float
    y1: float
    anchor: str
    direction: str
    skip_geom: bool


@dataclass(frozen=True)
class SvgLine:
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(frozen=True)
class SvgRect:
    x: float
    y: float
    w: float
    h: float


EXP_TOKEN_RE = re.compile(r"(?:\\exp\b|\bexp\b)", re.I)
E_POWER_RE = re.compile(r"\be\^")
EXP_PROXIMITY_CHARS = 160


def _has_nearby_exp_note(body: str) -> bool:
    """Return True when exp and e^ / e^{ appear near each other in visible content."""
    cleaned = re.sub(r"<(script|style|svg|template)\b[^>]*>.*?</\1>", " ", body, flags=re.S | re.I)
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cleaned))
    exp_positions = [m.start() for m in EXP_TOKEN_RE.finditer(plain)]
    if not exp_positions:
        return False
    e_positions = [m.start() for m in E_POWER_RE.finditer(plain)]
    return any(abs(a - b) <= EXP_PROXIMITY_CHARS for a in exp_positions for b in e_positions)


def _is_external_url(url: str) -> bool:
    return bool(EXTERNAL_URL_RE.match(url.strip()))


def _find_external_css_urls(css: str) -> list[str]:
    stripped = CSS_COMMENT_RE.sub(" ", css)
    return [m.group(1) for m in CSS_EXTERNAL_URL_RE.finditer(stripped)]


class ExternalResourceScanner(HTMLParser):
    """Detect auto-loaded external network resources in HTML tags and CSS."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.errors: list[str] = []
        self._in_style = False
        self._style_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        inline_style = attr_map.get("style", "")
        if inline_style:
            for url in _find_external_css_urls(inline_style):
                self.errors.append(f"Found external CSS resource URL in <{tag} style>: {url!r}.")

        if tag == "style":
            self._in_style = True
            self._style_buf = []
            return

        if tag == "script":
            src = attr_map.get("src", "")
            if _is_external_url(src):
                self.errors.append(f"Found external <script src={src!r}> dependency.")
            return

        if tag == "link":
            href = attr_map.get("href", "")
            rels = {r.lower() for r in attr_map.get("rel", "").split() if r}
            if _is_external_url(href) and not (rels and rels <= NON_LOADING_LINK_RELS):
                self.errors.append(f"Found external resource <link href={href!r}> dependency.")
            return

        for attr_name in EXTERNAL_RESOURCE_ATTRS.get(tag, ()):
            val = attr_map.get(attr_name, "")
            if _is_external_url(val):
                self.errors.append(f"Found external <{tag} {attr_name}={val!r}> dependency.")

        if tag in SRCSET_TAGS:
            srcset = attr_map.get("srcset", "")
            if srcset:
                for cand in re.findall(r"(?:^|,)\s*([^,\s]+)", srcset):
                    if _is_external_url(cand):
                        self.errors.append(f"Found external <{tag} srcset> URL {cand!r}.")

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style" and self._in_style:
            css = "".join(self._style_buf)
            for url in _find_external_css_urls(css):
                self.errors.append(f"Found external CSS resource URL in <style>: {url!r}.")
            self._in_style = False
            self._style_buf = []


SKIP_PROSE_TAGS = frozenset({"svg", "script", "style", "code", "pre", "template"})


class ProseUnicodeScanner(HTMLParser):
    """Collect Unicode superscript/fraction math hacks from prose text nodes only."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.matches: list[str] = []
        self._skip_tag_stack: list[str] = []
        self._math_tag: str | None = None
        self._math_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in SKIP_PROSE_TAGS:
            self._skip_tag_stack.append(tag)
            return
        if self._skip_tag_stack:
            return
        if self._math_depth > 0:
            if tag == self._math_tag:
                self._math_depth += 1
            return
        attr_dict = {k.lower(): (v or "") for k, v in attrs}
        classes = attr_dict.get("class", "").split()
        if "tex" in classes or "tex-block" in classes:
            self._math_tag = tag
            self._math_depth = 1

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self._skip_tag_stack:
            idx = len(self._skip_tag_stack) - 1 - self._skip_tag_stack[::-1].index(tag)
            del self._skip_tag_stack[idx:]
            return
        if self._skip_tag_stack:
            return
        if self._math_depth > 0 and tag == self._math_tag:
            self._math_depth -= 1
            if self._math_depth == 0:
                self._math_tag = None

    def handle_data(self, data: str) -> None:
        if not self._skip_tag_stack and self._math_depth == 0:
            self.matches.extend(UNICODE_MATH_HACKS.findall(data))


class MathExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.depth = 0
        self.current_kind: str | None = None
        self.buf: list[str] = []
        self.exprs: list[tuple[str, str]] = []
        self.nested_tag_errors: list[str] = []
        self.in_style_or_script = False
        self._template_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in ("style", "script"):
            self.in_style_or_script = True
        if self.in_style_or_script:
            return
        if self._template_depth > 0:
            if tag == "template":
                self._template_depth += 1
            return
        if self.depth > 0:
            self.depth += 1
            self.nested_tag_errors.append(
                f"Unescaped '<' or nested <{tag}> inside math span near: {''.join(self.buf)[:60]!r}"
            )
            return
        if tag == "template":
            self._template_depth += 1
            return
        attr_dict = {k.lower(): (v or "") for k, v in attrs}
        classes = attr_dict.get("class", "").split()
        if "tex-block" in classes or "tex" in classes:
            self.depth = 1
            self.current_kind = "block" if "tex-block" in classes else "inline"
            self.buf = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("style", "script"):
            self.in_style_or_script = False
            return
        if tag == "template" and self._template_depth > 0:
            self._template_depth -= 1
            return
        if self._template_depth > 0:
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


def _normalize_svg_html_entities(raw: str) -> str:
    """Convert HTML5 named entities (e.g. &nbsp;, &times;, &deg;) to XML numeric refs."""
    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name in XML_BUILTIN_ENTITIES:
            return match.group(0)
        resolved = HTML5_ENTITIES.get(f"{name};")
        if resolved is None:
            return match.group(0)
        return "".join(f"&#{ord(ch)};" for ch in resolved)

    return NAMED_ENTITY_RE.sub(_replace, raw)


def _text_x_bounds(anchor_x: float, width: float, anchor: str, direction: str) -> tuple[float, float]:
    """Compute horizontal [x0, x1] bounds accounting for text-anchor and RTL mirroring."""
    if anchor == "middle":
        return anchor_x - width / 2, anchor_x + width / 2
    extends_left = (anchor == "start") if direction == "rtl" else (anchor == "end")
    if extends_left:
        return anchor_x - width, anchor_x
    return anchor_x, anchor_x + width


def _parse_style_dict(style_str: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for decl in style_str.split(";"):
        if ":" in decl:
            k, v = decl.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def _parse_float(val: str | None, default: float = 0.0) -> float:
    if not val:
        return default
    m = re.search(r"-?\d+(?:\.\d+)?", val)
    return float(m.group(0)) if m else default


def _parse_translate(transform: str) -> tuple[float, float, bool]:
    """Return (dx, dy, has_non_translate_transform) for an SVG transform attribute."""
    if not transform:
        return 0.0, 0.0, False
    has_non_translate = bool(re.search(r"\b(?:rotate|scale|skewX|skewY|matrix)\s*\(", transform, re.I))
    dx = dy = 0.0
    for m in re.finditer(r"\btranslate\s*\(\s*([^)]+)\)", transform, re.I):
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", m.group(1))]
        if nums:
            dx += nums[0]
            if len(nums) > 1:
                dy += nums[1]
    return dx, dy, has_non_translate


def _seg_intersects_box(
    x1: float, y1: float, x2: float, y2: float, bx0: float, by0: float, bx1: float, by1: float
) -> bool:
    """Liang-Barsky segment vs. axis-aligned bounding box intersection."""
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - bx0), (dx, bx1 - x1), (-dy, y1 - by0), (dy, by1 - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1


def _extract_svg_elements(
    el: ET.Element,
    tx: float,
    ty: float,
    inherited_fs: float,
    has_non_translate_transform: bool,
    texts: list[SvgTextBox],
    lines: list[SvgLine],
    rects: list[SvgRect],
) -> None:
    """Collect SVG <text>, <line>, and filled <rect> geometry in viewBox space."""
    dx, dy, local_non_translate = _parse_translate(el.attrib.get("transform", ""))
    cur_tx, cur_ty = tx + dx, ty + dy
    cur_non_translate = has_non_translate_transform or local_non_translate
    style_map = _parse_style_dict(el.attrib.get("style", ""))
    fs_raw = style_map.get("font-size") or el.attrib.get("font-size")
    cur_fs = _parse_float(fs_raw, inherited_fs) if fs_raw else inherited_fs

    tag = el.tag.split("}")[-1].lower()
    if tag == "defs":
        return

    if tag == "line" and not cur_non_translate:
        lines.append(
            SvgLine(
                x1=_parse_float(el.attrib.get("x1")) + cur_tx,
                y1=_parse_float(el.attrib.get("y1")) + cur_ty,
                x2=_parse_float(el.attrib.get("x2")) + cur_tx,
                y2=_parse_float(el.attrib.get("y2")) + cur_ty,
            )
        )
        return

    if tag == "rect" and not cur_non_translate:
        fill = (style_map.get("fill") or el.attrib.get("fill") or "").strip().lower()
        rw = _parse_float(el.attrib.get("width"))
        rh = _parse_float(el.attrib.get("height"))
        if rw > 0 and rh > 0 and fill not in ("", "none", "transparent"):
            rects.append(
                SvgRect(
                    x=_parse_float(el.attrib.get("x")) + cur_tx,
                    y=_parse_float(el.attrib.get("y")) + cur_ty,
                    w=rw,
                    h=rh,
                )
            )
        return

    if tag == "text":
        base_x = _parse_float(el.attrib.get("x"), 0.0) + cur_tx
        base_y = _parse_float(el.attrib.get("y"), 0.0) + cur_ty
        anchor = (style_map.get("text-anchor") or el.attrib.get("text-anchor") or "start").strip().lower()
        direction = (style_map.get("direction") or el.attrib.get("direction") or "").strip().lower()

        tspans = [c for c in el if c.tag.split("}")[-1].lower() == "tspan"]
        if tspans and not (el.text or "").strip():
            run_y = base_y
            for sp in tspans:
                label = "".join(sp.itertext()).strip()
                if not label:
                    continue
                sp_style = _parse_style_dict(sp.attrib.get("style", ""))
                sp_fs = _parse_float(sp_style.get("font-size") or sp.attrib.get("font-size"), cur_fs)
                sx = _parse_float(sp.attrib.get("x"), base_x - cur_tx) + cur_tx if "x" in sp.attrib else base_x
                if "y" in sp.attrib:
                    run_y = _parse_float(sp.attrib.get("y"), 0.0) + cur_ty
                elif "dy" in sp.attrib:
                    dy_raw = sp.attrib["dy"].strip()
                    run_y += _parse_float(dy_raw, 0.0) * (sp_fs if dy_raw.endswith("em") else 1.0)
                sp_anchor = (sp_style.get("text-anchor") or sp.attrib.get("text-anchor") or anchor).strip().lower()
                sp_dir = (sp_style.get("direction") or sp.attrib.get("direction") or direction).strip().lower()
                x0, x1 = _text_x_bounds(sx, len(label) * sp_fs * 0.48, sp_anchor, sp_dir)
                texts.append(
                    SvgTextBox(
                        label=label,
                        anchor_x=sx,
                        baseline_y=run_y,
                        font_size=sp_fs,
                        x0=x0,
                        y0=run_y - sp_fs * 0.80,
                        x1=x1,
                        y1=run_y + sp_fs * 0.15,
                        anchor=sp_anchor,
                        direction=sp_dir,
                        skip_geom=cur_non_translate,
                    )
                )
        else:
            label = "".join(el.itertext()).strip()
            if label:
                x0, x1 = _text_x_bounds(base_x, len(label) * cur_fs * 0.48, anchor, direction)
                texts.append(
                    SvgTextBox(
                        label=label,
                        anchor_x=base_x,
                        baseline_y=base_y,
                        font_size=cur_fs,
                        x0=x0,
                        y0=base_y - cur_fs * 0.80,
                        x1=x1,
                        y1=base_y + cur_fs * 0.15,
                        anchor=anchor,
                        direction=direction,
                        skip_geom=cur_non_translate,
                    )
                )
        return

    for child in el:
        _extract_svg_elements(child, cur_tx, cur_ty, cur_fs, cur_non_translate, texts, lines, rects)


def verify_svgs(body: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    svgs = re.findall(r"<svg\b.*?</svg>", body, re.S | re.I)
    for idx, raw in enumerate(svgs, 1):
        sanitized = _normalize_svg_html_entities(raw)
        try:
            root = ET.fromstring(sanitized)
        except ET.ParseError as exc:
            errors.append(f"SVG #{idx}: malformed XML ({exc}).")
            continue

        vb_raw = root.attrib.get("viewBox", "")
        vb_nums = (
            [float(n) for n in re.findall(r"[+-]?\d+(?:\.\d+)?", vb_raw)]
            if SVG_VIEWBOX_RE.match(vb_raw)
            else []
        )
        if len(vb_nums) != 4 or vb_nums[2] <= 0 or vb_nums[3] <= 0:
            errors.append(f"SVG #{idx}: missing or invalid viewBox={vb_raw!r} (expected 'x y width height').")
            continue
        vx, vy, vw, vh = vb_nums

        bad_colors: list[str] = []
        for el in root.iter():
            tag = el.tag.split("}")[-1].lower()
            style_map = _parse_style_dict(el.attrib.get("style", ""))
            for prop in SVG_COLOR_ATTRS:
                for val in (el.attrib.get(prop, "").strip(), style_map.get(prop, "").strip()):
                    if val and not SVG_ALLOWED_COLOR_RE.match(val):
                        bad_colors.append(f"<{tag} {prop}={val!r}>")
        if bad_colors:
            sample = ", ".join(bad_colors[:4])
            extra = f" (+{len(bad_colors) - 4} more)" if len(bad_colors) > 4 else ""
            warnings.append(
                f"SVG #{idx}: hardcoded color(s) {sample}{extra}; "
                "use currentColor or theme CSS vars (var(--primary), var(--accent), var(--warn), "
                "var(--danger), var(--purple), var(--muted), var(--surface-2), var(--border))."
            )

        text_boxes: list[SvgTextBox] = []
        lines: list[SvgLine] = []
        rects: list[SvgRect] = []
        _extract_svg_elements(root, 0.0, 0.0, 14.0, False, text_boxes, lines, rects)

        for tb in text_boxes:
            if RTL_RE.search(tb.label) and tb.direction == "ltr":
                warnings.append(
                    f'SVG #{idx}: RTL/Persian text {tb.label!r} uses direction="ltr"; use direction="rtl" instead.'
                )

        geom_texts = [tb for tb in text_boxes if not tb.skip_geom]
        for i, a in enumerate(geom_texts):
            for b in geom_texts[i + 1 :]:
                if a.x0 < b.x1 and b.x0 < a.x1 and a.y0 < b.y1 and b.y0 < a.y1:
                    warnings.append(f"SVG #{idx}: overlapping text labels {a.label!r} and {b.label!r}.")

        for tb in geom_texts:
            if tb.x0 < vx - 4 or tb.x1 > vx + vw + 4 or tb.y0 < vy - 4 or tb.y1 > vy + vh + 4:
                warnings.append(
                    f"SVG #{idx}: text {tb.label!r} extends outside viewBox ({vx:g} {vy:g} {vw:g} {vh:g})."
                )

            mx = min(3.0, (tb.x1 - tb.x0) * 0.25)
            my = min(2.5, (tb.y1 - tb.y0) * 0.25)
            for ln in lines:
                if _seg_intersects_box(ln.x1, ln.y1, ln.x2, ln.y2, tb.x0 + mx, tb.y0 + my, tb.x1 - mx, tb.y1 - my):
                    warnings.append(
                        f"SVG #{idx}: text {tb.label!r} collides with line ({ln.x1:g},{ln.y1:g})-({ln.x2:g},{ln.y2:g})."
                    )
                    break

            cy = (tb.y0 + tb.y1) / 2
            containing = [r for r in rects if r.x <= tb.anchor_x <= r.x + r.w and r.y <= cy <= r.y + r.h]
            if containing:
                rect = min(containing, key=lambda r: r.w * r.h)
                rx0, rx1 = _text_x_bounds(tb.anchor_x, len(tb.label) * tb.font_size * 0.52, tb.anchor, tb.direction)
                if rx0 < rect.x - 4 or rx1 > rect.x + rect.w + 4 or tb.y0 < rect.y - 2 or tb.y1 > rect.y + rect.h + 2:
                    warnings.append(
                        f"SVG #{idx}: text {tb.label!r} overflows containing <rect> "
                        f"(x={rect.x:g}..{rect.x + rect.w:g}, y={rect.y:g}..{rect.y + rect.h:g})."
                    )
    return errors, warnings


def verify_file(path: Path) -> VerificationReport:
    errors: list[str] = []
    warnings: list[str] = []
    text = path.read_text(encoding="utf-8")

    # 1. Self-containment & bundled fonts
    if "data:font/woff2;base64," not in text:
        errors.append("Missing embedded Base64 WOFF2 fonts.")
    if 'font-family: "Vazirmatn"' not in text and "font-family:'Vazirmatn'" not in text:
        errors.append("Missing embedded Vazirmatn @font-face rule.")
    if "url(fonts/" in text or 'url("fonts/' in text:
        errors.append("Found unresolved relative KaTeX font URL (url(fonts/...)).")
    ext_scanner = ExternalResourceScanner()
    ext_scanner.feed(text)
    ext_scanner.close()
    errors.extend(ext_scanner.errors)

    # 2. Stray ASCII control characters (e.g. \f or \t from unescaped LaTeX in Python strings)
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

    # Check Unicode superscript/fraction hacks in prose text nodes (Advisory Lint)
    unicode_scanner = ProseUnicodeScanner()
    unicode_scanner.feed(body)
    unicode_scanner.close()
    if unicode_scanner.matches:
        unique = list(dict.fromkeys(unicode_scanner.matches))
        sample = ", ".join(repr(ch) for ch in unique[:4])
        extra = f" (+{len(unique) - 4} more kinds)" if len(unique) > 4 else ""
        warnings.append(
            f"Found {len(unicode_scanner.matches)} raw Unicode math character(s) in prose ({sample}{extra}); "
            "prefer KaTeX .tex markup."
        )

    # Check inline SVGs for viewBox, theme colors, and layout readability
    svg_errors, svg_warnings = verify_svgs(body)
    errors.extend(svg_errors)
    warnings.extend(svg_warnings)

    extractor = MathExtractor()
    extractor.feed(body)
    extractor.close()
    errors.extend(extractor.nested_tag_errors)

    if not extractor.exprs:
        warnings.append("No .tex or .tex-block math expressions found (skipping KaTeX check).")
        return VerificationReport(errors=tuple(errors), warnings=tuple(warnings))

    # 5. Strict ASCII/LaTeX-only check inside KaTeX
    has_exp = False
    katex_payload: list[str] = []
    for kind, expr in extractor.exprs:
        if "\\exp" in expr:
            has_exp = True
        if RTL_RE.search(expr):
            errors.append(f"RTL/Persian characters inside KaTeX {kind} expression: {expr[:80]!r}")
            continue
        katex_payload.append(("\\displaystyle " + expr) if kind == "block" else expr)

    # 6. \exp equivalence note check (Advisory Lint)
    if has_exp and not _has_nearby_exp_note(body):
        warnings.append("Used \\exp in math without a clarifying note stating that exp(u) = e^u.")

    # 7. Node.js KaTeX parse validation (syntax errors block; strict notices warn)
    if katex_payload:
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
            json.dump(katex_payload, tf, ensure_ascii=False)
            payload_path = Path(tf.name)

        node_script = (
            f"const fs = require('fs');\n"
            f"const katex = require({str(KATEX_JS)!r});\n"
            f"const exprs = JSON.parse(fs.readFileSync({str(payload_path)!r}, 'utf8'));\n"
            f"const fails = [];\n"
            f"const warns = [];\n"
            f"exprs.forEach((tex, i) => {{\n"
            f"  const notices = [];\n"
            f"  try {{\n"
            f"    katex.renderToString(tex, {{\n"
            f"      displayMode: false,\n"
            f"      throwOnError: true,\n"
            f"      strict: (code, msg) => {{ notices.push({{ code, msg }}); return 'ignore'; }},\n"
            f"    }});\n"
            f"    if (notices.length) {{ warns.push({{ index: i, tex, notices }}); }}\n"
            f"  }} catch (e) {{\n"
            f"    fails.push({{ index: i, tex, err: String(e.message || e) }});\n"
            f"  }}\n"
            f"}});\n"
            f"console.log(JSON.stringify({{ fails, warns }}));\n"
        )
        try:
            res = subprocess.run(["node", "-e", node_script], capture_output=True, text=True)
            if res.returncode != 0:
                errors.append(f"KaTeX validation subprocess failed:\n{res.stdout}\n{res.stderr}".strip())
            else:
                result = json.loads(res.stdout)
                if result["fails"]:
                    errors.append(
                        f"KaTeX parse failures:\n{json.dumps(result['fails'], indent=2, ensure_ascii=False)}"
                    )
                for item in result["warns"]:
                    notices = item["notices"]
                    codes = ", ".join(dict.fromkeys(n["code"] for n in notices))
                    first_msg = notices[0]["msg"]
                    extra = f" (+{len(notices) - 1} more)" if len(notices) > 1 else ""
                    warnings.append(
                        f"KaTeX strict notice(s) [{codes}] in {item['tex'][:80]!r}: {first_msg}{extra}"
                    )
        finally:
            payload_path.unlink(missing_ok=True)

    return VerificationReport(errors=tuple(errors), warnings=tuple(warnings))


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify generated offline study HTML.")
    parser.add_argument("html_file", help="Path to generated .html file")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Promote advisory lint warnings to blocking verification failures.",
    )
    args = parser.parse_args()

    report = verify_file(Path(args.html_file))
    if report.errors:
        print("VERIFICATION FAILED:", file=sys.stderr)
        for e in report.errors:
            print(f" - {e}", file=sys.stderr)
    if report.warnings:
        print("ADVISORY WARNINGS:", file=sys.stderr)
        for w in report.warnings:
            print(f" - {w}", file=sys.stderr)

    if not report.passed(strict=args.strict):
        if not report.errors:
            print("VERIFICATION FAILED (strict mode).", file=sys.stderr)
        sys.exit(1)

    if report.warnings:
        print(f"PASSED WITH WARNINGS ({len(report.warnings)}).")
        return

    print("ALL CHECKS PASSED.")


if __name__ == "__main__":
    main()
