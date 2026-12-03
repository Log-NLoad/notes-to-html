"""Interface-anchored tests for the Obsidian Companion pipeline (Seams 1-3)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT_SCRIPT = ROOT / "scripts" / "obsidian_vault.py"
BUILD_MD_SCRIPT = ROOT / "scripts" / "build_obsidian_md.py"
VERIFY_MD_SCRIPT = ROOT / "scripts" / "verify_obsidian_md.py"


class VaultDetectionSeamTests(unittest.TestCase):
    """Seam 1: obsidian_vault.py CLI detection, path resolution, and collision checks."""

    def _run_vault_cli(self, *args: str) -> dict:
        proc = subprocess.run(
            [sys.executable, str(VAULT_SCRIPT), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(proc.stdout)

    def test_detects_ancestor_vault_before_obsidian_json_and_orders_multi_vaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ancestor_vault = base / "WorkspaceVault"
            (ancestor_vault / ".obsidian").mkdir(parents=True)
            nested_cwd = ancestor_vault / "courses" / "signals"
            nested_cwd.mkdir(parents=True)

            older_vault = base / "OlderVault"
            (older_vault / ".obsidian").mkdir(parents=True)
            open_vault = base / "OpenVault"
            (open_vault / ".obsidian").mkdir(parents=True)

            config_path = base / "obsidian.json"
            config_path.write_text(
                json.dumps(
                    {
                        "vaults": {
                            "aaa": {"path": str(older_vault), "ts": 1000, "open": False},
                            "bbb": {"path": str(open_vault), "ts": 2000, "open": True},
                        }
                    }
                ),
                encoding="utf-8",
            )

            # Inside WorkspaceVault: ancestor vault wins over obsidian.json
            inside = self._run_vault_cli(
                "--cwd", str(nested_cwd), "--config", str(config_path)
            )
            self.assertTrue(inside["detected"])
            self.assertEqual(inside["selected_vault"], str(ancestor_vault))
            self.assertEqual(inside["vaults"][0]["source"], "ancestor")
            self.assertEqual(inside["vaults"][1]["path"], str(open_vault))
            self.assertEqual(inside["vaults"][2]["path"], str(older_vault))

            # Outside any ancestor vault: open vault in obsidian.json is selected first
            outside_cwd = base / "plain-project"
            outside_cwd.mkdir()
            outside = self._run_vault_cli(
                "--cwd", str(outside_cwd), "--config", str(config_path)
            )
            self.assertTrue(outside["detected"])
            self.assertEqual(outside["selected_vault"], str(open_vault))
            self.assertEqual(
                [v["path"] for v in outside["vaults"]],
                [str(open_vault), str(older_vault)],
            )

            # No ancestor and no vaults in config -> silent detected: false
            empty_cfg = base / "empty-obsidian.json"
            empty_cfg.write_text(json.dumps({"vaults": {}}), encoding="utf-8")
            none_found = self._run_vault_cli(
                "--cwd", str(outside_cwd), "--config", str(empty_cfg)
            )
            self.assertFalse(none_found["detected"])
            self.assertEqual(none_found["vaults"], [])
            self.assertIsNone(none_found["selected_vault"])

    def test_resolves_sanitized_target_path_collision_and_existing_course_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "MyVault"
            course_dir = vault / "Study Notes" / "Signals & Systems"
            course_dir.mkdir(parents=True)
            (course_dir / "S01 - Intro.md").write_text("# Intro\n", encoding="utf-8")
            (course_dir / "S03 - RC Filter Part 1.md").write_text("# Old\n", encoding="utf-8")

            # New Persian note with invalid filename chars sanitized
            res = self._run_vault_cli(
                "--vault",
                str(vault),
                "--config",
                str(Path(tmp) / "nonexistent.json"),
                "--course",
                "Signals & Systems",
                "--title",
                "جلسه ۰۳: فیلتر / پایین‌گذر?",
            )
            target = res["target"]
            self.assertFalse(target["exists"])
            self.assertEqual(
                target["relative_path"],
                "Study Notes/Signals & Systems/جلسه ۰۳ فیلتر پایین‌گذر.md",
            )
            self.assertEqual(
                target["existing_notes"],
                ["S01 - Intro", "S03 - RC Filter Part 1"],
            )

            # Existing note triggers collision flag
            colliding = self._run_vault_cli(
                "--vault",
                str(vault),
                "--config",
                str(Path(tmp) / "nonexistent.json"),
                "--course",
                "Signals & Systems",
                "--title",
                "S03 - RC Filter Part 1",
            )
            self.assertTrue(colliding["target"]["exists"])


class BuildObsidianMarkdownSeamTests(unittest.TestCase):
    """Seam 2: build_obsidian_md.py CLI conversion, SVG extraction, and collision handling."""

    def _run_build_md(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(BUILD_MD_SCRIPT), *args],
            capture_output=True,
            text=True,
            check=check,
        )

    def test_converts_guide_fragment_with_minimal_frontmatter_math_callouts_svg_and_widgets(self) -> None:
        fragment = """
