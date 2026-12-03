#!/usr/bin/env python3
"""Verify self-contained offline KaTeX HTML notes for integrity, strict LaTeX, and mobile rules."""

import argparse
import colorsys
from collections.abc import Sequence
from dataclasses import dataclass
import html
from html.entities import html5 as HTML5_ENTITIES
import json
import math
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

try:
    from prose_companion import add_prose_check_args, run_prose_check
except ImportError:  # pragma: no cover
    from scripts.prose_companion import add_prose_check_args, run_prose_check

SKILL_DIR = Path(__file__).resolve().parent.parent
KATEX_JS = SKILL_DIR / "assets" / "katex.min.js"

RTL_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
UNICODE_MATH_HACKS = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞]")
SVG_COLOR_ATTRS = ("fill", "stroke", "stop-color", "color")
SVG_URL_REF_ATTRS = (
    "marker-start",
    "marker-mid",
    "marker-end",
    "fill",
    "stroke",
    "clip-path",
    "mask",
    "filter",
)
SVG_URL_REF_RE = re.compile(r"""url\(\s*["']?#([^"')\s]+)["']?\s*\)""", re.I)
SVG_HREF_REF_TAGS = frozenset({"use", "textpath", "mpath"})
CSS_CLASS_SELECTOR_RE = re.compile(r"\.([A-Za-z_-][A-Za-z0-9_-]*)")
MARK_QUIZ_CALL_RE = re.compile(r"\bmarkQuizItem\s*\(")
MARK_QUIZ_REVIEW_RE = re.compile(r"""\bmarkQuizItem\s*\([^)]*,\s*['"]review['"]\s*\)""")
SVG_THEME_SAFE_KEYWORDS = frozenset(
    {"none", "transparent", "currentcolor", "inherit", "context-fill", "context-stroke"}
)
SVG_THEME_SAFE_FUNC_RE = re.compile(r"^(?:var|url|color-mix|light-dark)\s*\(.*\)$", re.I | re.S)
SVG_HEX_COLOR_RE = re.compile(r"^#([0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$", re.I)
SVG_RGB_FUNC_RE = re.compile(r"^rgba?\(\s*([^)]+)\s*\)$", re.I)
SVG_HSL_FUNC_RE = re.compile(r"^hsla?\(\s*([^)]+)\s*\)$", re.I)
SVG_NAMED_EXTREME_RGB: dict[str, tuple[int, int, int]] = {
    "black": (0, 0, 0),
    "navy": (0, 0, 128),
    "darkblue": (0, 0, 139),
    "midnightblue": (25, 25, 112),
    "indigo": (75, 0, 130),
    "white": (255, 255, 255),
    "snow": (255, 250, 250),
    "ivory": (255, 255, 240),
    "ghostwhite": (248, 248, 255),
    "whitesmoke": (245, 245, 245),
    "floralwhite": (255, 250, 240),
    "mintcream": (245, 255, 250),
    "azure": (240, 255, 255),
    "aliceblue": (240, 248, 255),
    "honeydew": (240, 255, 240),
    "seashell": (255, 245, 238),
    "oldlace": (253, 245, 230),
    "linen": (250, 240, 230),
    "lavenderblush": (255, 240, 245),
    "beige": (245, 245, 220),
    "cornsilk": (255, 248, 220),
    "lavender": (230, 230, 250),
    "mistyrose": (255, 228, 225),
    "lightyellow": (255, 255, 224),
    "lightcyan": (224, 255, 255),
}
_SVG_NUM = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
SVG_VIEWBOX_RE = re.compile(rf"^\s*{_SVG_NUM}(?:[\s,]+{_SVG_NUM}){{3}}\s*$")
SVG_NUM_RE = re.compile(_SVG_NUM)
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


