#!/usr/bin/env python3
"""Two-tier verification gate for Obsidian Companion Markdown notes."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import re
import sys
from pathlib import Path

try:
    from prose_companion import add_prose_check_args, run_prose_check
except ImportError:  # pragma: no cover
    from scripts.prose_companion import add_prose_check_args, run_prose_check

_REQUIRED_FM_KEYS = ("title", "course", "mode")
_LEAKED_HTML_RE = re.compile(
    r"<\s*/?\s*(script|style|div|html|head|body|details|summary|section|header|footer)\b",
    re.IGNORECASE,
)
_EMBED_RE = re.compile(r"!\[\[([^\]|#]+?)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
_KATEX_ONLY_RE = re.compile(r"\\(htmlClass|htmlId|htmlStyle|htmlData|KaTeX)\b")
_RTL_ATTR_RE = re.compile(r'\bdir\s*=\s*["\']rtl["\']', re.IGNORECASE)
_RTL_CHAR_RE = re.compile(r"[\u0590-\u05FF\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_FENCE_RE = re.compile(r"^\s*(?:>\s*)?(`{3,}|~{3,})")


@dataclass(frozen=True)
class VerificationReport:
    """Two-tier verification result mirroring verify_html.py (ADR-0003)."""

    errors: tuple[str, ...]
    warnings: tuple[str, ...]


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str, list[str]]:
    """Parse minimal YAML frontmatter block and return (fields, body, errors)."""
    errors: list[str] = []
    if not text.startswith("---\n"):
        return {}, text, ["Missing YAML frontmatter opening '---' at top of file."]

    end_match = re.search(r"\n---\s*(?:\n|$)", text[4:])
    if not end_match:
        return {}, text, ["Unterminated YAML frontmatter (missing closing '---')."]

    fm_raw = text[4 : 4 + end_match.start()]
    body = text[4 + end_match.end() :]
    fields: dict[str, str] = {}

    for idx, line in enumerate(fm_raw.splitlines(), start=2):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            continue
        if ":" not in line:
            errors.append(f"Malformed YAML frontmatter line {idx}: {line!r}")
            continue
        key, val = line.split(":", 1)
        key_clean = key.strip()
        if not key_clean:
            errors.append(f"Empty YAML frontmatter key on line {idx}.")
            continue
        fields[key_clean] = val.strip()

    for req in _REQUIRED_FM_KEYS:
        if req not in fields or not fields[req]:
            errors.append(f"Missing required YAML frontmatter field: '{req}'.")

    if "mode" in fields and fields["mode"] not in {"notes", "guide"}:
        errors.append(
            f"Invalid frontmatter 'mode': {fields['mode']!r} (expected 'notes' or 'guide')."
        )

    return fields, body, errors


def _strip_code_regions(body: str) -> str:
    """Remove fenced code blocks and inline code spans so math/HTML checks don't false-positive."""
    out_lines: list[str] = []
    in_fence = False
    fence_char = ""
    for line in body.splitlines():
        m = _FENCE_RE.match(line)
        if m:
            marker = m.group(1)[0]
            if not in_fence:
                in_fence = True
                fence_char = marker
                continue
            if marker == fence_char:
                in_fence = False
                fence_char = ""
                continue
        if not in_fence:
            # Strip inline code spans `...`
            cleaned = re.sub(r"`[^`\n]+`", "", line)
            out_lines.append(cleaned)
    return "\n".join(out_lines)


def _check_balanced_math(cleaned_body: str) -> list[str]:
    """Verify balanced $$ display blocks and $ inline math delimiters."""
    errors: list[str] = []
    # Remove escaped dollar signs \$
    s = re.sub(r"\\\$", "", cleaned_body)

    # Check $$ balance first
    display_count = len(re.findall(r"\$\$", s))
    if display_count % 2 != 0:
        errors.append(
            f"Unbalanced display math '$$' delimiters (found {display_count} occurrences)."
        )
        return errors

    # Remove valid $$...$$ blocks before checking single $
    without_display = re.sub(r"\$\$.*?\$\$", "", s, flags=re.DOTALL)
    inline_count = without_display.count("$")
    if inline_count % 2 != 0:
        errors.append(
            f"Unbalanced inline math '$' delimiters (found {inline_count} occurrences)."
        )
    return errors