<style>.custom-box { color: red; }</style>
<div class="tab-panel" id="tab-summary" data-tab-label="خلاصه مفاهیم">
  <div class="custom-tier3-wrapper">
    <p>فیلتر پایین‌گذر با فرکانس قطع <span class="math-inline" dir="ltr">\\(\\omega_c = \\frac{1}{RC}\\)</span> و شرط <span class="math-inline" dir="ltr">\\(0 &lt; \\omega &lt; \\omega_c\\)</span>.</p>
    <div class="formula-block">\\[H(j\\omega) = \\frac{1}{1 + j\\omega RC}\\]</div>
  </div>
  <div class="note-box">
    <p>نکته بیرونی</p>
    <div class="warning-box"><p>هشدار درونی</p></div>
  </div>
  <p>متن بعد از کال‌اوت تو در تو</p>
  <div class="diagram-box">
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60">
      <line x1="10" y1="30" x2="90" y2="30" stroke="var(--text)" stroke-width="2"/>
      <text x="50" y="20" fill="var(--accent, #2563eb)">RC</text>
    </svg>
  </div>
  <script>window.StudyEngine && console.log("interactive widget");</script>
</div>
<div class="tab-panel" id="tab-practice" data-tab-label="تمرین">
  <p><strong>مسئله ۱:</strong> مقدار بهره در فرکانس قطع چیست؟</p>
  <details class="solution">
    <summary>نمایش راه‌حل</summary>
    <p>در فرکانس قطع داریم:</p>
    <div class="formula-block">\\[|H(j\\omega_c)| = \\frac{1}{\\sqrt{2}}\\]</div>
  </details>
