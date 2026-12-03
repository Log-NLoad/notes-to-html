#!/usr/bin/env python3
"""Discover an installed clean-prose skill (Prose Companion) and its CLI path."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Sequence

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