def _parse_style_dict(style_str: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for decl in style_str.split(";"):
        if ":" in decl:
            k, v = decl.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


SVG_NON_RENDERED_TAGS = frozenset(
    {"defs", "marker", "symbol", "pattern", "clippath", "title", "desc", "style", "script"}
)


def _collect_svg_external_class_warnings(root: ET.Element, idx: int, out: list[str]) -> None:
    """Warn when elements inside an <svg> use CSS classes not defined in that <svg>'s own <style>."""
    local_css_parts: list[str] = []
    for el in root.iter():
        if el.tag.split("}")[-1].lower() == "style":
            local_css_parts.append("".join(el.itertext()))
    local_css = CSS_COMMENT_RE.sub(" ", "\n".join(local_css_parts))
    # Keep only selector portions (outside {...} declaration bodies)
    selectors_only = re.sub(r"\{[^{}]*\}", " ", local_css)
    local_classes = set(CSS_CLASS_SELECTOR_RE.findall(selectors_only))

    missing: list[str] = []
    seen: set[str] = set()
    for el in root.iter():
        if el is root:
            continue
        cls_attr = el.attrib.get("class", "")
        if not cls_attr:
            continue
        for tok in cls_attr.split():
            if tok and tok not in local_classes and tok not in seen:
                seen.add(tok)
                missing.append(tok)
    if missing:
        sample = ", ".join(f".{c}" for c in missing[:4])
        extra = f" (+{len(missing) - 4} more)" if len(missing) > 4 else ""
        out.append(
            f"SVG #{idx}: uses class(es) {sample}{extra} not defined in this <svg>'s own <style>; "
            "use SVG presentation attributes or a local <svg><style> so extracted SVGs stay self-contained."
        )


def _collect_svg_multi_subpath_marker_warnings(
    el: ET.Element,
    idx: int,
    inherited_start: bool,
    inherited_end: bool,
    out: list[str],
) -> None:
    """Warn when a multi-subpath <path> uses marker-start or marker-end (only first/last subpath renders)."""
    tag = el.tag.split("}")[-1].lower()
    if tag in SVG_NON_RENDERED_TAGS:
        return
    style_map = _parse_style_dict(el.attrib.get("style", ""))

    def _effective_marker(prop: str, inherited: bool) -> bool:
        val = (style_map.get(prop) or el.attrib.get(prop) or "").strip().lower()
        if not val or val == "inherit":
            return inherited
        return val != "none"

    has_start = _effective_marker("marker-start", inherited_start)
    has_end = _effective_marker("marker-end", inherited_end)

    if tag == "path" and (has_start or has_end):
        d = el.attrib.get("d", "")
        if len(re.findall(r"[Mm]", d)) > 1:
            which = "/".join(
                name
                for name, active in (("marker-start", has_start), ("marker-end", has_end))
                if active
            )
            out.append(
                f"SVG #{idx}: multi-subpath <path> uses {which} ({d[:60]!r}); "
                "split each arrow into its own <path> or <line> so every vector gets a marker."
            )

    for child in el:
        _collect_svg_multi_subpath_marker_warnings(child, idx, has_start, has_end, out)


def _collect_svg_rtl_ltr_warnings(el: ET.Element, idx: int, inherited_dir: str, in_text: bool, out: list[str]) -> None:
    """Warn on visible Persian/Arabic SVG text runs whose effective inherited direction is 'ltr'."""
    tag = el.tag.split("}")[-1].lower()
    if tag in SVG_NON_RENDERED_TAGS:
        return
    style_map = _parse_style_dict(el.attrib.get("style", ""))
    display = (style_map.get("display") or el.attrib.get("display") or "").strip().lower()
    if display == "none":
        return

    local_dir = (style_map.get("direction") or el.attrib.get("direction") or "").strip().lower()
    cur_dir = local_dir if local_dir in ("ltr", "rtl") else inherited_dir
    cur_in_text = in_text or tag in ("text", "tspan", "textpath")

    def _check_run(raw_text: str | None) -> None:
        if cur_in_text and cur_dir == "ltr":
            chunk = (raw_text or "").strip()
            if chunk and RTL_RE.search(chunk):
                out.append(
                    f'SVG #{idx}: RTL/Persian text {chunk!r} uses direction="ltr"; use direction="rtl" instead.'
                )

    _check_run(el.text)
    for child in el:
        _collect_svg_rtl_ltr_warnings(child, idx, cur_dir, cur_in_text, out)
        _check_run(child.tail)


def _parse_alpha_token(token: str) -> float | None:
    tok = token.strip()
    try:
        if tok.endswith("%"):
            return max(0.0, min(1.0, float(tok[:-1]) / 100.0))
        return max(0.0, min(1.0, float(tok)))
    except ValueError:
        return None


def _split_color_func_args(raw_args: str) -> tuple[list[str], float] | None:
    parts = [p for p in re.split(r"[\s,/]+", raw_args.strip()) if p]
    if len(parts) not in (3, 4):
        return None
    alpha = _parse_alpha_token(parts[3]) if len(parts) == 4 else 1.0
    if alpha is None:
        return None
    return parts[:3], alpha


def _parse_static_color_rgba(val: str) -> tuple[float, float, float, float] | None:
    """Parse hex, rgb()/rgba(), hsl()/hsla(), or extreme CSS named color into (r, g, b, alpha)."""
    low = val.strip().lower()
    if low in SVG_NAMED_EXTREME_RGB:
        r, g, b = SVG_NAMED_EXTREME_RGB[low]
        return float(r), float(g), float(b), 1.0

    m_hex = SVG_HEX_COLOR_RE.match(low)
    if m_hex:
        h = m_hex.group(1)
        if len(h) in (3, 4):
            r = int(h[0] * 2, 16)
            g = int(h[1] * 2, 16)
            b = int(h[2] * 2, 16)
            a = int(h[3] * 2, 16) / 255.0 if len(h) == 4 else 1.0
        else:
            r = int(h[0:2], 16)
            g = int(h[2:4], 16)
            b = int(h[4:6], 16)
            a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return float(r), float(g), float(b), a

    m_rgb = SVG_RGB_FUNC_RE.match(low)
    if m_rgb:
        parsed = _split_color_func_args(m_rgb.group(1))
        if parsed is None:
            return None
        comps, alpha = parsed
        chans: list[float] = []
        for p in comps:
            try:
                v = float(p[:-1]) * 2.55 if p.endswith("%") else float(p)
            except ValueError:
                return None
            chans.append(max(0.0, min(255.0, v)))
        return chans[0], chans[1], chans[2], alpha

    m_hsl = SVG_HSL_FUNC_RE.match(low)
    if m_hsl:
        parsed = _split_color_func_args(m_hsl.group(1))
        if parsed is None:
            return None
        (h_raw, s_raw, l_raw), alpha = parsed
        if not (s_raw.endswith("%") and l_raw.endswith("%")):
            return None
        try:
            if h_raw.endswith("turn"):
                hue = float(h_raw[:-4]) % 1.0
            elif h_raw.endswith("rad"):
                hue = (float(h_raw[:-3]) / (2.0 * math.pi)) % 1.0
            elif h_raw.endswith("grad"):
                hue = (float(h_raw[:-4]) / 400.0) % 1.0
            else:
                hue = (float(h_raw.removesuffix("deg")) / 360.0) % 1.0
            sat = max(0.0, min(1.0, float(s_raw[:-1]) / 100.0))
            light = max(0.0, min(1.0, float(l_raw[:-1]) / 100.0))
        except ValueError:
            return None
        rf, gf, bf = colorsys.hls_to_rgb(hue, light, sat)
        return rf * 255.0, gf * 255.0, bf * 255.0, alpha

    return None


def _is_dark_mode_contrast_trap(val: str) -> bool:
    """Return True for static near-black or low-chroma near-white colors that lose contrast across themes."""
    low = val.strip().lower()
    if not low or low in SVG_THEME_SAFE_KEYWORDS or SVG_THEME_SAFE_FUNC_RE.match(low):
        return False
    rgba = _parse_static_color_rgba(low)
    if rgba is None:
        return False
    r, g, b, alpha = rgba
    if alpha < 0.25:
        return False

    def _linear(ch: float) -> float:
        c = ch / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    lum = 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)
    return lum <= 0.04 or (lum >= 0.85 and min(r, g, b) >= 220.0)