</div>
"""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vault = base / "Vault"
            (vault / ".obsidian").mkdir(parents=True)
            frag = base / "fragment.html"
            frag.write_text(fragment, encoding="utf-8")
            html_out = base / "guides" / "rc-filter.html"
            html_out.parent.mkdir(parents=True)
            html_out.write_text("<html></html>", encoding="utf-8")

            proc = self._run_build_md(
                "--input", str(frag),
                "--vault", str(vault),
                "--course", "Signals",
                "--title", "S03 - RC Filter",
                "--mode", "guide",
                "--html-path", str(html_out),
            )
            result = json.loads(proc.stdout)
            note_path = Path(result["note_path"])
            self.assertTrue(note_path.is_file())
            self.assertEqual(
                result["relative_path"], "Study Notes/Signals/S03 - RC Filter.md"
            )

            md = note_path.read_text(encoding="utf-8")
            # Variant B minimal frontmatter (no cssclasses, no source_html in YAML)
            self.assertTrue(md.startswith("---\n"))
            self.assertIn('title: "S03 - RC Filter"', md)
            self.assertIn('course: "Signals"', md)
            self.assertIn("mode: guide", md)
            self.assertNotIn("cssclasses:", md)
            self.assertNotIn("source_html:", md)
            # Top callout HTML back-link
            self.assertIn("> [!abstract]", md)
            self.assertIn(html_out.resolve().as_uri(), md)
            # Flattened guide tabs
            self.assertIn("## خلاصه مفاهیم", md)
            self.assertIn("## تمرین", md)
            # Normalized inline & display math (including HTML-escaped &lt; inside math)
            self.assertIn("$\\omega_c = \\frac{1}{RC}$", md)
            self.assertIn("$0 < \\omega < \\omega_c$", md)
            self.assertIn("$$\nH(j\\omega) = \\frac{1}{1 + j\\omega RC}\n$$", md)
            # Nested callout preserves subsequent document content
            self.assertIn("متن بعد از کال‌اوت تو در تو", md)
            # Collapsible solution callout with > $$ prefixes
            self.assertIn("> [!example]- نمایش راه‌حل", md)
            self.assertIn("> $$\n> |H(j\\omega_c)| = \\frac{1}{\\sqrt{2}}\n> $$", md)
            # Interactive widget replaced with callout, no leaked style/script/div
            self.assertIn("> [!info] Interactive Widget", md)
            self.assertNotIn("<script", md)
            self.assertNotIn("<style", md)
            self.assertNotIn("<div", md)
            # Extracted SVG in sibling attachments/ with resolved vars & dark media query
            self.assertEqual(len(result["extracted_svgs"]), 1)
            svg_path = Path(result["extracted_svgs"][0])
            self.assertTrue(svg_path.is_file())
            self.assertEqual(svg_path.parent.name, "attachments")
            self.assertIn(f"![[{svg_path.name}]]", md)
            svg_text = svg_path.read_text(encoding="utf-8")
            self.assertNotIn("var(--", svg_text)
            self.assertIn("@media (prefers-color-scheme: dark)", svg_text)

    def test_collision_modes_protect_existing_notes_isolate_new_svgs_and_clean_stale_svgs(self) -> None:
        two_svgs_html = """
<p>Version 1</p>
<svg viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>
<svg viewBox="0 0 10 10"><rect x="1" y="1" width="8" height="8"/></svg>
<table><thead><tr><th>Qty</th><th>Unit</th></tr></thead><tbody><tr><td>f</td><td>Hz</td></tr></tbody></table>
"""
        one_svg_html = """
<p>Version 2</p>
<svg viewBox="0 0 10 10"><line x1="0" y1="0" x2="10" y2="10"/></svg>
"""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vault = base / "Vault"
            (vault / ".obsidian").mkdir(parents=True)
            frag1 = base / "v1.html"
            frag2 = base / "v2.html"
            frag1.write_text(two_svgs_html, encoding="utf-8")
            frag2.write_text(one_svg_html, encoding="utf-8")
            html_out = base / "notes.html"
            html_out.write_text("<html></html>", encoding="utf-8")

            common = [
                "--vault", str(vault),
                "--course", "Physics",
                "--title", "S01 - Waves",
                "--mode", "notes",
                "--html-path", str(html_out),
            ]
            # Initial write -> 2 SVGs + GFM table
            r1 = json.loads(self._run_build_md("--input", str(frag1), *common).stdout)
            v1_note = Path(r1["note_path"])
            v1_svgs = [Path(p) for p in r1["extracted_svgs"]]
            self.assertEqual(len(v1_svgs), 2)
            self.assertIn("| Qty | Unit |", v1_note.read_text(encoding="utf-8"))

            # Default (--on-collision error) refuses to overwrite
            err_proc = self._run_build_md("--input", str(frag2), *common, check=False)
            self.assertNotEqual(err_proc.returncode, 0)
            self.assertIn("Version 1", v1_note.read_text(encoding="utf-8"))

            # --on-collision new creates "S01 - Waves (2).md" with isolated SVG prefix
            r_new = json.loads(
                self._run_build_md("--input", str(frag2), "--on-collision", "new", *common).stdout
            )
            new_note = Path(r_new["note_path"])
            self.assertEqual(new_note.name, "S01 - Waves (2).md")
            new_svg = Path(r_new["extracted_svgs"][0])
            self.assertNotEqual(new_svg.name, v1_svgs[0].name)
            self.assertTrue(v1_svgs[0].is_file())
            self.assertTrue(v1_svgs[1].is_file())
            self.assertIn("<circle", v1_svgs[0].read_text(encoding="utf-8"))

            # --on-collision overwrite replaces v1 note and cleans stale fig-02.svg
            r_over = json.loads(
                self._run_build_md("--input", str(frag2), "--on-collision", "overwrite", *common).stdout
            )
            self.assertEqual(Path(r_over["note_path"]), v1_note)
            self.assertIn("Version 2", v1_note.read_text(encoding="utf-8"))
            self.assertEqual(len(r_over["extracted_svgs"]), 1)
            self.assertTrue(v1_svgs[0].is_file())
            self.assertFalse(v1_svgs[1].exists())
            # The "new" sibling SVG is still intact
            self.assertTrue(new_svg.is_file())

    def test_normalizes_extracted_svg_dimensions_and_resolves_all_study_shell_tokens(self) -> None:
        fragment = """
