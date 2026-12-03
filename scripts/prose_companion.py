#!/usr/bin/env python3
"""Discover an installed clean-prose skill (Prose Companion) and its CLI path."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Literal, Sequence

ProseDocFormat = Literal["html", "md"]

SKILL_NAME = "clean-prose"
CLI_RELATIVE_PATH = Path("scripts") / "clean_prose.py"
CANONICAL_CLONE_URL = "https://github.com/Log-NLoad/clean-prose.git"


def default_skill_roots() -> list[Path]:
    """Return candidate harness and sibling skill-root directories in priority order."""
    home = Path.home()
    invoked_skill_dir = Path(__file__).absolute().parent.parent
    invoked_parent = invoked_skill_dir.parent
    resolved_sibling_root = Path(__file__).resolve().parent.parent.parent

    candidates: list[Path] = []
    if invoked_skill_dir.is_symlink() or invoked_parent.name == "skills":
        candidates.append(invoked_parent)

    candidates.extend(
        [
            home / ".gemini" / "antigravity-cli" / "skills",
            home / ".gemini" / "antigravity" / "skills",
            home / ".gemini" / "config" / "skills",
            home / ".agents" / "skills",
            home / ".claude" / "skills",
            home / ".codex" / "skills",
            resolved_sibling_root,
        ]
    )
    return _dedupe_roots(candidates)


def _dedupe_roots(roots: Sequence[Path]) -> list[Path]:
    seen: set[str] = set()
    ordered: list[Path] = []
    for root in roots:
        try:
            resolved = root.expanduser().resolve()
        except (OSError, RuntimeError):
            continue
        key = str(resolved)
        if key not in seen:
            seen.add(key)
            ordered.append(resolved)
    return ordered


def _pick_suggested_install_dir(roots: Sequence[Path]) -> str | None:
    if not roots:
        return None
    for root in roots:
        if root.is_dir():
            return str(root / SKILL_NAME)
    return str(roots[0] / SKILL_NAME)


def _resolve_candidate(candidate: Path) -> tuple[Path, Path] | None:
    """Safely resolve a candidate skill directory and verify its CLI file exists."""
    try:
        resolved_dir = candidate.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not resolved_dir.is_dir():
        return None
    cli_candidate = resolved_dir / CLI_RELATIVE_PATH
    try:
        resolved_cli = cli_candidate.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not resolved_cli.is_file():
        return None
    return resolved_dir, resolved_cli


def discover_prose_companion(
    skill_roots: Sequence[Path] | None = None,
) -> dict[str, Any]:
    """Search skill roots for clean-prose and return a deterministic discovery payload."""
    roots = default_skill_roots() if skill_roots is None else _dedupe_roots(skill_roots)
    match: tuple[Path, Path] | None = None
    for root in roots:
        match = _resolve_candidate(root / SKILL_NAME)
        if match is not None:
            break

    return {
        "installed": match is not None,
        "skill_dir": str(match[0]) if match is not None else None,
        "cli_path": str(match[1]) if match is not None else None,
        "clone_url": CANONICAL_CLONE_URL,
        "suggested_install_dir": _pick_suggested_install_dir(roots),
        "searched_roots": [str(r) for r in roots],
    }


def _truncate(text: str, limit: int = 40) -> str:
    cleaned = " ".join(text.split())
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 3] + "..."


def format_prose_warnings(payload: dict[str, Any]) -> list[str]:
    """Map clean-prose --check --json output strictly into Advisory Lint warning strings."""
    advisories: list[str] = []

    raw_diffs = payload.get("surface_diffs")
    diffs = raw_diffs if isinstance(raw_diffs, list) else []
    diff_count = len(diffs)
    if diff_count == 0:
        reported_count = payload.get("surface_diff_count")
        if isinstance(reported_count, int) and reported_count > 0:
            diff_count = reported_count
        elif payload.get("changed"):
            diff_count = 1
    if diff_count > 0:
        sample = ""
        if diffs and isinstance(diffs[0], dict):
            first = diffs[0]
            line = first.get("line")
            before = _truncate(str(first.get("before", "")))
            after = _truncate(str(first.get("after", "")))
            loc = f"line {line}: " if line is not None else ""
            extra = f", +{diff_count - 1} more" if diff_count > 1 else ""
            sample = f" (e.g. {loc}{before!r} -> {after!r}{extra})"
        advisories.append(
            f"[clean-prose] {diff_count} unnormalized surface diff(s) detected{sample}; "
            "run clean-prose --fix."
        )

    raw_warnings = payload.get("warnings")
    if isinstance(raw_warnings, list):
        for item in raw_warnings:
            if not isinstance(item, dict):
                advisories.append(f"[clean-prose] {item}")
                continue
            code = str(item.get("code") or "PROSE_LINT")
            line = item.get("line")
            msg = str(item.get("message") or "").strip()
            guidance = str(item.get("guidance") or "").strip()
            loc = f"line {line} " if line is not None else ""
            suffix = f" ({guidance})" if guidance else ""
            advisories.append(f"[clean-prose] {loc}[{code}]: {msg}{suffix}")

    return advisories


def add_prose_check_args(parser: argparse.ArgumentParser) -> None:
    """Register shared Prose Companion advisory-hook CLI options on a verifier parser."""
    parser.add_argument(
        "--no-prose-check",
        action="store_true",
        help="Skip optional clean-prose advisory lint hook even when installed.",
    )
    parser.add_argument(
        "--prose-cli",
        type=Path,
        default=None,
        help="Explicit path to clean_prose.py (overrides auto-discovery; skips silently if missing).",
    )
    parser.add_argument(
        "--prose-skill-root",
        type=Path,
        action="append",
        default=None,
        help="Explicit skill-root directory(ies) to search for clean-prose auto-discovery.",
    )


def run_prose_check(
    *,
    doc_format: ProseDocFormat,
    file_path: Path | None = None,
    text: str | None = None,
    prose_check: bool = True,
    prose_cli: Path | None = None,
    skill_roots: Sequence[Path] | None = None,
) -> list[str]:
    """Run optional clean-prose --check --json advisory hook; returns advisory warnings only."""
    if not prose_check:
        return []

    if prose_cli is not None:
        try:
            resolved_cli = prose_cli.expanduser().resolve(strict=True)
        except (OSError, RuntimeError):
            return []
        if not resolved_cli.is_file():
            return []
        cli_path = resolved_cli
    else:
        info = discover_prose_companion(skill_roots=skill_roots)
        if not info["installed"] or not info["cli_path"]:
            return []
        cli_path = Path(info["cli_path"])

    cmd = [sys.executable, str(cli_path), "--check", "--json", "--format", doc_format]
    if text is not None:
        cmd.append("-")
    elif file_path is not None:
        cmd.append(str(file_path))
    else:
        raise ValueError("run_prose_check requires either text or file_path")

    try:
        proc = subprocess.run(
            cmd,
            input=text if text is not None else None,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        return [f"[clean-prose] Advisory check could not execute ({exc})."]

    raw_out = proc.stdout.strip()
    if not raw_out:
        if proc.returncode == 0:
            return []
        err_detail = (proc.stderr.strip().splitlines() or ["no output"])[-1]
        return [
            f"[clean-prose] Advisory check failed (exit {proc.returncode}): {err_detail}"
        ]

    try:
        payload = json.loads(raw_out)
    except json.JSONDecodeError as exc:
        return [f"[clean-prose] Advisory check returned invalid JSON: {exc}"]

    if not isinstance(payload, dict):
        return ["[clean-prose] Advisory check returned unexpected JSON payload."]

    return format_prose_warnings(payload)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Discover an installed clean-prose skill (Prose Companion) and its CLI path."
    )
    parser.add_argument(
        "--skill-root",
        type=Path,
        action="append",
        default=None,
        help="Explicit skill-root directory(ies) to search instead of harness defaults",
    )
    args = parser.parse_args(argv)

    payload = discover_prose_companion(skill_roots=args.skill_root)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