def _resolve_embed_path(note_path: Path, target: str) -> Path | None:
    note_dir = note_path.parent
    candidates = [
        note_dir / target,
        note_dir / "attachments" / target,
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def verify_markdown(
    note_path: Path,
    *,
    prose_check: bool = True,
    prose_cli: Path | None = None,
    prose_skill_roots: Sequence[Path] | None = None,
) -> VerificationReport:
    """Return a frozen VerificationReport(errors, warnings) for an Obsidian Companion note."""
    errors: list[str] = []
    warnings: list[str] = []

    text = note_path.read_text(encoding="utf-8")
    fm_fields, body, fm_errors = _parse_frontmatter(text)
    errors.extend(fm_errors)

    if "cssclasses" in fm_fields:
        warnings.append(
            "Frontmatter includes 'cssclasses' (rely on native Obsidian RTL without cssclasses)."
        )

    cleaned = _strip_code_regions(body)

    # Blocking: balanced math
    errors.extend(_check_balanced_math(cleaned))

    # Blocking: leaked HTML shell/fragment tags
    leaked = _LEAKED_HTML_RE.findall(cleaned)
    if leaked:
        unique_tags = ", ".join(sorted({f"<{t.lower()}>" for t in leaked}))
        errors.append(f"Leaked HTML tag(s) in Markdown body: {unique_tags}.")

    # Blocking: embedded asset existence + SVG var(--...) check
    for match in _EMBED_RE.finditer(cleaned):
        asset_name = match.group(1).strip()
        if not asset_name:
            continue
        asset_path = _resolve_embed_path(note_path, asset_name)
        if asset_path is None:
            errors.append(f"Missing embedded asset referenced by ![[{asset_name}]].")
            continue
        if asset_path.suffix.lower() == ".svg":
            svg_text = asset_path.read_text(encoding="utf-8")
            if "var(--" in svg_text:
                errors.append(
                    f"Extracted SVG {asset_path.name!r} contains unresolved CSS variable 'var(--...)'."
                )

    # Advisory: KaTeX-only macros that break in Obsidian MathJax v3
    katex_hits = sorted(set(_KATEX_ONLY_RE.findall(cleaned)))
    if katex_hits:
        warnings.append(
            "KaTeX-only macro(s) detected that may fail in Obsidian MathJax v3: "
            + ", ".join(f"\\{m}" for m in katex_hits)
        )

    # Advisory: RTL characters inside math expressions (MathJax v3 RTL hazard)
    unescaped = re.sub(r"\\\$", "", cleaned)
    rtl_in_math = False
    for m in re.finditer(r"\$\$.*?\$\$|\$[^$\n]+\$", unescaped, flags=re.DOTALL):
        if _RTL_CHAR_RE.search(m.group(0)):
            rtl_in_math = True
            break
    if rtl_in_math:
        warnings.append(
            "RTL script characters detected inside math delimiters ($...$/$$...$$); "
            "Obsidian MathJax v3 may reverse or misrender RTL text inside math."
        )

    # Advisory: raw dir="rtl" attribute in body
    if _RTL_ATTR_RE.search(cleaned):
        warnings.append(
            "Raw dir=\"rtl\" HTML attribute detected; prefer native Obsidian RTL without HTML wrappers."
        )

    # Advisory: callout display math missing '> ' prefix (on opening, body, or closing $$)
    lines = cleaned.splitlines()
    in_callout_math = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        is_quoted = line.lstrip().startswith(">")
        after_quote = re.sub(r"^\s*>\s?", "", line).strip() if is_quoted else ""
        if in_callout_math:
            if not is_quoted:
                warnings.append(
                    f"Callout display math on line {i + 1} is missing a '> ' prefix."
                )
                if stripped.startswith("$$"):
                    in_callout_math = False
                continue
            if after_quote.startswith("$$"):
                in_callout_math = False
            continue
        if is_quoted and after_quote == "$$":
            in_callout_math = True
        elif i > 0 and lines[i - 1].lstrip().startswith(">") and stripped.startswith("$$"):
            warnings.append(
                f"Display math '$$' on line {i + 1} immediately follows a callout/blockquote without a '> ' prefix."
            )

    # Advisory: optional Prose Companion check on the Markdown note
    warnings.extend(
        run_prose_check(
            doc_format="md",
            file_path=note_path,
            prose_check=prose_check,
            prose_cli=prose_cli,
            skill_roots=prose_skill_roots,
        )
    )

    return VerificationReport(errors=tuple(errors), warnings=tuple(warnings))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Two-tier verification gate for Obsidian Companion Markdown notes."
    )
    parser.add_argument("note", type=Path, help="Path to the Obsidian Companion .md file")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Promote advisory warnings to blocking errors",
    )
    add_prose_check_args(parser)
    args = parser.parse_args(argv)

    if not args.note.is_file():
        print(f"FAILED: File not found: {args.note}", file=sys.stderr)
        return 1

    report = verify_markdown(
        args.note,
        prose_check=not args.no_prose_check,
        prose_cli=args.prose_cli,
        prose_skill_roots=args.prose_skill_root,
    )
    errors = list(report.errors)
    warnings = list(report.warnings)

    if args.strict and warnings:
        errors = [*errors, *[f"[strict] {w}" for w in warnings]]
        warnings = []

    if errors:
        print(f"FAILED ({len(errors)} blocking error(s), {len(warnings)} warning(s)):")
        for err in errors:
            print(f"  ERROR: {err}")
        for warn in warnings:
            print(f"  WARN:  {warn}")
        return 1

    if warnings:
        print(f"PASSED WITH WARNINGS ({len(warnings)} advisory warning(s)):")
        for warn in warnings:
            print(f"  WARN:  {warn}")
        return 0

    print("PASSED (0 errors, 0 warnings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
