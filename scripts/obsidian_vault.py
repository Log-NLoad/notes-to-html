#!/usr/bin/env python3
"""Detect Obsidian vaults and resolve Obsidian Companion target paths."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

DEFAULT_ROOT_FOLDER = "Study Notes"

_INVALID_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')
_MULTISPACE = re.compile(r"\s+")


def default_obsidian_config_paths() -> list[Path]:
    """Return candidate obsidian.json locations across Linux (native/Flatpak/Snap), macOS, Windows."""
    home = Path.home()
    candidates: list[Path] = []
    if sys.platform == "darwin":
        candidates.append(home / "Library" / "Application Support" / "obsidian" / "obsidian.json")
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            candidates.append(Path(appdata) / "obsidian" / "obsidian.json")
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        if xdg:
            candidates.append(Path(xdg) / "obsidian" / "obsidian.json")
        candidates.append(home / ".config" / "obsidian" / "obsidian.json")
        candidates.append(
            home / ".var" / "app" / "md.obsidian.Obsidian" / "config" / "obsidian" / "obsidian.json"
        )
        candidates.append(
            home / "snap" / "obsidian" / "current" / ".config" / "obsidian" / "obsidian.json"
        )
    return candidates


def find_ancestor_vault(cwd: Path) -> Path | None:
    """Walk up from cwd looking for a directory containing .obsidian/."""
    resolved = cwd.resolve()
    for candidate in (resolved, *resolved.parents):
        if (candidate / ".obsidian").is_dir():
            return candidate
    return None


def _read_obsidian_json_vaults(config_paths: list[Path]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for cfg in config_paths:
        if not cfg.is_file():
            continue
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        vaults_map = data.get("vaults")
        if not isinstance(vaults_map, dict):
            continue
        for item in vaults_map.values():
            if not isinstance(item, dict):
                continue
            raw_path = item.get("path")
            if not isinstance(raw_path, str) or not raw_path.strip():
                continue
            vault_path = Path(raw_path).expanduser().resolve()
            if not vault_path.is_dir():
                continue
            ts_val = item.get("ts", 0)
            ts = int(ts_val) if isinstance(ts_val, (int, float)) else 0
            entries.append(
                {
                    "path": str(vault_path),
                    "name": vault_path.name,
                    "source": "obsidian_json",
                    "open": bool(item.get("open", False)),
                    "ts": ts,
                }
            )
    entries.sort(key=lambda v: (v["open"], v["ts"]), reverse=True)
    return entries


def detect_vaults(
    cwd: Path | None = None,
    config_paths: list[Path] | None = None,
) -> list[dict[str, Any]]:
    """Detect Obsidian vaults: ancestor .obsidian/ first, then obsidian.json ordered by open/ts."""
    search_cwd = (cwd or Path.cwd()).resolve()
    cfg_list = default_obsidian_config_paths() if config_paths is None else config_paths

    seen: set[str] = set()
    result: list[dict[str, Any]] = []

    ancestor = find_ancestor_vault(search_cwd)
    if ancestor is not None:
        key = str(ancestor)
        seen.add(key)
        result.append(
            {
                "path": key,
                "name": ancestor.name,
                "source": "ancestor",
                "open": True,
                "ts": 0,
            }
        )

    for entry in _read_obsidian_json_vaults(cfg_list):
        if entry["path"] not in seen:
            seen.add(entry["path"])
            result.append(entry)

    return result


def sanitize_filename(name: str, fallback: str = "Untitled") -> str:
    """Sanitize a human-readable title or folder segment for cross-platform filesystem safety."""
    cleaned = _INVALID_FILENAME_CHARS.sub(" ", name)
    cleaned = _MULTISPACE.sub(" ", cleaned).strip(" .")
    return cleaned or fallback


def slugify_stem(stem: str) -> str:
    """Create a filesystem- and wiki-link-safe ASCII/Unicode prefix from a resolved note stem."""
    cleaned = sanitize_filename(stem, fallback="note")
    slug = re.sub(r"[^\w\-]+", "-", cleaned, flags=re.UNICODE).strip("-_").lower()
    return slug or "note"


def resolve_note_target(
    vault_path: Path,
    course: str,
    title: str,
    root_folder: str = DEFAULT_ROOT_FOLDER,
) -> dict[str, Any]:
    """Resolve Study Notes/<Course>/<Title>.md, collision flag, and existing note titles."""
    vault = vault_path.resolve()
    safe_root = sanitize_filename(root_folder, fallback=DEFAULT_ROOT_FOLDER)
    safe_course = sanitize_filename(course, fallback="General")
    safe_title = sanitize_filename(title, fallback="Untitled Note")

    course_dir = vault / safe_root / safe_course
    note_path = course_dir / f"{safe_title}.md"
    attachments_dir = course_dir / "attachments"

    existing_notes: list[str] = []
    if course_dir.is_dir():
        existing_notes = sorted(
            p.stem for p in course_dir.iterdir() if p.is_file() and p.suffix.lower() == ".md"
        )

    return {
        "note_path": str(note_path),
        "relative_path": note_path.relative_to(vault).as_posix(),
        "course_dir": str(course_dir),
        "attachments_dir": str(attachments_dir),
        "stem": safe_title,
        "exists": note_path.exists(),
        "existing_notes": existing_notes,
    }


def find_available_note_path(note_path: Path) -> Path:
    """Return a non-colliding sibling path like 'Title (2).md' when note_path already exists."""
    if not note_path.exists():
        return note_path
    stem = note_path.stem
    suffix = note_path.suffix
    parent = note_path.parent
    idx = 2
    while True:
        candidate = parent / f"{stem} ({idx}){suffix}"
        if not candidate.exists():
            return candidate
        idx += 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Detect Obsidian vaults and resolve Obsidian Companion note paths."
    )
    parser.add_argument("--cwd", type=Path, default=None, help="Workspace directory to inspect")
    parser.add_argument(
        "--config",
        type=Path,
        action="append",
        default=None,
        help="Explicit obsidian.json path(s) to inspect instead of OS defaults",
    )
    parser.add_argument("--vault", type=Path, default=None, help="Explicit vault root override")
    parser.add_argument("--course", type=str, default=None, help="Course folder name")
    parser.add_argument("--title", type=str, default=None, help="Human-readable note title")
    parser.add_argument(
        "--root",
        type=str,
        default=DEFAULT_ROOT_FOLDER,
        help=f"Vault root folder for study notes (default: {DEFAULT_ROOT_FOLDER!r})",
    )
    args = parser.parse_args(argv)

    vaults = detect_vaults(cwd=args.cwd, config_paths=args.config)
    selected: str | None = (
        str(args.vault.resolve())
        if args.vault is not None
        else (vaults[0]["path"] if vaults else None)
    )

    payload: dict[str, Any] = {
        "detected": bool(vaults) or args.vault is not None,
        "vaults": vaults,
        "selected_vault": selected,
    }
    if selected is not None and args.course and args.title:
        payload["target"] = resolve_note_target(
            Path(selected),
            course=args.course,
            title=args.title,
            root_folder=args.root,
        )

    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
