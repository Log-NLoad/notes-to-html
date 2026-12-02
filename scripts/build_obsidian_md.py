#!/usr/bin/env python3
"""Convert a verified notes-to-html Content Fragment into an Obsidian Companion."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from obsidian_vault import (  # noqa: E402
    DEFAULT_ROOT_FOLDER,
    find_available_note_path,
    resolve_note_target,
    slugify_stem,
)

# Default light/dark palette for resolving Study Shell CSS variables in extracted SVGs.
_LIGHT_VARS: dict[str, str] = {
    "--text": "#1e293b",
    "--text-primary": "#0f172a",
    "--text-secondary": "#475569",
    "--muted": "#64748b",
    "--bg": "#ffffff",
    "--surface": "#f8fafc",
    "--card-bg": "#f8fafc",
    "--border": "#cbd5e1",
    "--accent": "#2563eb",
    "--accent-light": "#dbeafe",
    "--primary": "#2563eb",
    "--secondary": "#7c3aed",
    "--success": "#059669",
    "--warning": "#d97706",
    "--danger": "#dc2626",
}

_DARK_THEME_CSS = """
@media (prefers-color-scheme: dark) {
  svg { color: #e2e8f0; }
  [stroke="#1e293b"], [stroke="#0f172a"], [stroke="#111827"], [stroke="#000"], [stroke="#000000"], [stroke="black"] { stroke: #e2e8f0 !important; }
  [fill="#1e293b"], [fill="#0f172a"], [fill="#111827"], [fill="#000"], [fill="#000000"], [fill="black"] { fill: #e2e8f0 !important; }
  [stroke="#475569"], [stroke="#64748b"] { stroke: #94a3b8 !important; }
  [fill="#475569"], [fill="#64748b"] { fill: #94a3b8 !important; }
  [stroke="#2563eb"] { stroke: #60a5fa !important; }
  [fill="#2563eb"] { fill: #60a5fa !important; }
  [stroke="#dc2626"] { stroke: #f87171 !important; }
  [fill="#dc2626"] { fill: #f87171 !important; }
  [stroke="#059669"] { stroke: #34d399 !important; }
  [fill="#059669"] { fill: #34d399 !important; }
}
""".strip()

_VAR_RE = re.compile(r"var\(\s*(--[a-zA-Z0-9_-]+)\s*(?:,\s*([^)]+?)\s*)?\)")
_INLINE_MATH_RE = re.compile(r"\\\((.+?)\\\)", re.DOTALL)
_DISPLAY_MATH_RE = re.compile(r"\\\[(.+?)\\\]", re.DOTALL)
_DEFAULT_TAB_LABELS: dict[str, str] = {
    "tab-summary": "Summary",
    "tab-formulas": "Formula Cheat Sheet",
    "tab-practice": "Practice & Self-Quiz",
}


def _yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _normalize_svg(raw_svg: str) -> str:
    """Resolve CSS var(--...) tokens and inject @media (prefers-color-scheme: dark) styles."""

    def _replace_var(match: re.Match[str]) -> str:
        var_name = match.group(1)
        fallback = match.group(2)
        if fallback:
            return fallback.strip()
        return _LIGHT_VARS.get(var_name, "#1e293b")

    resolved = _VAR_RE.sub(_replace_var, raw_svg)

    # Ensure xmlns attribute exists on root <svg ...>
    if not re.search(r"<svg\b[^>]*\bxmlns=", resolved, flags=re.IGNORECASE):
        resolved = re.sub(
            r"<svg\b",
            '<svg xmlns="http://www.w3.org/2000/svg"',
            resolved,
            count=1,
            flags=re.IGNORECASE,
        )

    if "@media (prefers-color-scheme: dark)" not in resolved:
        style_block = f"\n  <style>\n{_DARK_THEME_CSS}\n  </style>"
        resolved = re.sub(
            r"(<svg\b[^>]*>)",
            rf"\1{style_block}",
            resolved,
            count=1,
            flags=re.IGNORECASE,
        )

    return resolved.strip() + "\n"


def _normalize_math(text: str) -> str:
    """Normalize KaTeX \\(...\\) and \\[...\\] delimiters to Obsidian MathJax $...$ / $$...$$."""

    def _display_repl(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        return f"\n\n$$\n{inner}\n$$\n\n"

    def _inline_repl(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        return f"${inner}$"

    out = _DISPLAY_MATH_RE.sub(_display_repl, text)
    out = _INLINE_MATH_RE.sub(_inline_repl, out)
    return out


def _format_callout(callout_type: str, title: str, body: str, collapsible: bool = False) -> str:
    sign = "-" if collapsible else ""
    header = f"> [!{callout_type}]{sign}"
    if title.strip():
        header = f"{header} {title.strip()}"
    lines = body.strip().splitlines()
    if not lines:
        return header
    prefixed = [f"> {line}" if line.strip() else ">" for line in lines]
    return "\n".join([header, *prefixed])


class _FragmentToObsidianParser(HTMLParser):
    """Semantic HTML-to-Obsidian Markdown converter for notes-to-html Content Fragments."""

    def __init__(self, svg_prefix: str) -> None:
        super().__init__(convert_charrefs=False)
        self.svg_prefix = svg_prefix
        self.svgs: list[tuple[str, str]] = []

        self._output: list[str] = []
        self._skip_depth: int = 0
        self._in_script: bool = False
        self._script_buf: list[str] = []
        self._widget_notice_emitted: bool = False

        self._svg_depth: int = 0
        self._svg_buf: list[str] = []

        # Nested capture buffers for <details>, callouts, headings, links, tables, formula-blocks
        self._buf_stack: list[dict[str, Any]] = []
        self._list_stack: list[dict[str, Any]] = []
        self._table_state: dict[str, Any] | None = None

    def _emit(self, text: str) -> None:
        if self._buf_stack:
            self._buf_stack[-1]["parts"].append(text)
        else:
            self._output.append(text)

    def _attrs_dict(self, attrs: list[tuple[str, str | None]]) -> dict[str, str]:
        return {k.lower(): (v or "") for k, v in attrs}

    def _classes(self, attrs_map: dict[str, str]) -> set[str]:
        return {c.strip() for c in attrs_map.get("class", "").split() if c.strip()}

    def _render_raw_tag(self, tag: str, attrs: list[tuple[str, str | None]], self_closing: bool = False) -> str:
        attr_parts: list[str] = []
        for k, v in attrs:
            if v is None:
                attr_parts.append(k)
            else:
                attr_parts.append(f'{k}="{html.escape(v, quote=True)}"')
        attr_str = (" " + " ".join(attr_parts)) if attr_parts else ""
        slash = "/" if self_closing else ""
        return f"<{tag}{attr_str}{slash}>"

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attrs_map = self._attrs_dict(attrs)
        classes = self._classes(attrs_map)

        # Capture raw SVG XML
        if self._svg_depth > 0:
            self._svg_depth += 1
            self._svg_buf.append(self._render_raw_tag(tag, attrs))
            return

        if tag_l == "svg":
            self._svg_depth = 1
            self._svg_buf = [self._render_raw_tag(tag, attrs)]
            return

        if tag_l == "style":
            self._skip_depth += 1
            return

        if self._skip_depth > 0:
            return

        if tag_l == "script":
            self._in_script = True
            self._script_buf = []
            return

        # Guide tab panel heading
        panel_id = attrs_map.get("id", "")
        if "tab-panel" in classes and panel_id.startswith("tab-"):
            label = attrs_map.get("data-tab-label") or _DEFAULT_TAB_LABELS.get(
                panel_id, panel_id.removeprefix("tab-").replace("-", " ").title()
            )
            self._emit(f"\n\n## {label.strip()}\n\n")
            return

        # Formula block container
        if "formula-block" in classes:
            self._buf_stack.append({"kind": "formula-block", "tag": tag_l, "depth": 1, "parts": []})
            return

        # Collapsible <details>
        if tag_l == "details":
            self._buf_stack.append(
                {
                    "kind": "details",
                    "tag": "details",
                    "depth": 1,
                    "summary": "",
                    "parts": [],
                    "is_solution": "solution" in classes,
                }
            )
            return

        if tag_l == "summary" and self._buf_stack and self._buf_stack[-1]["kind"] == "details":
            self._buf_stack.append({"kind": "summary", "tag": "summary", "depth": 1, "parts": []})
            return

        # Callout boxes
        callout_map = {
            "warning-box": "warning",
            "tip-box": "tip",
            "note-box": "note",
            "theorem-box": "info",
            "definition-box": "info",
            "callout": "note",
        }
        for cls_name, ctype in callout_map.items():
            if cls_name in classes:
                self._buf_stack.append(
                    {
                        "kind": "callout",
                        "tag": tag_l,
                        "depth": 1,
                        "ctype": ctype,
                        "parts": [],
                    }
                )
                return

        # Track nested same-tag depth when inside a buffered block (e.g., plain div inside callout)
        if self._buf_stack and self._buf_stack[-1]["tag"] == tag_l and self._buf_stack[-1]["kind"] in {
            "formula-block",
            "callout",
        }:
            self._buf_stack[-1]["depth"] += 1

        # Tables
        if tag_l == "table":
            self._table_state = {"rows": [], "current_row": None}
            return
        if self._table_state is not None:
            if tag_l == "tr":
                self._table_state["current_row"] = []
                return
            if tag_l in {"th", "td"}:
                self._buf_stack.append({"kind": "cell", "tag": tag_l, "depth": 1, "parts": []})
                return

        # Headings (demote h1 -> h2 so document title owns #)
        if tag_l in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = min(int(tag_l[1]) + (1 if tag_l == "h1" else 0), 6)
            self._buf_stack.append({"kind": "heading", "tag": tag_l, "level": level, "depth": 1, "parts": []})
            return

        if tag_l == "p":
            self._emit("\n\n")
        elif tag_l == "br":
            self._emit("  \n")
        elif tag_l == "hr":
            self._emit("\n\n---\n\n")
        elif tag_l in {"strong", "b"}:
            self._emit("**")
        elif tag_l in {"em", "i"}:
            self._emit("*")
        elif tag_l == "code":
            self._emit("`")
        elif tag_l == "pre":
            self._emit("\n\n```\n")
        elif tag_l == "a":
            self._buf_stack.append(
                {"kind": "link", "tag": "a", "href": attrs_map.get("href", ""), "depth": 1, "parts": []}
            )
        elif tag_l == "ul":
            self._list_stack.append({"ordered": False, "index": 0})
            self._emit("\n")
        elif tag_l == "ol":
            self._list_stack.append({"ordered": True, "index": 0})
            self._emit("\n")
        elif tag_l == "li":
            indent = "  " * max(len(self._list_stack) - 1, 0)
            if self._list_stack and self._list_stack[-1]["ordered"]:
                self._list_stack[-1]["index"] += 1
                bullet = f"{self._list_stack[-1]['index']}. "
            else:
                bullet = "- "
            self._emit(f"\n{indent}{bullet}")
        elif tag_l == "canvas":
            self._emit_widget_callout()

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if self._svg_depth > 0:
            self._svg_buf.append(self._render_raw_tag(tag, attrs, self_closing=True))
            return
        if self._skip_depth > 0 or self._in_script:
            return
        if tag_l == "br":
            self._emit("  \n")
        elif tag_l == "hr":
            self._emit("\n\n---\n\n")

    def _emit_widget_callout(self) -> None:
        if self._widget_notice_emitted:
            return
        self._widget_notice_emitted = True
        self._emit(
            "\n\n> [!info] Interactive Widget\n"
            "> This interactive tool is available in the offline HTML version linked above.\n\n"
        )

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()

        if self._svg_depth > 0:
            self._svg_buf.append(f"</{tag}>")
            self._svg_depth -= 1
            if self._svg_depth == 0:
                fig_num = len(self.svgs) + 1
                filename = f"{self.svg_prefix}-fig-{fig_num:02d}.svg"
                self.svgs.append((filename, _normalize_svg("".join(self._svg_buf))))
                self._svg_buf = []
                self._emit(f"\n\n![[{filename}]]\n\n")
            return

        if tag_l == "style" and self._skip_depth > 0:
            self._skip_depth -= 1
            return

        if self._skip_depth > 0:
            return

        if tag_l == "script" and self._in_script:
            self._in_script = False
            if "".join(self._script_buf).strip():
                self._emit_widget_callout()
            self._script_buf = []
            return

        # Close active buffered blocks
        if self._buf_stack:
            top = self._buf_stack[-1]
            if top["tag"] == tag_l:
                top["depth"] -= 1
                if top["depth"] == 0:
                    self._buf_stack.pop()
                    raw = "".join(top["parts"]).strip()
                    kind = top["kind"]
                    if kind == "formula-block":
                        cleaned = _normalize_math(raw).strip()
                        if cleaned.startswith("$$") and cleaned.endswith("$$"):
                            self._emit(f"\n\n{cleaned}\n\n")
                        else:
                            self._emit(f"\n\n$$\n{cleaned}\n$$\n\n")
                    elif kind == "summary":
                        if self._buf_stack and self._buf_stack[-1]["kind"] == "details":
                            self._buf_stack[-1]["summary"] = re.sub(
                                r"\s+", " ", _normalize_math(raw)
                            ).strip()
                    elif kind == "details":
                        summary = top["summary"] or "Solution"
                        ctype = "example" if top["is_solution"] else "note"
                        self._emit(
                            f"\n\n{_format_callout(ctype, summary, _normalize_math(raw), collapsible=True)}\n\n"
                        )
                    elif kind == "callout":
                        self._emit(
                            f"\n\n{_format_callout(top['ctype'], '', _normalize_math(raw))}\n\n"
                        )
                    elif kind == "heading":
                        text = re.sub(r"\s+", " ", _normalize_math(raw)).strip()
                        if text:
                            self._emit(f"\n\n{'#' * top['level']} {text}\n\n")
                    elif kind == "link":
                        href = top["href"].strip()
                        self._emit(f"[{_normalize_math(raw)}]({href})" if href else _normalize_math(raw))
                    elif kind == "cell":
                        if self._table_state is not None and self._table_state["current_row"] is not None:
                            cell_text = (
                                re.sub(r"\s+", " ", _normalize_math(raw))
                                .replace("|", "\\|")
                                .strip()
                            )
                            self._table_state["current_row"].append(cell_text)
                    return

        if self._table_state is not None:
            if tag_l == "tr":
                row = self._table_state["current_row"]
                if row:
                    self._table_state["rows"].append(row)
                self._table_state["current_row"] = None
                return
            if tag_l == "table":
                rows = self._table_state["rows"]
                self._table_state = None
                if rows:
                    col_count = max(len(r) for r in rows)
                    padded = [r + [""] * (col_count - len(r)) for r in rows]
                    header = "| " + " | ".join(padded[0]) + " |"
                    sep = "| " + " | ".join(["---"] * col_count) + " |"
                    body = ["| " + " | ".join(r) + " |" for r in padded[1:]]
                    self._emit("\n\n" + "\n".join([header, sep, *body]) + "\n\n")
                return

        if tag_l in {"strong", "b"}:
            self._emit("**")
        elif tag_l in {"em", "i"}:
            self._emit("*")
        elif tag_l == "code":
            self._emit("`")
        elif tag_l == "pre":
            self._emit("\n```\n\n")
        elif tag_l in {"ul", "ol"} and self._list_stack:
            self._list_stack.pop()
            self._emit("\n")

    def handle_data(self, data: str) -> None:
        if self._svg_depth > 0:
            self._svg_buf.append(data)
            return
        if self._skip_depth > 0:
            return
        if self._in_script:
            self._script_buf.append(data)
            return
        decoded = html.unescape(data)
        self._emit(decoded)

    def handle_entityref(self, name: str) -> None:
        self.handle_data(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.handle_data(f"&#{name};")

    def get_markdown(self) -> str:
        raw = _normalize_math("".join(self._output))
        # Collapse 3+ consecutive blank lines into at most 2 newlines
        cleaned = re.sub(r"\n{3,}", "\n\n", raw).strip()
        return cleaned


def build_obsidian_companion(
    *,
    fragment_html: str,
    vault_path: Path,
    course: str,
    title: str,
    mode: str,
    html_path: Path,
    root_folder: str = DEFAULT_ROOT_FOLDER,
    on_collision: str = "error",
    tags: list[str] | None = None,
    aliases: list[str] | None = None,
) -> dict[str, Any]:
    """Convert fragment_html and write the Obsidian Companion note + extracted SVGs."""
    target = resolve_note_target(
        vault_path,
        course=course,
        title=title,
        root_folder=root_folder,
    )
    note_path = Path(target["note_path"])

    if note_path.exists():
        if on_collision == "error":
            raise FileExistsError(
                f"Obsidian Companion already exists: {note_path}. "
                "Re-run with --on-collision overwrite or --on-collision new."
            )
        if on_collision == "new":
            note_path = find_available_note_path(note_path)
        elif on_collision != "overwrite":
            raise ValueError(f"Unsupported --on-collision mode: {on_collision!r}")

    final_stem = note_path.stem
    svg_prefix = slugify_stem(final_stem)

    parser = _FragmentToObsidianParser(svg_prefix=svg_prefix)
    parser.feed(fragment_html)
    parser.close()
    body_md = parser.get_markdown()

    # Minimal frontmatter (native Obsidian RTL; HTML back-link lives in top callout)
    course_tag = slugify_stem(course)
    mode_tag = "exam-guide" if mode == "guide" else "lecture-notes"
    tag_list = tags if tags is not None else ["study-notes", course_tag, mode_tag]
    # Deduplicate while preserving order
    dedup_tags = list(dict.fromkeys(t.strip() for t in tag_list if t.strip()))
    alias_list = [a.strip() for a in (aliases or []) if a.strip()]

    fm_lines = [
        "---",
        f"title: {_yaml_quote(title)}",
        f"course: {_yaml_quote(course)}",
        f"mode: {mode}",
        "tags:",
        *[f"  - {t}" for t in dedup_tags],
    ]
    if alias_list:
        fm_lines.append("aliases:")
        fm_lines.extend(f"  - {_yaml_quote(a)}" for a in alias_list)
    fm_lines.append("---")

    resolved_html = html_path.resolve()
    html_uri = resolved_html.as_uri()
    top_callout = (
        "> [!abstract] Offline HTML Version\n"
        f"> Interactive HTML bundle: [Open HTML]({html_uri})\n"
        f"> Local path: `{resolved_html}`"
    )

    full_md = "\n".join(fm_lines) + f"\n\n# {title}\n\n{top_callout}\n\n{body_md}\n"

    note_path.parent.mkdir(parents=True, exist_ok=True)
    attachments_dir = note_path.parent / "attachments"

    # Clean stale <svg_prefix>-fig-*.svg files on explicit overwrite
    if on_collision == "overwrite" and attachments_dir.is_dir():
        for stale in attachments_dir.glob(f"{svg_prefix}-fig-*.svg"):
            stale.unlink(missing_ok=True)

    extracted_paths: list[str] = []
    if parser.svgs:
        attachments_dir.mkdir(parents=True, exist_ok=True)
        for filename, svg_content in parser.svgs:
            svg_file = attachments_dir / filename
            svg_file.write_text(svg_content, encoding="utf-8")
            extracted_paths.append(str(svg_file))

    note_path.write_text(full_md, encoding="utf-8")

    return {
        "note_path": str(note_path),
        "relative_path": note_path.relative_to(vault_path.resolve()).as_posix(),
        "stem": final_stem,
        "svg_prefix": svg_prefix,
        "extracted_svgs": extracted_paths,
        "existing_notes": target["existing_notes"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert a verified HTML Content Fragment into an Obsidian Companion note."
    )
    parser.add_argument("--input", type=Path, required=True, help="Path to HTML Content Fragment")
    parser.add_argument("--vault", type=Path, required=True, help="Path to Obsidian vault root")
    parser.add_argument("--course", type=str, required=True, help="Course folder name")
    parser.add_argument("--title", type=str, required=True, help="Human-readable note title")
    parser.add_argument("--mode", choices=["notes", "guide"], required=True, help="Output mode")
    parser.add_argument("--html-path", type=Path, required=True, help="Path to offline HTML bundle")
    parser.add_argument(
        "--root",
        type=str,
        default=DEFAULT_ROOT_FOLDER,
        help=f"Vault root folder (default: {DEFAULT_ROOT_FOLDER!r})",
    )
    parser.add_argument(
        "--on-collision",
        choices=["error", "overwrite", "new"],
        default="error",
        help="Behavior when target Markdown file already exists (default: error)",
    )
    parser.add_argument("--tags", type=str, default=None, help="Comma-separated YAML tags")
    parser.add_argument("--aliases", type=str, default=None, help="Comma-separated YAML aliases")
    args = parser.parse_args(argv)

    fragment_html = args.input.read_text(encoding="utf-8")
    tags = [t.strip() for t in args.tags.split(",")] if args.tags else None
    aliases = [a.strip() for a in args.aliases.split(",")] if args.aliases else None

    try:
        result = build_obsidian_companion(
            fragment_html=fragment_html,
            vault_path=args.vault,
            course=args.course,
            title=args.title,
            mode=args.mode,
            html_path=args.html_path,
            root_folder=args.root,
            on_collision=args.on_collision,
            tags=tags,
            aliases=aliases,
        )
    except FileExistsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