def _is_valid_viewbox(vb_raw: str) -> bool:
    """Return True for a valid finite SVG viewBox with positive width and height."""
    if not SVG_VIEWBOX_RE.match(vb_raw):
        return False
    nums = [float(n) for n in SVG_NUM_RE.findall(vb_raw)]
    return len(nums) == 4 and all(math.isfinite(n) for n in nums) and nums[2] > 0 and nums[3] > 0


class SvgExtractor(HTMLParser):
    """Extract top-level inline <svg> slices while skipping script, style, template, and comments."""

    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=False)
        self._source = source
        self._line_starts = [0]
        for i, ch in enumerate(source):
            if ch == "\n":
                self._line_starts.append(i + 1)
        self._in_raw_tag: str | None = None
        self._template_depth = 0
        self._svg_depth = 0
        self._svg_start: int | None = None
        self.svgs: list[str] = []
        self.unclosed_svgs = 0

    def _offset(self) -> int:
        line, col = self.getpos()
        return self._line_starts[line - 1] + col

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self._in_raw_tag is not None:
            return
        if self._svg_depth == 0:
            if tag in ("script", "style"):
                self._in_raw_tag = tag
                return
            if tag == "template":
                self._template_depth += 1
                return
            if self._template_depth > 0:
                return
            if tag == "svg":
                self._svg_depth = 1
                self._svg_start = self._offset()
            return
        if tag == "svg":
            self._svg_depth += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self._in_raw_tag is not None or self._template_depth > 0:
            return
        if tag == "svg" and self._svg_depth == 0:
            raw_tag = self.get_starttag_text()
            if raw_tag:
                self.svgs.append(raw_tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._in_raw_tag is not None:
            if tag == self._in_raw_tag:
                self._in_raw_tag = None
            return
        if self._svg_depth == 0:
            if tag == "template" and self._template_depth > 0:
                self._template_depth -= 1
            return
        if tag == "svg":
            self._svg_depth -= 1
            if self._svg_depth == 0 and self._svg_start is not None:
                end_pos = self._offset()
                gt = self._source.find(">", end_pos)
                end_idx = (gt + 1) if gt != -1 else len(self._source)
                self.svgs.append(self._source[self._svg_start:end_idx])
                self._svg_start = None

    def close(self) -> None:
        super().close()
        if self._svg_depth > 0:
            self.unclosed_svgs += 1
            self._svg_depth = 0
            self._svg_start = None


def _collect_svg_ids_and_refs(root: ET.Element) -> tuple[set[str], list[str]]:
    """Return (local_ids, ordered_unique_referenced_ids) for one parsed SVG element tree."""
    local_ids: set[str] = set()
    ref_ids: list[str] = []
    seen_refs: set[str] = set()

    def _add_ref(ref_id: str) -> None:
        cleaned = ref_id.strip()
        if cleaned and cleaned not in seen_refs:
            seen_refs.add(cleaned)
            ref_ids.append(cleaned)

    for el in root.iter():
        el_id = el.attrib.get("id", "").strip()
        if el_id:
            local_ids.add(el_id)
        tag = el.tag.split("}")[-1].lower()
        for prop in SVG_URL_REF_ATTRS:
            val = el.attrib.get(prop, "")
            if val:
                for m in SVG_URL_REF_RE.finditer(val):
                    _add_ref(m.group(1))
        style_val = el.attrib.get("style", "")
        if style_val:
            for m in SVG_URL_REF_RE.finditer(style_val):
                _add_ref(m.group(1))
        if tag == "style":
            css_text = CSS_COMMENT_RE.sub(" ", "".join(el.itertext()))
            for m in SVG_URL_REF_RE.finditer(css_text):
                _add_ref(m.group(1))
        if tag in SVG_HREF_REF_TAGS:
            for k, v in el.attrib.items():
                attr_local = k.split("}")[-1].lower()
                if attr_local == "href" and v and v.strip().startswith("#"):
                    _add_ref(v.strip()[1:])

    return local_ids, ref_ids


class ExecutableScriptExtractor(HTMLParser):
    """Extract inline executable <script> blocks (outside <template> and <svg>)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.classic_scripts: list[tuple[int, str]] = []
        self.module_scripts: list[tuple[int, str]] = []
        self._template_depth = 0
        self._svg_depth = 0
        self._capture_kind: str | None = None
        self._capture_line = 0
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if self._capture_kind is not None:
            return
        if tag_l == "template":
            self._template_depth += 1
            return
        if tag_l == "svg":
            self._svg_depth += 1
            return
        if self._template_depth > 0 or self._svg_depth > 0:
            return
        if tag_l == "script":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if attr_map.get("src", "").strip():
                return
            raw_type = attr_map.get("type", "")
            mime = raw_type.split(";", 1)[0].strip().lower()
            if mime in EXECUTABLE_SCRIPT_TYPES:
                self._capture_kind = "module" if mime == "module" else "classic"
                self._capture_line = self.getpos()[0]
                self._buf = []

    def handle_data(self, data: str) -> None:
        if self._capture_kind is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if self._capture_kind is not None:
            if tag_l == "script":
                code = "".join(self._buf)
                if code.strip():
                    target = self.module_scripts if self._capture_kind == "module" else self.classic_scripts
                    target.append((self._capture_line, code))
                self._capture_kind = None
                self._buf = []
            return
        if tag_l == "template" and self._template_depth > 0:
            self._template_depth -= 1
        elif tag_l == "svg" and self._svg_depth > 0:
            self._svg_depth -= 1


class QuizWiringScanner(HTMLParser):
    """Inspect Self-Quiz Recall Tracker controls inside <main> (skipping script/style/template)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.has_mark_quiz = False
        self.has_review_action = False
        self.has_quiz_score = False
        self.has_needs_review_filter = False
        self._in_raw_tag: str | None = None
        self._template_depth = 0

    def _visit_tag(self, attrs: list[tuple[str, str | None]]) -> None:
        for k, v in attrs:
            kl = k.lower()
            val = v or ""
            if kl == "id" and val.strip() == "quizScore":
                self.has_quiz_score = True
            elif kl == "data-qfilter" and val.strip() == "needs-review":
                self.has_needs_review_filter = True
            elif kl == "onclick":
                if MARK_QUIZ_CALL_RE.search(val):
                    self.has_mark_quiz = True
                if MARK_QUIZ_REVIEW_RE.search(val):
                    self.has_review_action = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if self._in_raw_tag is not None:
            return
        if tag_l in ("script", "style"):
            self._in_raw_tag = tag_l
            return
        if tag_l == "template":
            self._template_depth += 1
            return
        if self._template_depth > 0:
            return
        self._visit_tag(attrs)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._in_raw_tag is not None or self._template_depth > 0:
            return
        self._visit_tag(attrs)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if self._in_raw_tag is not None:
            if tag_l == self._in_raw_tag:
                self._in_raw_tag = None
            return
        if tag_l == "template" and self._template_depth > 0:
            self._template_depth -= 1


def verify_svgs(body: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    extractor = SvgExtractor(body)
    extractor.feed(body)
    extractor.close()
    svgs = extractor.svgs
    parsed_svgs: list[tuple[int, ET.Element, set[str], list[str]]] = []
    id_to_svgs: dict[str, list[int]] = {}
    all_svg_refs: set[str] = set()

    for idx, raw in enumerate(svgs, 1):
        sanitized = _normalize_svg_html_entities(raw)
        try:
            root = ET.fromstring(sanitized)
        except ET.ParseError as exc:
            errors.append(f"SVG #{idx}: malformed XML ({exc}).")
            continue

        vb_raw = root.attrib.get("viewBox", "")
        if not _is_valid_viewbox(vb_raw):
            errors.append(f"SVG #{idx}: missing or invalid viewBox={vb_raw!r} (expected 'x y width height').")
            continue

        nested_vb_bad = False
        for el in root.iter():
            if el is not root and el.tag.split("}")[-1].lower() == "svg" and "viewBox" in el.attrib:
                nested_vb = el.attrib["viewBox"]
                if not _is_valid_viewbox(nested_vb):
                    errors.append(
                        f"SVG #{idx}: nested <svg> has invalid viewBox={nested_vb!r} (expected 'x y width height')."
                    )
                    nested_vb_bad = True
        if nested_vb_bad:
            continue

        local_ids, ref_ids = _collect_svg_ids_and_refs(root)
        parsed_svgs.append((idx, root, local_ids, ref_ids))
        for local_id in local_ids:
            id_to_svgs.setdefault(local_id, []).append(idx)
        all_svg_refs.update(ref_ids)

        bad_colors: list[str] = []
        for el in root.iter():
            tag = el.tag.split("}")[-1].lower()
            style_map = _parse_style_dict(el.attrib.get("style", ""))
            for prop in SVG_COLOR_ATTRS:
                for val in (el.attrib.get(prop, "").strip(), style_map.get(prop, "").strip()):
                    if val and _is_dark_mode_contrast_trap(val):
                        bad_colors.append(f"<{tag} {prop}={val!r}>")
        if bad_colors:
            sample = ", ".join(bad_colors[:4])
            extra = f" (+{len(bad_colors) - 4} more)" if len(bad_colors) > 4 else ""
            warnings.append(
                f"SVG #{idx}: dark-mode contrast trap color(s) {sample}{extra}; "
                "prefer currentColor or theme CSS vars (see references/html-contract.md) "
                "for light/dark readability."
            )

        _collect_svg_rtl_ltr_warnings(root, idx, "", False, warnings)
        _collect_svg_multi_subpath_marker_warnings(root, idx, False, False, warnings)
        _collect_svg_external_class_warnings(root, idx, warnings)

    for idx, _root, local_ids, ref_ids in parsed_svgs:
        for ref_id in ref_ids:
            if ref_id in local_ids:
                continue
            if ref_id in id_to_svgs:
                warnings.append(
                    f"SVG #{idx}: references '#{ref_id}' defined outside this <svg>; "
                    "define a unique local <defs> id inside each <svg> so live search and Obsidian extraction keep it intact."
                )
            else:
                errors.append(
                    f"SVG #{idx}: unresolved internal reference '#{ref_id}' (no matching SVG id in document)."
                )

    for def_id, owners in id_to_svgs.items():
        if len(owners) > 1 and def_id in all_svg_refs:
            svg_list = ", ".join(f"#{n}" for n in owners)
            warnings.append(
                f"Duplicate referenced SVG id {def_id!r} defined across SVGs {svg_list}; "
                "use unique <defs> IDs per <svg> so hiding one SVG cannot break another."
            )

    if extractor.unclosed_svgs:
        errors.append(f"SVG #{len(svgs) + 1}: malformed XML (unclosed <svg> tag).")
    return errors, warnings


def verify_file(
    path: Path,
    *,
    prose_check: bool = True,
    prose_cli: Path | None = None,
    prose_skill_roots: Sequence[Path] | None = None,
) -> VerificationReport:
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

    # Check inline SVGs for viewBox, theme colors, internal refs, and layout readability
    svg_errors, svg_warnings = verify_svgs(body)
    errors.extend(svg_errors)
    warnings.extend(svg_warnings)

    quiz_scanner = QuizWiringScanner()
    quiz_scanner.feed(body)
    quiz_scanner.close()
    if quiz_scanner.has_mark_quiz and not quiz_scanner.has_quiz_score:
        warnings.append(
            'Self-Quiz Recall Tracker uses markQuizItem(...) without a live score counter (id="quizScore"); '
            "add a .qa-toolbar with #quizScore (see references/html-contract.md)."
        )
    if quiz_scanner.has_review_action and not quiz_scanner.has_needs_review_filter:
        warnings.append(
            "Self-Quiz Recall Tracker marks items for 'review' without a filter control "
            '(data-qfilter="needs-review"); add a Needs Review filter button to .qa-toolbar.'
        )

    extractor = MathExtractor()
    extractor.feed(body)
    extractor.close()
    errors.extend(extractor.nested_tag_errors)

    katex_payload: list[str] = []
    if not extractor.exprs:
        warnings.append("No .tex or .tex-block math expressions found (skipping KaTeX check).")
    else:
        # 5. Strict ASCII/LaTeX-only check inside KaTeX
        has_exp = False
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

    # 7. Extract executable <script> blocks for JS syntax validation (runs even on math-free docs)
    script_extractor = ExecutableScriptExtractor()
    script_extractor.feed(text)
    script_extractor.close()

    # 8. Single Node.js pass: KaTeX parse validation + classic <script> syntax check
    if katex_payload or script_extractor.classic_scripts:
        payload_obj = {
            "exprs": katex_payload,
            "scripts": [
                {"index": idx, "line": line, "code": code}
                for idx, (line, code) in enumerate(script_extractor.classic_scripts, 1)
            ],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
            json.dump(payload_obj, tf, ensure_ascii=False)
            payload_path = Path(tf.name)

        node_script = (
            f"const fs = require('fs');\n"
            f"const vm = require('vm');\n"
            f"const payload = JSON.parse(fs.readFileSync({str(payload_path)!r}, 'utf8'));\n"
            f"const fails = [];\n"
            f"const warns = [];\n"
            f"const scriptFails = [];\n"
            f"if (payload.exprs.length) {{\n"
            f"  const katex = require({str(KATEX_JS)!r});\n"
            f"  payload.exprs.forEach((tex, i) => {{\n"
            f"    const notices = [];\n"
            f"    try {{\n"
            f"      katex.renderToString(tex, {{\n"
            f"        displayMode: false,\n"
            f"        throwOnError: true,\n"
            f"        strict: (code, msg) => {{ notices.push({{ code, msg }}); return 'ignore'; }},\n"
            f"      }});\n"
            f"      if (notices.length) {{ warns.push({{ index: i, tex, notices }}); }}\n"
            f"    }} catch (e) {{\n"
            f"      fails.push({{ index: i, tex, err: String(e.message || e) }});\n"
            f"    }}\n"
            f"  }});\n"
            f"}}\n"
            f"payload.scripts.forEach((s) => {{\n"
            f"  try {{\n"
            f"    new vm.Script(s.code, {{ filename: 'inline-script-' + s.index + '.js' }});\n"
            f"  }} catch (e) {{\n"
            f"    scriptFails.push({{ index: s.index, line: s.line, err: String(e.message || e) }});\n"
            f"  }}\n"
            f"}});\n"
            f"console.log(JSON.stringify({{ fails, warns, scriptFails }}));\n"
        )
        try:
            res = subprocess.run(["node", "-e", node_script], capture_output=True, text=True)
            if res.returncode != 0:
                errors.append(f"KaTeX/JS validation subprocess failed:\n{res.stdout}\n{res.stderr}".strip())
            else:
                result = json.loads(res.stdout)
                if result["fails"]:
                    errors.append(
                        f"KaTeX parse failures:\n{json.dumps(result['fails'], indent=2, ensure_ascii=False)}"
                    )
                for sf in result["scriptFails"]:
                    errors.append(
                        f"JavaScript syntax error in <script> #{sf['index']} (line {sf['line']}): {sf['err']}"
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

    # 9. Validate <script type="module"> blocks only when present
    for idx, (line, code) in enumerate(script_extractor.module_scripts, 1):
        res_mod = subprocess.run(
            ["node", "--input-type=module", "--check"],
            input=code,
            capture_output=True,
            text=True,
        )
        if res_mod.returncode != 0:
            err_line = (res_mod.stderr.strip().splitlines() or ["SyntaxError"])[-1]
            errors.append(
                f"JavaScript syntax error in <script type=\"module\"> #{idx} (line {line}): {err_line}"
            )

    # 10. Optional Prose Companion advisory hook (scoped strictly to <main> on built bundles)
    prose_input = (
        ("\n" * text[: body_match.start()].count("\n")) + body_match.group(0)
        if body_match is not None
        else text
    )
    warnings.extend(
        run_prose_check(
            doc_format="html",
            text=prose_input,
            prose_check=prose_check,
            prose_cli=prose_cli,
            skill_roots=prose_skill_roots,
        )
    )

    return VerificationReport(errors=tuple(errors), warnings=tuple(warnings))


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify generated offline study HTML.")
    parser.add_argument("html_file", help="Path to generated .html file")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Promote advisory lint warnings to blocking verification failures.",
    )
    add_prose_check_args(parser)
    args = parser.parse_args()

    report = verify_file(
        Path(args.html_file),
        prose_check=not args.no_prose_check,
        prose_cli=args.prose_cli,
        prose_skill_roots=args.prose_skill_root,
    )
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
