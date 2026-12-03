"""Interface-anchored tests for Prose Companion discovery (Seam 4)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DISCOVERY_SCRIPT = ROOT / "scripts" / "prose_companion.py"
CANONICAL_CLONE_URL = "https://github.com/Log-NLoad/clean-prose.git"


class ProseCompanionDiscoverySeamTests(unittest.TestCase):
    """Seam 4: prose_companion.py CLI discovery across injectable temporary skill roots."""

    def _run_discovery_cli(self, *args: str) -> dict:
        proc = subprocess.run(
            [sys.executable, str(DISCOVERY_SCRIPT), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)

    def _make_fake_skill(self, skill_dir: Path) -> Path:
        cli_file = skill_dir / "scripts" / "clean_prose.py"
        cli_file.parent.mkdir(parents=True, exist_ok=True)
        cli_file.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
        return cli_file

    def test_reports_missing_when_absent_or_incomplete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skills_root = Path(tmp) / "skills"
            skills_root.mkdir()

            missing = self._run_discovery_cli("--skill-root", str(skills_root))
            self.assertFalse(missing["installed"])
            self.assertIsNone(missing["skill_dir"])
            self.assertIsNone(missing["cli_path"])
            self.assertEqual(missing["clone_url"], CANONICAL_CLONE_URL)
            self.assertEqual(
                missing["suggested_install_dir"],
                str((skills_root / "clean-prose").resolve()),
            )
            self.assertEqual(missing["searched_roots"], [str(skills_root.resolve())])

            # Directory without scripts/clean_prose.py is not a valid installation
            (skills_root / "clean-prose").mkdir()
            incomplete = self._run_discovery_cli("--skill-root", str(skills_root))
            self.assertFalse(incomplete["installed"])
            self.assertIsNone(incomplete["skill_dir"])
            self.assertIsNone(incomplete["cli_path"])

    def test_detects_direct_installation_in_skill_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skills_root = Path(tmp) / "skills"
            cli_file = self._make_fake_skill(skills_root / "clean-prose")

            found = self._run_discovery_cli("--skill-root", str(skills_root))
            self.assertTrue(found["installed"])
            self.assertEqual(
                found["skill_dir"], str((skills_root / "clean-prose").resolve())
            )
            self.assertEqual(found["cli_path"], str(cli_file.resolve()))
            self.assertEqual(found["clone_url"], CANONICAL_CLONE_URL)
            self.assertEqual(
                found["suggested_install_dir"],
                str((skills_root / "clean-prose").resolve()),
            )

    def test_resolves_symlinks_and_handles_broken_or_cyclic_symlinks_safely(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            real_repo = base / "repos" / "clean-prose"
            real_cli = self._make_fake_skill(real_repo)

            harness_skills = base / "harness" / "skills"
            harness_skills.mkdir(parents=True)
            (harness_skills / "clean-prose").symlink_to(real_repo)

            found = self._run_discovery_cli("--skill-root", str(harness_skills))
            self.assertTrue(found["installed"])
            self.assertEqual(found["skill_dir"], str(real_repo.resolve()))
            self.assertEqual(found["cli_path"], str(real_cli.resolve()))

            # Broken symlink -> safely reported as missing
            broken_root = base / "broken-root"
            broken_root.mkdir()
            (broken_root / "clean-prose").symlink_to(base / "does-not-exist")
            broken = self._run_discovery_cli("--skill-root", str(broken_root))
            self.assertFalse(broken["installed"])
            self.assertIsNone(broken["skill_dir"])
            self.assertIsNone(broken["cli_path"])

            # Symlink loop -> safely reported as missing without crashing
            loop_root = base / "loop-root"
            loop_root.mkdir()
            loop_link = loop_root / "clean-prose"
            loop_link.symlink_to(loop_link)
            looped = self._run_discovery_cli("--skill-root", str(loop_root))
            self.assertFalse(looped["installed"])
            self.assertIsNone(looped["skill_dir"])
            self.assertIsNone(looped["cli_path"])

    def test_multi_root_precedence_deduplication_and_suggested_install_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            nonexistent_root = base / "not-created-yet"
            empty_root = base / "empty-skills"
            empty_root.mkdir()

            first_installed_root = base / "first-installed"
            first_cli = self._make_fake_skill(first_installed_root / "clean-prose")

            second_installed_root = base / "second-installed"
            self._make_fake_skill(second_installed_root / "clean-prose")

            # Missing across multiple roots: suggests first existing root over nonexistent root
            missing_multi = self._run_discovery_cli(
                "--skill-root",
                str(nonexistent_root),
                "--skill-root",
                str(empty_root),
                "--skill-root",
                str(empty_root),
            )
            self.assertFalse(missing_multi["installed"])
            self.assertEqual(
                missing_multi["suggested_install_dir"],
                str((empty_root / "clean-prose").resolve()),
            )
            self.assertEqual(
                missing_multi["searched_roots"],
                [str(nonexistent_root.resolve()), str(empty_root.resolve())],
            )

            # All nonexistent roots: falls back to first candidate root
            all_nonexistent = self._run_discovery_cli(
                "--skill-root",
                str(nonexistent_root),
            )
            self.assertFalse(all_nonexistent["installed"])
            self.assertEqual(
                all_nonexistent["suggested_install_dir"],
                str((nonexistent_root / "clean-prose").resolve()),
            )

            # Multiple installed roots: first root in search order wins deterministically
            found_multi = self._run_discovery_cli(
                "--skill-root",
                str(nonexistent_root),
                "--skill-root",
                str(empty_root),
                "--skill-root",
                str(first_installed_root),
                "--skill-root",
                str(second_installed_root),
            )
            self.assertTrue(found_multi["installed"])
            self.assertEqual(
                found_multi["skill_dir"],
                str((first_installed_root / "clean-prose").resolve()),
            )
            self.assertEqual(found_multi["cli_path"], str(first_cli.resolve()))
            self.assertEqual(
                found_multi["suggested_install_dir"],
                str((empty_root / "clean-prose").resolve()),
            )


if __name__ == "__main__":
    unittest.main()