<div class="diagram-box">
  <svg viewBox="0 0 320 150">
    <defs>
      <marker id="arr-test" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
        <path d="M0 0 L10 5 L0 10 Z" fill="var(--primary)"/>
      </marker>
    </defs>
    <circle cx="80" cy="75" r="14" fill="var(--danger-soft)" stroke="var(--danger)"/>
    <circle cx="240" cy="75" r="14" fill="var(--primary-soft)" stroke="var(--primary)"/>
    <text x="160" y="30" fill="var(--heading)">Title</text>
    <line x1="94" y1="75" x2="226" y2="75" stroke="var(--warn)" marker-end="url(#arr-test)"/>
  </svg>
</div>
<div class="diagram-box">
  <svg viewBox="0 0 1200 600">
    <rect x="20" y="20" width="1160" height="560" fill="var(--surface-2)" stroke="var(--accent)"/>
  </svg>
</div>
"""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vault = base / "Vault"
            (vault / ".obsidian").mkdir(parents=True)
            frag = base / "frag.html"
            frag.write_text(fragment, encoding="utf-8")
            html_out = base / "notes.html"
            html_out.write_text("<html></html>", encoding="utf-8")

            res = json.loads(
                self._run_build_md(
                    "--input", str(frag),
                    "--vault", str(vault),
                    "--course", "Physics",
                    "--title", "S01 - Sizing",
                    "--mode", "notes",
                    "--html-path", str(html_out),
                ).stdout
            )
            small_svg = Path(res["extracted_svgs"][0]).read_text(encoding="utf-8")
            wide_svg = Path(res["extracted_svgs"][1]).read_text(encoding="utf-8")

            # Standalone SVG XML must preserve camelCase attributes (HTMLParser lowercases them)
            self.assertIn('viewBox="0 0 320 150"', small_svg)
            self.assertIn('refX="8"', small_svg)
            self.assertIn('refY="5"', small_svg)
            self.assertIn('markerWidth="6"', small_svg)
            self.assertIn('markerHeight="6"', small_svg)
            # Small 320x150 viewBox scaled up proportionally to 560x262 (round-half-to-even of 262.5)
            self.assertIn('width="560"', small_svg)
            self.assertIn('height="262"', small_svg)
            # Soft fills & heading resolved to true light tokens, not #1e293b fallback
            self.assertIn('fill="#fee2e2"', small_svg)
            self.assertIn('fill="#dbeafe"', small_svg)
            self.assertIn('fill="#0f172a"', small_svg)
            self.assertIn('stroke="#b45309"', small_svg)
            self.assertNotIn("var(--", small_svg)

            # Oversized 1200x600 viewBox capped proportionally to 680x340
            self.assertIn('viewBox="0 0 1200 600"', wide_svg)
            self.assertIn('width="680"', wide_svg)
            self.assertIn('height="340"', wide_svg)
            self.assertIn('fill="#f0f4fa"', wide_svg)


class VerifyObsidianMarkdownSeamTests(unittest.TestCase):
    """Seam 3: verify_obsidian_md.py CLI two-tier blocking/advisory verification gate."""

    def _run_verify(
        self,
        note_path: Path,
        *extra_args: str,
        prose_check: bool = False,
    ) -> subprocess.CompletedProcess:
        cmd = [sys.executable, str(VERIFY_MD_SCRIPT)]
        if not prose_check:
            cmd.append("--no-prose-check")
        cmd.extend([*extra_args, str(note_path)])
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_valid_companion_passes_and_blocking_invariants_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            course_dir = Path(tmp) / "Study Notes" / "Signals"
            att = course_dir / "attachments"
            att.mkdir(parents=True)
            (att / "good-fig-01.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="#2563eb"/></svg>\n',
                encoding="utf-8",
            )
            good_md = course_dir / "Good Note.md"
            good_md.write_text(
                "---\n"
                'title: "Good Note"\n'
                'course: "Signals"\n'
                "mode: notes\n"
                "tags:\n"
                "  - study-notes\n"
                "---\n\n"
                "# Good Note\n\n"
                "Inline $x + y = z$ and display:\n\n"
                "$$\nH(s) = \\frac{1}{s+1}\n$$\n\n"
                "![[good-fig-01.svg]]\n",
                encoding="utf-8",
            )
            ok = self._run_verify(good_md)
            self.assertEqual(ok.returncode, 0, msg=ok.stdout + ok.stderr)
            self.assertIn("PASSED", ok.stdout)

            # Broken note: unbalanced math, leaked <script>, missing asset, var(--) in SVG
            (att / "bad-fig-01.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"><line stroke="var(--text)"/></svg>\n',
                encoding="utf-8",
            )
            bad_md = course_dir / "Bad Note.md"
            bad_md.write_text(
                "---\n"
                'title: "Bad Note"\n'
                "---\n\n"
                "Broken math $a + b\n\n"
                "<script>alert(1)</script>\n\n"
                "![[missing-fig.svg]]\n"
                "![[bad-fig-01.svg]]\n",
                encoding="utf-8",
            )
            fail = self._run_verify(bad_md)
            self.assertNotEqual(fail.returncode, 0)
            combined = fail.stdout + fail.stderr
            self.assertIn("frontmatter", combined.lower())
            self.assertIn("math", combined.lower())
            self.assertIn("<script", combined.lower())
            self.assertIn("missing-fig.svg", combined)
            self.assertIn("var(--", combined)

    def test_advisory_warnings_exit_zero_by_default_and_fail_under_strict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            note = Path(tmp) / "Warn Note.md"
            note.write_text(
                "---\n"
                'title: "Warn Note"\n'
                'course: "Math"\n'
                "mode: guide\n"
                "tags:\n"
                "  - study-notes\n"
                "---\n\n"
                "# Warn Note\n\n"
                "Uses KaTeX-only macro $\\htmlClass{foo}{x}$ and RTL math $\\text{سلام}$.\n\n"
                "> [!example]- Solution\n"
                "> Step 1:\n"
                "> $$\n"
                "x = 1\n"
                "$$\n",
                encoding="utf-8",
            )
            advisory = self._run_verify(note)
            self.assertEqual(advisory.returncode, 0, msg=advisory.stdout + advisory.stderr)
            self.assertIn("PASSED WITH WARNINGS", advisory.stdout)
            self.assertIn("htmlClass", advisory.stdout)
            self.assertIn("RTL", advisory.stdout)
            self.assertIn("missing a '> ' prefix", advisory.stdout)

            strict = self._run_verify(note, "--strict")
            self.assertNotEqual(strict.returncode, 0)

    def test_converted_output_from_build_obsidian_md_passes_strict_verification(self) -> None:
        fragment = """
<h2>مقدمه</h2>
<p>مقدار انرژی <span class="math-inline" dir="ltr">\\(E = mc^2\\)</span> است.</p>
<div class="diagram-box">
  <svg viewBox="0 0 80 40"><line x1="5" y1="20" x2="75" y2="20" stroke="var(--text)"/></svg>
</div>
<details class="solution">
  <summary>پاسخ</summary>
  <p>رابطه اصلی:</p>
  <div class="formula-block">\\[E^2 = (pc)^2 + (mc^2)^2\\]</div>
</details>
"""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vault = base / "Vault"
            (vault / ".obsidian").mkdir(parents=True)
            frag = base / "frag.html"
            frag.write_text(fragment, encoding="utf-8")
            html_out = base / "notes" / "relativity.html"
            html_out.parent.mkdir(parents=True)
            html_out.write_text("<html></html>", encoding="utf-8")

            built = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_MD_SCRIPT),
                    "--input", str(frag),
                    "--vault", str(vault),
                    "--course", "Physics",
                    "--title", "S02 - Relativity",
                    "--mode", "notes",
                    "--html-path", str(html_out),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            note_path = Path(json.loads(built.stdout)["note_path"])
            verified = self._run_verify(note_path, "--strict")
            self.assertEqual(verified.returncode, 0, msg=verified.stdout + verified.stderr)
            self.assertIn("PASSED", verified.stdout)

    def test_prose_companion_hook_absent_skip_opt_out_and_advisory_strict_promotion(self) -> None:
        if str(ROOT / "scripts") not in sys.path:
            sys.path.insert(0, str(ROOT / "scripts"))
        import verify_obsidian_md

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            note = base / "Clean Note.md"
            note.write_text(
                "---\n"
                'title: "Clean Note"\n'
                'course: "Signals"\n'
                "mode: notes\n"
                "---\n\n"
                "# Clean Note\n\n"
                "Voltage and current follow $V = IR$.\n",
                encoding="utf-8",
            )

            empty_root = base / "empty-skills"
            empty_root.mkdir()
            missing_cli = base / "missing" / "clean_prose.py"

            # Absent via empty skill root -> silent skip, passes --strict
            res_empty = self._run_verify(
                note, "--strict", "--prose-skill-root", str(empty_root), prose_check=True
            )
            self.assertEqual(res_empty.returncode, 0, msg=res_empty.stdout + res_empty.stderr)
            self.assertIn("PASSED (0 errors, 0 warnings)", res_empty.stdout)

            # Absent via nonexistent injectable CLI -> silent skip, passes --strict
            res_missing = self._run_verify(
                note, "--strict", "--prose-cli", str(missing_cli), prose_check=True
            )
            self.assertEqual(res_missing.returncode, 0, msg=res_missing.stdout + res_missing.stderr)
            self.assertIn("PASSED (0 errors, 0 warnings)", res_missing.stdout)

            # Auto-detected skill stub emitting surface diff + prose warning -> advisory only, fails --strict
            skill_root = base / "skills"
            stub_cli = skill_root / "clean-prose" / "scripts" / "clean_prose.py"
            stub_cli.parent.mkdir(parents=True)
            stub_cli.write_text(
                "import json, sys\n"
                "payload = {\n"
                "  'changed': True,\n"
                "  'surface_diff_count': 1,\n"
                "  'surface_diffs': [{'line': 8, 'before': 'كتاب', 'after': 'کتاب'}],\n"
                "  'warnings': [{'code': 'PROSE_EN_CLICHE', 'line': 8, 'message': 'Avoid cliche.', 'guidance': 'Be direct.'}],\n"
                "  'exit_code': 1,\n"
                "}\n"
                "print(json.dumps(payload, ensure_ascii=False))\n"
                "sys.exit(1)\n",
                encoding="utf-8",
            )

            advisory = self._run_verify(
                note, "--prose-skill-root", str(skill_root), prose_check=True
            )
            self.assertEqual(advisory.returncode, 0, msg=advisory.stdout + advisory.stderr)
            self.assertIn("PASSED WITH WARNINGS", advisory.stdout)
            self.assertIn("1 unnormalized surface diff(s)", advisory.stdout)
            self.assertIn("PROSE_EN_CLICHE", advisory.stdout)
            self.assertNotIn("ERROR:", advisory.stdout)

            strict = self._run_verify(
                note, "--strict", "--prose-skill-root", str(skill_root), prose_check=True
            )
            self.assertEqual(strict.returncode, 1)
            self.assertIn("[strict]", strict.stdout)
            self.assertIn("PROSE_EN_CLICHE", strict.stdout)

            # Opt-out via CLI --no-prose-check and Python API prose_check=False
            opt_out_cli = self._run_verify(
                note, "--strict", "--prose-cli", str(stub_cli), prose_check=False
            )
            self.assertEqual(opt_out_cli.returncode, 0, msg=opt_out_cli.stdout + opt_out_cli.stderr)
            self.assertIn("PASSED (0 errors, 0 warnings)", opt_out_cli.stdout)

            api_report = verify_obsidian_md.verify_markdown(
                note, prose_check=False, prose_cli=stub_cli
            )
            self.assertEqual(api_report.errors, ())
            self.assertEqual(api_report.warnings, ())

    def test_prose_companion_hook_live_end_to_end_obsidian_integration(self) -> None:
        if str(ROOT / "scripts") not in sys.path:
            sys.path.insert(0, str(ROOT / "scripts"))
        import prose_companion

        info = prose_companion.discover_prose_companion(skill_roots=[ROOT.parent])
        if not info["installed"] or not info["cli_path"]:
            self.skipTest("sibling clean-prose repository is not present")
        live_cli = Path(info["cli_path"])

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            clean_note = base / "Clean Persian Companion.md"
            clean_note.write_text(
                "---\n"
                'title: "فیلتر پایین‌گذر RC"\n'
                'course: "Signals"\n'
                "mode: notes\n"
                "---\n\n"
                "# فیلتر پایین‌گذر RC\n\n"
                "مدار فیلتر پایین‌گذر (Low-Pass Filter) سیگنال‌های فرکانس بالا را تضعیف می‌کند و فرکانس قطع آن برابر $f_c = \\dfrac{1}{2 \\pi R C}$ است.\n\n"
                "> [!example]- محاسبه پاسخ\n"
                "> مسئله‌ای که در جلسه 3 بررسی می‌شود با رابطه زیر حل می‌شود:\n"
                "> $$\n"
                "> H(j\\omega) = \\dfrac{1}{1 + j\\omega R C}\n"
                "> $$\n",
                encoding="utf-8",
            )
            res_clean = self._run_verify(
                clean_note, "--strict", "--prose-cli", str(live_cli), prose_check=True
            )
            self.assertEqual(res_clean.returncode, 0, msg=res_clean.stdout + res_clean.stderr)
            self.assertIn("PASSED (0 errors, 0 warnings)", res_clean.stdout)

            dirty_note = base / "Dirty Companion.md"
            dirty_note.write_text(
                "---\n"
                'title: "Dirty Note"\n'
                'course: "Signals"\n'
                "mode: notes\n"
                "---\n\n"
                "# Dirty Note\n\n"
                "> [!note] نکته جلسه\n"
                "> در جلسه ۱۲ كتاب ها بررسی می شود.\n\n"
                "We delve into the circuit equations to compute $V = IR$.\n",
                encoding="utf-8",
            )
            res_warn = self._run_verify(
                dirty_note, "--prose-cli", str(live_cli), prose_check=True
            )
            self.assertEqual(res_warn.returncode, 0, msg=res_warn.stdout + res_warn.stderr)
            self.assertIn("PASSED WITH WARNINGS", res_warn.stdout)
            self.assertIn("[clean-prose]", res_warn.stdout)
            self.assertIn("unnormalized surface diff(s)", res_warn.stdout)
            self.assertIn("PROSE_EN_CLICHE", res_warn.stdout)

            res_strict = self._run_verify(
                dirty_note, "--strict", "--prose-cli", str(live_cli), prose_check=True
            )
            self.assertEqual(res_strict.returncode, 1)
            self.assertIn("[strict]", res_strict.stdout)


if __name__ == "__main__":
    unittest.main()
