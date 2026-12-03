"""Interface-anchored test suite for notes-to-html bundler, verifier, and Study Engine."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_SCRIPT = ROOT / "scripts" / "build_html.py"
VERIFY_SCRIPT = ROOT / "scripts" / "verify_html.py"
DOM_HARNESS = ROOT / "tests" / "dom_harness.js"
SKILL_MD = ROOT / "SKILL.md"
CONTRACT_MD = ROOT / "references" / "html-contract.md"

if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import verify_html  # noqa: E402


class SkillTestBase(unittest.TestCase):
    """Shared helpers crossing the public build/verify CLI and Node DOM runtime seams."""

    def build_html(
        self,
        fragment: str,
        *,
        title: str,
        subtitle: str,
        lang: str,
        mode: str,
        direction: str | None = None,
    ) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            frag_path = tmp_dir / "fragment.html"
            out_path = tmp_dir / "output.html"
            frag_path.write_text(fragment, encoding="utf-8")
            cmd = [
                sys.executable,
                str(BUILD_SCRIPT),
                "--input",
                str(frag_path),
                "--output",
                str(out_path),
                "--title",
                title,
                "--subtitle",
                subtitle,
                "--lang",
                lang,
                "--mode",
                mode,
            ]
            if direction is not None:
                cmd.extend(["--dir", direction])
            subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
            )
            return out_path.read_text(encoding="utf-8")

    def build_and_verify(
        self,
        fragment: str,
        *,
        title: str,
        subtitle: str,
        lang: str,
        mode: str,
        strict: bool = False,
        prose_check: bool = False,
        prose_cli: Path | None = None,
        prose_skill_roots: list[Path] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        built = self.build_html(
            fragment,
            title=title,
            subtitle=subtitle,
            lang=lang,
            mode=mode,
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "output.html"
            out_path.write_text(built, encoding="utf-8")
            cmd = [sys.executable, str(VERIFY_SCRIPT)]
            if strict:
                cmd.append("--strict")
            if not prose_check:
                cmd.append("--no-prose-check")
            if prose_cli is not None:
                cmd.extend(["--prose-cli", str(prose_cli)])
            if prose_skill_roots is not None:
                for root in prose_skill_roots:
                    cmd.extend(["--prose-skill-root", str(root)])
            cmd.append(str(out_path))
            return subprocess.run(
                cmd,
                capture_output=True,
                text=True,
            )

    def verify_report(
        self,
        built_html: str,
        *,
        prose_check: bool = False,
        prose_cli: Path | None = None,
        prose_skill_roots: list[Path] | None = None,
    ) -> verify_html.VerificationReport:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "output.html"
            out_path.write_text(built_html, encoding="utf-8")
            return verify_html.verify_file(
                out_path,
                prose_check=prose_check,
                prose_cli=prose_cli,
                prose_skill_roots=prose_skill_roots,
            )

    def assert_advisory_warning(
        self,
        fragment: str,
        expected_text: str,
        *,
        title: str = "T",
        subtitle: str = "",
        lang: str = "en",
        mode: str = "notes",
    ) -> None:
        res = self.build_and_verify(fragment, title=title, subtitle=subtitle, lang=lang, mode=mode)
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("PASSED WITH WARNINGS", res.stdout)
        self.assertIn("ADVISORY WARNINGS:", res.stderr)
        self.assertIn(expected_text, res.stderr)

        strict_res = self.build_and_verify(
            fragment, title=title, subtitle=subtitle, lang=lang, mode=mode, strict=True
        )
        self.assertEqual(strict_res.returncode, 1)
        self.assertIn("ADVISORY WARNINGS:", strict_res.stderr)
        self.assertIn(expected_text, strict_res.stderr)
        self.assertIn("VERIFICATION FAILED (strict mode)", strict_res.stderr)

    def run_dom_script(
        self,
        built_html: str,
        js_body: str,
        *,
        layout_hook_js: str = "null",
    ) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = Path(tmp) / "doc.html"
            html_path.write_text(built_html, encoding="utf-8")
            script = (
                f"const {{ loadBuiltHtml }} = require({str(DOM_HARNESS)!r});\n"
                f"const layoutHook = {layout_hook_js};\n"
                f"const {{ window, document }} = loadBuiltHtml({str(html_path)!r}, {{ layoutHook }});\n"
                f"const result = (() => {{\n{js_body}\n}})();\n"
                f"console.log(JSON.stringify(result));\n"
            )
            res = subprocess.run(["node", "-e", script], capture_output=True, text=True)
            self.assertEqual(
                res.returncode,
                0,
                msg=f"Node DOM test failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
            )
            return json.loads(res.stdout)


class HardInvariantGateTests(SkillTestBase):
    """Suite 1: Positive baselines and blocking Tier 1 Hard Invariant failures."""

    def test_persian_guide_mode_passes_verification(self) -> None:
        fragment = """
        <section id="tab-summary" class="tab-panel active">
          <article class="card searchable">
            <div class="card-header"><h2>توزیع نرمال</h2><span class="badge">فصل ۸</span></div>
            <p>احتمال <span class="tex">P(Z &lt; 1.65) = 0.9505</span> برابر این مقدار است.</p>
            <div class="formula-block tex-block">
              f(x) = \\dfrac{1}{\\sigma\\sqrt{2\\pi}} \\exp\\!\\left(-\\dfrac{(x - \\mu)^2}{2\\sigma^2}\\right)
            </div>
            <p class="exp-note">نکته: نماد <span class="tex">\\exp(u)</span> همان <span class="tex">e^u</span> است.</p>
            <table class="resp-table">
              <thead><tr><th>نماد</th><th>فرمول</th></tr></thead>
              <tbody><tr><td class="nowrap-cell" data-label="نماد">استاندارد</td><td data-label="فرمول"><span class="tex">Z = \\dfrac{X - \\mu}{\\sigma}</span></td></tr></tbody>
            </table>
          </article>
        </section>
        <section id="tab-cheat" class="tab-panel">
          <div class="cheat-grid"><div class="cheat-card searchable"><h3>قوانین</h3><div class="formula-row"><span>تبدیل</span><span class="tex">Z = \\dfrac{X-\\mu}{\\sigma}</span></div></div></div>
        </section>
        <section id="tab-qa" class="tab-panel">
          <div class="qa-toolbar">
            <div class="filter-group"><button class="filter-btn active" data-qfilter="all">همه</button></div>
            <div class="filter-group"><span id="quizScore" class="quiz-score" data-label="تسلط">تسلط: 0 / 1</span></div>
          </div>
          <div class="qa-section" data-qtype="calc">
            <div class="qa-item searchable">
              <div class="qa-top"><div class="qa-q">مقدار <span class="tex">Z</span> را بیابید.</div></div>
              <button class="toggle-ans-btn" type="button" onclick="toggleAnswer(this)">نمایش پاسخ</button>
              <div class="qa-a ans-hidden"><p>داریم <span class="tex">Z = 0.5</span> است.</p></div>
            </div>
          </div>
        </section>
        """
        res = self.build_and_verify(
            fragment, title="آمار مهندسی", subtitle="فصل ۸", lang="fa", mode="guide"
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED", res.stdout)

    def test_english_notes_mode_passes_verification(self) -> None:
        fragment = """
        <article class="card searchable">
          <div class="card-header"><h2>Normal Distribution</h2><span class="badge">Lecture 8</span></div>
          <p>We compute <span class="tex">P(Z &lt; 1.65) = 0.9505</span>.</p>
          <div class="example-block searchable">
            <p><strong>Example 1:</strong> Standardize <span class="tex">X = 13</span>.</p>
            <details class="solution">
              <summary>Step-by-step Solution</summary>
              <div class="solution-body"><div class="formula-block tex-block">Z = \\dfrac{13 - 12}{2} = 0.5</div></div>
            </details>
          </div>
        </article>
        """
        res = self.build_and_verify(
            fragment, title="Engineering Stats", subtitle="Lecture 8", lang="en", mode="notes"
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_valid_theme_aware_svg_passes_verification(self) -> None:
        fragment = """
        <article class="card">
          <span class="tex">F = k q_1 q_2 / r^2</span>
          <div class="diagram-box">
            <svg viewBox="0 0 400 160" role="img" aria-label="Force diagram">
              <rect x="20" y="20" width="140" height="44" rx="8" fill="var(--surface-2)" stroke="var(--primary)" stroke-width="2"/>
              <text x="90" y="47" text-anchor="middle" direction="rtl" font-size="13" fill="currentColor">بار اول</text>
              <line x1="160" y1="42" x2="260" y2="42" stroke="var(--accent)" stroke-width="2"/>
              <text x="210" y="28" text-anchor="middle" direction="ltr" font-size="13" fill="var(--accent)">F12</text>
              <circle cx="300" cy="42" r="10" fill="var(--danger)"/>
              <text x="300" y="74" text-anchor="middle" direction="ltr" font-size="13" fill="var(--danger)">+q2</text>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="SVG OK", subtitle="", lang="fa", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_tier1_minimal_fragment_builds_and_passes_cleanly(self) -> None:
        fragment = """
        <section>
          <h2>Minimal Study Note</h2>
          <p>Energy conservation: <span class="tex">E = K + U</span>.</p>
          <svg viewBox="0 0 120 40" role="img" aria-label="Minimal line">
            <line x1="10" y1="20" x2="110" y2="20" stroke="currentColor" stroke-width="2" />
          </svg>
        </section>
        """
        res = self.build_and_verify(fragment, title="Tier 1", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_rejects_external_auto_loaded_resources_and_css_imports(self) -> None:
        cases = [
            ("script src", '<script src="https://cdn.example.com/lib.js"></script>'),
            ("stylesheet link", '<link rel="stylesheet" href="https://cdn.example.com/app.css" />'),
            ("protocol-relative img", '<img src="//cdn.example.com/diagram.png" alt="d" />'),
            ("iframe src", '<iframe src="https://example.com/embed"></iframe>'),
            ("source srcset", '<picture><source srcset="https://cdn.example.com/a.webp 1x" /></picture>'),
            ("comma-adjacent srcset", '<img srcset="local.png,https://cdn.example.com/b.png" alt="d" />'),
            ("video poster", '<video poster="https://cdn.example.com/thumb.jpg"></video>'),
            ("css @import", '<style>@import url("https://fonts.googleapis.com/css2?family=Inter");</style>'),
            ("css @import tight quote", '<style>@import"https://fonts.googleapis.com/css2?family=Inter";</style>'),
            ("css @import comment", '<style>@import/*c*/"https://fonts.googleapis.com/css2?family=Inter";</style>'),
            ("css url()", '<style>.bg { background-image: url(https://cdn.example.com/bg.png); }</style>'),
            ("css url() quoted space", '<style>.bg { background-image: url(" https://cdn.example.com/bg.png"); }</style>'),
            ("inline style url()", '<div style="background: url(\'https://cdn.example.com/x.png\')"></div>'),
        ]
        for label, snippet in cases:
            with self.subTest(case=label):
                fragment = f'<article class="card"><span class="tex">x = 1</span>{snippet}</article>'
                res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
                self.assertEqual(res.returncode, 1, msg=f"Expected failure for {label}; stdout={res.stdout}")
                self.assertIn("VERIFICATION FAILED:", res.stderr)

    def test_rejects_stray_ascii_control_character(self) -> None:
        fragment = '<article class="card"><span class="tex">\x0crac{1}{2}</span></article>'
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 1)
        self.assertIn("stray ASCII control", res.stderr)

    def test_rejects_rtl_inside_katex(self) -> None:
        fragment = '<article class="card"><span class="tex">x = \\text{سلام}</span></article>'
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="fa", mode="notes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("RTL/Persian", res.stderr)
        built = self.build_html(fragment, title="T", subtitle="", lang="fa", mode="notes")
        report = self.verify_report(built)
        self.assertFalse(report.passed())
        self.assertFalse(report.passed(strict=True))
        self.assertTrue(any("RTL/Persian" in err for err in report.errors))
        self.assertEqual(report.warnings, ())

    def test_rejects_unescaped_angle_bracket_in_math(self) -> None:
        for snippet in ('<span class="tex">P(Z < 1)</span>', '<span class="tex">a <template> b</span>'):
            with self.subTest(snippet=snippet):
                fragment = f'<article class="card">{snippet}</article>'
                res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
                self.assertNotEqual(res.returncode, 0)

    def test_rejects_invalid_latex_syntax(self) -> None:
        fragment = '<article class="card"><span class="tex">\\dfrac{1}{</span></article>'
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("KaTeX parse failures", res.stderr)

    def test_rejects_svg_without_viewbox(self) -> None:
        fragment = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg width="300" height="120">
              <line x1="10" y1="60" x2="290" y2="60" stroke="var(--primary)" stroke-width="2"/>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("viewBox", res.stderr)

    def test_rejects_svg_invalid_viewbox_units_and_malformed_xml(self) -> None:
        for vb_val in ("0 0 300px 120px", "0 0 0 120", "0 0 300 -10"):
            with self.subTest(viewBox=vb_val):
                bad_vb = f"""
                <article class="card">
                  <span class="tex">x = 1</span>
                  <div class="diagram-box">
                    <svg viewBox="{vb_val}">
                      <line x1="10" y1="60" x2="290" y2="60" stroke="var(--primary)"/>
                    </svg>
                  </div>
                </article>
                """
                res_vb = self.build_and_verify(bad_vb, title="T", subtitle="", lang="en", mode="notes")
                self.assertNotEqual(res_vb.returncode, 0)
                self.assertIn("viewBox", res_vb.stderr)

        bad_xml = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 300 120"><line x1="10" y1="60" x2="290" y2="60"></svg>
          </div>
        </article>
        """
        res_xml = self.build_and_verify(bad_xml, title="T", subtitle="", lang="en", mode="notes")
        self.assertNotEqual(res_xml.returncode, 0)
        self.assertIn("malformed XML", res_xml.stderr)

    def test_rejects_unclosed_svg_and_invalid_nested_svg_viewbox(self) -> None:
        unclosed_svg = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 200 100"><rect x="10" y="10" width="50" height="30" fill="var(--primary)"/>
          </div>
        </article>
        """
        res_unclosed = self.build_and_verify(unclosed_svg, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res_unclosed.returncode, 1)
        self.assertIn("malformed XML", res_unclosed.stderr)

        bad_nested_vb = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 300 120">
              <svg x="10" y="10" viewBox="0 0 80px 80px">
                <circle cx="40" cy="40" r="20" fill="var(--primary)"/>
              </svg>
            </svg>
          </div>
        </article>
        """
        res_nested_vb = self.build_and_verify(bad_nested_vb, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res_nested_vb.returncode, 1)
        self.assertIn("viewBox", res_nested_vb.stderr)

    def test_rejects_svg_unresolved_url_and_use_id_references(self) -> None:
        missing_marker = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 200 100">
              <line x1="10" y1="50" x2="180" y2="50" stroke="var(--primary)" marker-end="url(#missing-arr)"/>
            </svg>
          </div>
        </article>
        """
        res_marker = self.build_and_verify(missing_marker, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res_marker.returncode, 1)
        self.assertIn("#missing-arr", res_marker.stderr)

        missing_use = """
        <article class="card">
          <div id="html-only-id">not an svg target</div>
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 200 100">
              <style>.bad-ref { fill: url(#missing-grad); }</style>
              <use xlink:href="#html-only-id" x="10" y="10"/>
              <line x1="10" y1="50" x2="180" y2="50" style="marker-end: url(#missing-style-arr)"/>
              <rect class="bad-ref" x="10" y="10" width="20" height="20"/>
            </svg>
          </div>
        </article>
        """
        res_use = self.build_and_verify(missing_use, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res_use.returncode, 1)
        self.assertIn("#html-only-id", res_use.stderr)
        self.assertIn("#missing-style-arr", res_use.stderr)
        self.assertIn("#missing-grad", res_use.stderr)

    def test_rejects_invalid_javascript_syntax_in_executable_scripts_including_math_free_docs(self) -> None:
        bad_classic = """
        <article class="card">
          <span class="tex">x = 1</span>
          <script>const broken = (;</script>
        </article>
        """
        res_classic = self.build_and_verify(bad_classic, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res_classic.returncode, 1)
        self.assertIn("JavaScript syntax error", res_classic.stderr)

        bad_math_free = """
        <article class="card">
          <h2>History Timeline</h2>
          <p>No math equations here.</p>
          <script>function oops( { return 1; }</script>
        </article>
        """
        res_math_free = self.build_and_verify(bad_math_free, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res_math_free.returncode, 1)
        self.assertIn("JavaScript syntax error", res_math_free.stderr)

        bad_module = """
        <article class="card">
          <span class="tex">x = 1</span>
          <script type="module">export const x = ;</script>
        </article>
        """
        res_module = self.build_and_verify(bad_module, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res_module.returncode, 1)
        self.assertIn("JavaScript syntax error", res_module.stderr)

        valid_data_and_module = """
        <article class="card">
          <span class="tex">x = 1</span>
          <script type="application/json" id="cfg">{ "not": "js", "ok": true }</script>
          <script type="module">const v = await Promise.resolve(42); void v;</script>
        </article>
        """
        res_valid = self.build_and_verify(
            valid_data_and_module, title="T", subtitle="", lang="en", mode="notes", strict=True
        )
        self.assertEqual(res_valid.returncode, 0, msg=res_valid.stderr)


class AdvisoryLintTests(SkillTestBase):
    """Suite 2: Non-blocking Advisory Lint warnings and --strict promotion."""

    def test_verify_file_returns_pure_frozen_report_without_stdout(self) -> None:
        built = self.build_html(
            '<article class="card"><span class="tex">x = 1</span></article>',
            title="Report Test",
            subtitle="",
            lang="en",
            mode="notes",
        )
        stdout_buf = io.StringIO()
        with contextlib.redirect_stdout(stdout_buf):
            report = self.verify_report(built)
        self.assertEqual(stdout_buf.getvalue(), "")
        self.assertIsInstance(report, verify_html.VerificationReport)
        self.assertEqual(report.errors, ())
        self.assertEqual(report.warnings, ())
        self.assertTrue(report.passed())
        self.assertTrue(report.passed(strict=True))
        with self.assertRaises(AttributeError):
            report.errors = ("mutated",)  # type: ignore[misc]

    def test_warns_on_math_free_conceptual_notes(self) -> None:
        fragment = """
        <article class="card searchable">
          <div class="card-header"><h2>Cell Biology Overview</h2><span class="badge">Lecture 1</span></div>
          <p>Mitochondria synthesize ATP via oxidative phosphorylation.</p>
        </article>
        """
        self.assert_advisory_warning(fragment, "No .tex or .tex-block")

    def test_warns_on_exp_without_clarifying_note(self) -> None:
        fragment = '<article class="card"><div class="formula-block tex-block">\\exp(-x^2)</div></article>'
        self.assert_advisory_warning(fragment, "exp(u) = e^u")

    def test_warns_when_exp_and_e_power_appear_far_apart(self) -> None:
        filler = "This paragraph discusses unrelated mechanical equilibrium and boundary conditions. " * 4
        fragment = (
            f'<article class="card">'
            f'<div class="formula-block tex-block">\\exp(-x^2)</div>'
            f"<p>{filler}</p>"
            f'<p>Later in another section we integrate <span class="tex">e^t</span>.</p>'
            f"</article>"
        )
        self.assert_advisory_warning(fragment, "exp(u) = e^u")

    def test_warns_on_katex_strict_unicode_unit_symbols_with_grouped_warning(self) -> None:
        fragment = (
            '<article class="card">'
            '<p>Resistance <span class="tex">R = 10\\text{ Ω}</span> and '
            'capacitance <span class="tex">C = 4.7\\text{ μF}</span>.</p>'
            "</article>"
        )
        self.assert_advisory_warning(fragment, "KaTeX strict")
        built = self.build_html(fragment, title="T", subtitle="", lang="en", mode="notes")
        report = self.verify_report(built)
        self.assertEqual(report.errors, ())
        self.assertTrue(report.passed())
        self.assertFalse(report.passed(strict=True))
        self.assertEqual(len(report.warnings), 2)
        self.assertIn("[unknownSymbol, symbolNotInFont]", report.warnings[1])
        self.assertIn("(+1 more)", report.warnings[1])

    def test_warns_on_unicode_math_hack_in_prose(self) -> None:
        fragment = (
            '<article class="card">'
            "<p>Charge is 10⁻¹⁹ C and half is ½.</p>"
            '<span class="tex">q = 1</span>'
            "</article>"
        )
        self.assert_advisory_warning(fragment, "Unicode math")
        built = self.build_html(fragment, title="T", subtitle="", lang="en", mode="notes")
        report = self.verify_report(built)
        self.assertEqual(report.errors, ())
        self.assertEqual(len(report.warnings), 1)
        self.assertIn("4", report.warnings[0])

    def test_warns_on_svg_dark_mode_contrast_traps(self) -> None:
        cases = [
            ("hex black", '<rect x="10" y="10" width="80" height="40" fill="#000"/>'),
            ("slate near-black inline style", '<text x="70" y="45" style="fill: #0f172a">Box</text>'),
            ("named black", '<line x1="10" y1="20" x2="90" y2="20" stroke="black"/>'),
            ("rgb near-black", '<circle cx="50" cy="50" r="10" fill="rgb(15, 23, 42)"/>'),
            ("hsl near-black", '<circle cx="50" cy="50" r="10" fill="hsl(220, 40%, 8%)"/>'),
            ("hex white", '<rect x="10" y="10" width="80" height="40" fill="#ffffff"/>'),
            ("near-white slate-50", '<rect x="10" y="10" width="80" height="40" fill="#f8fafc"/>'),
            ("named white", '<text x="70" y="45" fill="white">Label</text>'),
            ("named snow", '<rect x="10" y="10" width="80" height="40" fill="snow"/>'),
        ]
        for label, body_svg in cases:
            with self.subTest(case=label):
                fragment = (
                    '<article class="card"><span class="tex">x = 1</span>'
                    f'<div class="diagram-box"><svg viewBox="0 0 200 100">{body_svg}</svg></div>'
                    "</article>"
                )
                self.assert_advisory_warning(fragment, "dark-mode contrast")

    def test_warns_on_svg_persian_text_with_ltr_direction(self) -> None:
        cases = [
            (
                "direct attribute",
                '<svg viewBox="0 0 360 120"><text x="180" y="60" text-anchor="middle" direction="ltr" font-size="13" fill="currentColor">مواد ترد (e &lt; 0.05)</text></svg>',
            ),
            (
                "inherited from svg",
                '<svg viewBox="0 0 360 120" direction="ltr"><g><text x="180" y="60" fill="currentColor">نیروی برشی</text></g></svg>',
            ),
            (
                "inherited inline style on g into tspan",
                '<svg viewBox="0 0 360 120"><g style="direction: ltr"><text x="180" y="60" fill="currentColor"><tspan>ولتاژ</tspan></text></g></svg>',
            ),
            (
                "tail text after ltr tspan inside ltr text",
                '<svg viewBox="0 0 360 120"><text x="180" y="60" direction="ltr" fill="currentColor"><tspan>V = 5V</tspan> ولت</text></svg>',
            ),
        ]
        for label, svg in cases:
            with self.subTest(case=label):
                fragment = f'<article class="card"><span class="tex">x = 1</span><div class="diagram-box">{svg}</div></article>'
                self.assert_advisory_warning(fragment, 'direction="ltr"', lang="fa")

    def test_warns_on_cross_svg_and_duplicate_referenced_svg_ids(self) -> None:
        cross_svg = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 200 100">
              <defs><marker id="shared-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="var(--primary)"/></marker></defs>
              <line x1="10" y1="50" x2="180" y2="50" stroke="var(--primary)" marker-end="url(#shared-arr)"/>
            </svg>
          </div>
          <div class="diagram-box">
            <svg viewBox="0 0 200 100">
              <line x1="10" y1="50" x2="180" y2="50" stroke="var(--primary)" marker-end="url(#shared-arr)"/>
            </svg>
          </div>
        </article>
        """
        self.assert_advisory_warning(cross_svg, "#shared-arr")

        duplicate_id = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 200 100">
              <defs><marker id="dup-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="var(--primary)"/></marker></defs>
              <line x1="10" y1="50" x2="180" y2="50" stroke="var(--primary)" marker-end="url(#dup-arr)"/>
            </svg>
          </div>
          <div class="diagram-box">
            <svg viewBox="0 0 200 100">
              <defs><marker id="dup-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="var(--accent)"/></marker></defs>
              <line x1="10" y1="50" x2="180" y2="50" stroke="var(--accent)" marker-end="url(#dup-arr)"/>
            </svg>
          </div>
        </article>
        """
        self.assert_advisory_warning(duplicate_id, "dup-arr")

    def test_warns_on_svg_multi_subpath_path_with_start_or_end_marker(self) -> None:
        direct_case = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 300 150">
              <defs><marker id="m1" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="var(--accent)"/></marker></defs>
              <path d="M20 75 L100 20 M20 75 L140 120" stroke="var(--accent)" marker-end="url(#m1)"/>
            </svg>
          </div>
        </article>
        """
        self.assert_advisory_warning(direct_case, "multi-subpath")

        inherited_case = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 300 150">
              <defs><marker id="m2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10 Z" fill="var(--accent)"/></marker></defs>
              <g style="marker-start: url(#m2)">
                <path d="M10 10 L50 10 m10 20 l40 0" stroke="var(--accent)"/>
              </g>
            </svg>
          </div>
        </article>
        """
        self.assert_advisory_warning(inherited_case, "multi-subpath")

        inherit_without_marker = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 300 150">
              <path d="M10 10 L50 10 M10 40 L50 40" stroke="var(--accent)" marker-end="inherit"/>
            </svg>
          </div>
        </article>
        """
        res_clean = self.build_and_verify(
            inherit_without_marker, title="T", subtitle="", lang="en", mode="notes", strict=True
        )
        self.assertEqual(res_clean.returncode, 0, msg=res_clean.stderr)

    def test_warns_on_svg_element_using_class_outside_local_svg_style(self) -> None:
        external_cls = """
        <style>.figure-line { fill: none; stroke: var(--muted); stroke-width: 2; }</style>
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 200 100">
              <path class="figure-line" d="M10 90 L190 10"/>
            </svg>
          </div>
        </article>
        """
        self.assert_advisory_warning(external_cls, "figure-line")

        local_cls = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 200 100">
              <style>.figure-line { fill: none; stroke: var(--muted); stroke-width: 2; }</style>
              <path class="figure-line" d="M10 90 L190 10"/>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(local_cls, title="T", subtitle="", lang="en", mode="notes", strict=True)
        self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_warns_on_half_wired_self_quiz_recall_tracker(self) -> None:
        missing_score = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="qa-section" data-qtype="desc">
            <div class="qa-item searchable">
              <div class="qa-q">Q1</div>
              <button class="toggle-ans-btn" type="button" onclick="toggleAnswer(this)">Show</button>
              <div class="qa-a ans-hidden">
                <p>A1</p>
                <div class="quiz-actions">
                  <button class="quiz-mark-btn got-it" type="button" onclick="markQuizItem(this, 'mastered')">Got it</button>
                </div>
              </div>
            </div>
          </div>
        </article>
        """
        self.assert_advisory_warning(missing_score, "quizScore")

        missing_review_filter = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="qa-toolbar">
            <div class="filter-group"><button class="filter-btn active" type="button" data-qfilter="all">All</button></div>
            <div class="filter-group"><span id="quizScore" class="quiz-score" data-label="Mastery">Mastery: 0 / 1</span></div>
          </div>
          <div class="qa-section" data-qtype="desc">
            <div class="qa-item searchable">
              <div class="qa-q">Q1</div>
              <button class="toggle-ans-btn" type="button" onclick="toggleAnswer(this)">Show</button>
              <div class="qa-a ans-hidden">
                <p>A1</p>
                <div class="quiz-actions">
                  <button class="quiz-mark-btn got-it" type="button" onclick="markQuizItem(this, 'mastered')">Got it</button>
                  <button class="quiz-mark-btn review" type="button" onclick="markQuizItem(this, 'review')">Review</button>
                </div>
              </div>
            </div>
          </div>
        </article>
        """
        self.assert_advisory_warning(missing_review_filter, "needs-review")

    def test_prose_companion_hook_silent_skip_when_absent_and_opt_out_determinism(self) -> None:
        fragment = '<article class="card"><p>Simple note with <span class="tex">x = 1</span>.</p></article>'
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            empty_root = base / "empty-skills"
            empty_root.mkdir()
            missing_cli = base / "missing" / "clean_prose.py"

            # Absent via empty skill root -> silent skip, zero warnings even under --strict
            res_empty = self.build_and_verify(
                fragment,
                title="Absent Root",
                subtitle="",
                lang="en",
                mode="notes",
                strict=True,
                prose_check=True,
                prose_skill_roots=[empty_root],
            )
            self.assertEqual(res_empty.returncode, 0, msg=res_empty.stderr)
            self.assertIn("ALL CHECKS PASSED.", res_empty.stdout)

            # Absent via nonexistent injectable CLI -> silent skip
            res_missing = self.build_and_verify(
                fragment,
                title="Missing CLI",
                subtitle="",
                lang="en",
                mode="notes",
                strict=True,
                prose_check=True,
                prose_cli=missing_cli,
            )
            self.assertEqual(res_missing.returncode, 0, msg=res_missing.stderr)
            self.assertIn("ALL CHECKS PASSED.", res_missing.stdout)

            # Stub that would emit warnings & surface diffs, suppressed by opt-out flag/API
            stub_cli = base / "stub_clean_prose.py"
            stub_cli.write_text(
                "import json, sys\n"
                "payload = {\n"
                "  'changed': True,\n"
                "  'surface_diff_count': 1,\n"
                "  'surface_diffs': [{'line': 1, 'before': 'a', 'after': 'b'}],\n"
                "  'warnings': [{'code': 'PROSE_EN_CLICHE', 'line': 1, 'message': 'Cliche', 'guidance': 'Rewrite'}],\n"
                "  'exit_code': 1,\n"
                "}\n"
                "print(json.dumps(payload))\n"
                "sys.exit(1)\n",
                encoding="utf-8",
            )
            res_opt_out = self.build_and_verify(
                fragment,
                title="Opt Out",
                subtitle="",
                lang="en",
                mode="notes",
                strict=True,
                prose_check=False,
                prose_cli=stub_cli,
            )
            self.assertEqual(res_opt_out.returncode, 0, msg=res_opt_out.stderr)
            self.assertIn("ALL CHECKS PASSED.", res_opt_out.stdout)

            built = self.build_html(fragment, title="API Opt Out", subtitle="", lang="en", mode="notes")
            api_report = self.verify_report(built, prose_check=False, prose_cli=stub_cli)
            self.assertEqual(api_report.errors, ())
            self.assertEqual(api_report.warnings, ())

    def test_prose_companion_hook_maps_surface_diffs_and_warnings_as_advisory_and_scopes_to_main(self) -> None:
        fragment = (
            '<article class="card">'
            "<p>INSIDE_MAIN_MARKER <span class=\"tex\">x = 1</span></p>"
            "</article>"
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            skill_root = base / "skills"
            stub_cli = skill_root / "clean-prose" / "scripts" / "clean_prose.py"
            stub_cli.parent.mkdir(parents=True)
            captured_path = base / "captured.txt"
            stub_cli.write_text(
                "import json, pathlib, sys\n"
                "text = sys.stdin.read()\n"
                f"pathlib.Path({str(captured_path)!r}).write_text(text, encoding='utf-8')\n"
                "payload = {\n"
                "  'changed': True,\n"
                "  'surface_diff_count': 2,\n"
                "  'surface_diffs': [\n"
                "    {'line': 10, 'before': 'كتاب', 'after': 'کتاب'},\n"
                "    {'line': 12, 'before': '۱۲', 'after': '12'},\n"
                "  ],\n"
                "  'warnings': [\n"
                "    {\n"
                "      'code': 'PROSE_EN_CLICHE',\n"
                "      'line': 11,\n"
                "      'message': 'Avoid cliché phrase.',\n"
                "      'guidance': 'State directly.',\n"
                "    }\n"
                "  ],\n"
                "  'exit_code': 1,\n"
                "}\n"
                "print(json.dumps(payload, ensure_ascii=False))\n"
                "sys.exit(1)\n",
                encoding="utf-8",
            )

            advisory = self.build_and_verify(
                fragment,
                title="OUTSIDE_HEADER_MARKER",
                subtitle="OUTSIDE_SUBTITLE_MARKER",
                lang="en",
                mode="notes",
                strict=False,
                prose_check=True,
                prose_skill_roots=[skill_root],
            )
            self.assertEqual(advisory.returncode, 0, msg=advisory.stderr)
            self.assertIn("PASSED WITH WARNINGS", advisory.stdout)
            self.assertIn("2 unnormalized surface diff(s)", advisory.stderr)
            self.assertIn("PROSE_EN_CLICHE", advisory.stderr)
            self.assertNotIn("VERIFICATION FAILED:", advisory.stderr)

            captured = captured_path.read_text(encoding="utf-8")
            self.assertIn("INSIDE_MAIN_MARKER", captured)
            self.assertIn("<main", captured)
            self.assertNotIn("OUTSIDE_HEADER_MARKER", captured)
            self.assertNotIn("OUTSIDE_SUBTITLE_MARKER", captured)
            self.assertNotIn("data:font/woff2", captured)

            strict = self.build_and_verify(
                fragment,
                title="OUTSIDE_HEADER_MARKER",
                subtitle="OUTSIDE_SUBTITLE_MARKER",
                lang="en",
                mode="notes",
                strict=True,
                prose_check=True,
                prose_skill_roots=[skill_root],
            )
            self.assertEqual(strict.returncode, 1)
            self.assertIn("strict mode", strict.stderr)
            self.assertIn("PROSE_EN_CLICHE", strict.stderr)

    def test_prose_companion_hook_live_end_to_end_html_integration(self) -> None:
        import prose_companion

        info = prose_companion.discover_prose_companion(skill_roots=[ROOT.parent])
        if not info["installed"] or not info["cli_path"]:
            self.skipTest("sibling clean-prose repository is not present")
        live_cli = Path(info["cli_path"])

        # Dirty header chrome outside <main>, clean <main> -> passes --strict cleanly
        clean_fragment = (
            '<article class="card">'
            "<p>Ohm's law relates voltage and current via <span class=\"tex\">V = I R</span>.</p>"
            "</article>"
        )
        res_clean = self.build_and_verify(
            clean_fragment,
            title="مقدمه كتاب ۱۲ delve into",
            subtitle="توسط سیستم انجام شد",
            lang="fa",
            mode="notes",
            strict=True,
            prose_check=True,
            prose_cli=live_cli,
        )
        self.assertEqual(res_clean.returncode, 0, msg=res_clean.stdout + res_clean.stderr)
        self.assertIn("ALL CHECKS PASSED.", res_clean.stdout)

        # Unnormalized Persian surface + English cliché inside <main> -> advisory by default, fails --strict
        dirty_fragment = (
            '<article class="card">'
            "<p>در جلسه ۱۲ كتاب ها بررسی می شود و مقدار <span class=\"tex\">x = 2</span> است.</p>"
            "<p>We delve into the circuit response to compute the voltage gain.</p>"
            "</article>"
        )
        res_warn = self.build_and_verify(
            dirty_fragment,
            title="Live Test",
            subtitle="",
            lang="fa",
            mode="notes",
            strict=False,
            prose_check=True,
            prose_cli=live_cli,
        )
        self.assertEqual(res_warn.returncode, 0, msg=res_warn.stdout + res_warn.stderr)
        self.assertIn("PASSED WITH WARNINGS", res_warn.stdout)
        self.assertIn("[clean-prose]", res_warn.stderr)
        self.assertIn("unnormalized surface diff(s)", res_warn.stderr)
        self.assertIn("PROSE_EN_CLICHE", res_warn.stderr)

        res_strict = self.build_and_verify(
            dirty_fragment,
            title="Live Test",
            subtitle="",
            lang="fa",
            mode="notes",
            strict=True,
            prose_check=True,
            prose_cli=live_cli,
        )
        self.assertEqual(res_strict.returncode, 1)
        self.assertIn("strict mode", res_strict.stderr)


class CreativeValidRegressionTests(SkillTestBase):
    """Suite 3: Creative-Valid Regression Corpus and Tier 2 / Tier 3 contract smoke tests."""

    def test_allows_clickable_external_links_metadata_and_script_url_strings(self) -> None:
        fragment = """
        <article class="card">
          <link rel="canonical" href="https://example.edu/lecture-1" />
          <link rel="license" href="https://opensource.org/licenses/MIT" />
          <p>Read more on <a href="https://en.wikipedia.org/wiki/Normal_distribution">Wikipedia</a>.</p>
          <p><span class="tex">x = 1</span></p>
          <img src="data:image/png;base64,iVBORw0KGgo=" alt="inline" />
          <style>
            /* @import url("https://fonts.googleapis.com/css2"); background: url(https://cdn.example.com/a.png); */
            .note-box { padding: 4px; }
          </style>
          <script>
            const exampleTag = '<script src="https://cdn.example.com/demo.js"><\\/script>';
            const exampleLink = '<link rel="stylesheet" href="https://cdn.example.com/demo.css">';
          </script>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_accepts_natural_exp_note_without_legacy_keywords(self) -> None:
        cases = [
            (
                "inline equality",
                '<article class="card">'
                '<div class="formula-block tex-block">\\exp(-x^2)</div>'
                '<p>Recall that <span class="tex">\\exp(u) = e^u</span>.</p>'
                "</article>",
            ),
            (
                "natural prose",
                '<article class="card">'
                '<p>Here <span class="tex">\\exp(-x^2)</span> stands for <span class="tex">e^{-x^2}</span>.</p>'
                "</article>",
            ),
        ]
        for label, fragment in cases:
            with self.subTest(case=label):
                res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
                self.assertEqual(res.returncode, 0, msg=res.stderr)
                self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_ignores_unicode_math_in_non_prose_and_skips_template_math(self) -> None:
        fragment = """
        <article class="card">
          <p>Inline code <code>x² + y³</code> and preformatted block:</p>
          <pre>const unit = "m²"; // ½ step</pre>
          <p>Rendered math: <span class="tex">x² + 1</span>.</p>
          <style>/* comment with 10⁻³ and ½ */ .x { margin: 0; }</style>
          <script>const axisLabel = "Area (m²) and ½ scale";</script>
          <template>
            <p>Template superscript 10⁻⁶</p>
            <span class="tex">${invalid_latex_template_placeholder</span>
          </template>
          <div class="diagram-box">
            <svg viewBox="0 0 200 80">
              <text x="100" y="40" text-anchor="middle" direction="ltr" font-size="13" fill="currentColor">m²</text>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_allows_modern_css_svg2_colors_domain_palettes_and_scoped_svg_styles(self) -> None:
        fragment = """
        <article class="card">
          <span class="tex">R = 4.7\\text{ k}\\Omega</span>
          <div class="diagram-box">
            <svg viewBox="0 0 360 160">
              <style>
                .wire { stroke: #111; }
                html[data-theme="dark"] .wire { stroke: #fff; }
              </style>
              <defs>
                <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
                  <path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke" stroke="context-fill"/>
                </marker>
                <linearGradient id="spectrum" x1="0%" y1="0%" x2="100%" y2="0%">
                  <stop offset="0%" stop-color="#dc2626"/>
                  <stop offset="25%" stop-color="#f97316"/>
                  <stop offset="50%" stop-color="#ffff00"/>
                  <stop offset="75%" stop-color="#16a34a"/>
                  <stop offset="90%" stop-color="#00ffff"/>
                  <stop offset="100%" stop-color="#7c3aed"/>
                </linearGradient>
              </defs>
              <rect x="20" y="20" width="120" height="30" fill="url(#spectrum)" stroke="var(--border, #cbd5e1)"/>
              <rect x="24" y="58" width="16" height="36" fill="#8b4513"/>
              <rect x="44" y="58" width="16" height="36" fill="#eab308"/>
              <rect x="64" y="58" width="16" height="36" fill="#2563eb"/>
              <rect x="84" y="58" width="16" height="36" fill="#d4af37"/>
              <rect x="160" y="20" width="160" height="40" fill="color-mix(in srgb, var(--primary) 20%, transparent)" stroke="var(--accent-soft, #ccfbf1)"/>
              <line x1="160" y1="90" x2="320" y2="90" class="wire" marker-end="url(#arrow)"/>
              <text x="240" y="120" text-anchor="middle" fill="light-dark(#1e293b, #e2e8f0)">Adaptive Label</text>
              <rect x="160" y="130" width="160" height="12" fill="rgba(0, 0, 0, 0.08)" stroke="#00000020"/>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_allows_inherited_rtl_mixed_tspan_and_hidden_or_def_svg_text(self) -> None:
        fragment = """
        <article class="card">
          <span class="tex">F = ma</span>
          <div class="diagram-box">
            <svg viewBox="0 0 360 140" direction="ltr">
              <defs>
                <text x="10" y="10" direction="ltr">تعریف مخفی</text>
              </defs>
              <title>عنوان شکل</title>
              <desc>توضیح شکل</desc>
              <symbol id="sym"><text x="0" y="10" direction="ltr">نماد</text></symbol>
              <g display="none">
                <text x="50" y="50" direction="ltr">برچسب پنهان</text>
              </g>
              <g style="display: none">
                <text x="50" y="70" direction="ltr">برچسب پنهان دوم</text>
              </g>
              <g direction="rtl">
                <text x="180" y="60" text-anchor="middle" fill="currentColor">نیرو: <tspan direction="ltr">F = 10 N</tspan></text>
              </g>
            </svg>
            <svg viewBox="0 0 200 60">
              <text x="100" y="30" text-anchor="middle" fill="currentColor">بدون صفت جهت</text>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="fa", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_allows_creative_svg_layouts_without_static_geometry_false_positives(self) -> None:
        fragment = """
        <article class="card">
          <span class="tex">F_{\\text{net}} = m a</span>
          <div class="diagram-box">
            <svg viewBox="0 0 360 160">
              <style>.lbl { font-size: 85%; }</style>
              <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
                <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--primary)"/>
              </marker>
              <line x1="20" y1="80" x2="340" y2="80" stroke="var(--border)" stroke-dasharray="4 4"/>
              <rect x="120" y="68" width="120" height="24" fill="var(--diagram-bg)"/>
              <text x="180" y="80" dominant-baseline="middle" text-anchor="middle" class="lbl" fill="currentColor">
                <tspan>F</tspan><tspan dy="4" font-size="0.75em">net</tspan>
              </text>
              <rect x="140" y="100" width="40" height="40" fill="var(--accent-soft)"/>
              <text x="160" y="120" dominant-baseline="hanging" text-anchor="middle" dx="25" fill="currentColor">95% Confidence Band Label</text>
              <text x="180" y="10" dominant-baseline="hanging" text-anchor="middle" fill="currentColor">Top Edge Title</text>
              <text x="180" y="10" display="none" fill="currentColor">Alternate State Title</text>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_valid_svg_with_translate_tspan_and_rotated_label_passes(self) -> None:
        fragment = """
        <article class="card">
          <span class="tex">y = f(x)</span>
          <div class="diagram-box">
            <svg viewBox="0 0 360 180">
              <g transform="translate(40, 20)">
                <line x1="20" y1="130" x2="280" y2="130" stroke="var(--muted)" stroke-width="1.5"/>
                <line x1="20" y1="130" x2="20" y2="10" stroke="var(--muted)" stroke-width="1.5"/>
                <text x="6" y="70" transform="rotate(-90 6 70)" text-anchor="middle" direction="ltr" font-size="12" fill="currentColor">Stress (MPa)</text>
                <rect x="80" y="30" width="140" height="44" rx="8" fill="var(--surface-2)" stroke="var(--border)"/>
                <text x="150" y="48" text-anchor="middle" direction="ltr" font-size="12" fill="currentColor">
                  <tspan x="150" dy="0">Line One</tspan>
                  <tspan x="150" dy="16">Line Two</tspan>
                </text>
              </g>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_allows_nested_svgs_and_ignores_svg_in_scripts_templates_and_comments(self) -> None:
        fragment = """
        <article class="card">
          <span class="tex">x = 1</span>
          <!-- <svg><broken></svg> -->
          <script>
            const tpl = `<svg viewBox="0 0 ${w} ${h}"><rect width="${w}" height="${h}"></svg>`;
          </script>
          <template>
            <svg><unclosed></svg>
          </template>
          <div class="diagram-box">
            <svg viewBox="0 0 320 140">
              <svg x="10" y="10" width="80" height="80">
                <circle cx="40" cy="40" r="20" fill="var(--primary)"/>
              </svg>
              <svg x="120" y="10" width="80" height="80" viewBox="0 0 80 80">
                <rect x="5" y="5" width="70" height="70" fill="var(--accent)"/>
              </svg>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_valid_svg_html5_entities_and_rtl_anchor_pass(self) -> None:
        fragment = """
        <article class="card">
          <span class="tex">x = 1</span>
          <div class="diagram-box">
            <svg viewBox="0 0 360 140">
              <line x1="40" y1="70" x2="320" y2="70" stroke="var(--muted)" stroke-width="1.5"/>
              <text x="180" y="69" text-anchor="middle" direction="ltr" font-size="13" fill="currentColor">2 &times; 45&deg;</text>
              <text x="340" y="110" text-anchor="start" direction="rtl" font-size="13" fill="currentColor">محور افقی نیرو</text>
            </svg>
          </div>
        </article>
        """
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="fa", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_tier2_full_starter_pattern_fragments_pass_with_zero_warnings(self) -> None:
        guide_fragment = """
        <section id="tab-summary" class="tab-panel active">
          <nav class="toc">
            <div class="toc-title">Quick Contents</div>
            <div class="toc-links"><a href="#sec-1">1. Ohm's Law</a></div>
          </nav>
          <article class="card searchable" id="sec-1">
            <div class="card-header">
              <h2>1. Ohm's Law</h2>
              <span class="source-tag">Pages 1–3</span>
            </div>
            <div class="def-box"><p>Voltage equals current times resistance: <span class="tex">V = I R</span>.</p></div>
            <div class="note-box"><p>Exam tip: always check unit prefixes.</p></div>
            <div class="diagram-box">
              <svg viewBox="0 0 240 80">
                <rect x="20" y="20" width="80" height="40" fill="var(--surface-2)" stroke="var(--primary)"/>
                <text x="60" y="45" text-anchor="middle" fill="currentColor">R</text>
              </svg>
            </div>
            <table class="resp-table">
              <thead><tr><th>Quantity</th><th>Formula</th></tr></thead>
              <tbody><tr><td class="nowrap-cell" data-label="Quantity">Power</td><td data-label="Formula"><span class="tex">P = V I</span></td></tr></tbody>
            </table>
          </article>
        </section>
        <section id="tab-cheat" class="tab-panel">
          <div class="cheat-grid">
            <div class="cheat-card teal searchable">
              <h3>Circuits <span class="badge badge-teal">Ch 1</span></h3>
              <div class="formula-row"><span>Ohm</span><span class="tex">V = I R</span></div>
            </div>
          </div>
        </section>
        <section id="tab-qa" class="tab-panel">
          <div class="qa-toolbar">
            <div class="filter-group">
              <button class="filter-btn active" type="button" data-qfilter="all">All</button>
              <button class="filter-btn" type="button" data-qfilter="needs-review">Needs Review</button>
            </div>
            <div class="filter-group"><span id="quizScore" class="quiz-score" data-label="Mastery">Mastery: 0 / 1</span></div>
          </div>
          <div class="qa-section" data-qtype="calc">
            <div class="qa-item searchable">
              <div class="qa-top"><div class="qa-q">1. Find <span class="tex">V</span> when <span class="tex">I = 2</span> and <span class="tex">R = 5</span>.</div></div>
              <button class="toggle-ans-btn" type="button" onclick="toggleAnswer(this)">Show Answer</button>
              <div class="qa-a ans-hidden">
                <p><span class="tex">V = 10</span></p>
                <div class="quiz-actions">
                  <button class="quiz-mark-btn got-it" type="button" onclick="markQuizItem(this, 'mastered')">Got it</button>
                  <button class="quiz-mark-btn review" type="button" onclick="markQuizItem(this, 'review')">Review</button>
                </div>
              </div>
            </div>
          </div>
        </section>
        """
        notes_fragment = """
        <nav class="toc">
          <div class="toc-title">Contents</div>
          <div class="toc-links"><a href="#sec-1">1. Decay</a></div>
        </nav>
        <article class="card searchable" id="sec-1">
          <div class="card-header"><h2>1. Exponential Decay</h2><span class="badge">Lecture 1</span></div>
          <div class="formula-block tex-block">N(t) = N_0 \\exp\\!\\left(-\\dfrac{t}{\\tau}\\right)</div>
          <p class="exp-note">Note: <span class="tex">\\exp(u)</span> is the same as <span class="tex">e^u</span>.</p>
          <div class="example-block searchable">
            <p><strong>Example 1:</strong> Evaluate at <span class="tex">t = \\tau</span>.</p>
            <details class="solution">
              <summary>Step-by-step Solution</summary>
              <div class="solution-body"><p><span class="tex">N(\\tau) = N_0 e^{-1}</span>.</p></div>
            </details>
          </div>
        </article>
        """
        for mode, frag in (("guide", guide_fragment), ("notes", notes_fragment)):
            with self.subTest(mode=mode):
                res = self.build_and_verify(
                    frag, title="Tier 2", subtitle="Ch 1", lang="en", mode=mode, strict=True
                )
                self.assertEqual(res.returncode, 0, msg=res.stderr)
                self.assertIn("ALL CHECKS PASSED.", res.stdout)

    def test_tier3_creative_extension_fragment_passes_with_zero_errors(self) -> None:
        fragment = """
        <style>
          .lab-panel { padding: 12px; border: 1px solid var(--border); border-radius: 10px; }
          @media not print {
            html[data-theme="dark"] .lab-panel { background: color-mix(in srgb, var(--primary) 10%, var(--surface)); }
          }
        </style>
        <section id="tab-summary" class="tab-panel active">
          <article class="card"><h2>Overview</h2><p><span class="tex">V = I R</span></p></article>
        </section>
        <section id="tab-cheat" class="tab-panel"><p>Cheat</p></section>
        <section id="tab-qa" class="tab-panel"><p>QA</p></section>
        <section id="tab-lab" class="tab-panel" data-tab-label="4. Interactive Lab">
          <div class="lab-panel">
            <span id="lab-eq" class="tex">P = I^2 R</span>
            <div class="diagram-box">
              <svg viewBox="0 0 240 80">
                <rect x="20" y="20" width="200" height="40" fill="color-mix(in srgb, var(--accent) 18%, transparent)" stroke="light-dark(#1e293b, #e2e8f0)"/>
              </svg>
            </div>
          </div>
        </section>
        <script>
          document.addEventListener('study-theme-change', () => {
            window.StudyEngine.reflowMath(document.getElementById('tab-lab'));
          });
        </script>
        """
        res = self.build_and_verify(fragment, title="Tier 3", subtitle="Lab", lang="en", mode="guide")
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ALL CHECKS PASSED.", res.stdout)


class BundlerExtensionAndShellIntegrityTests(SkillTestBase):
    """Suite 4: Bundled Shell Integrity, Bundler Extension Seams, Runtime DOM, and Contract Hygiene."""

    def test_bundled_shell_preserves_readability_floor_and_relation_first_reflow(self) -> None:
        built = self.build_html(
            '<article class="card"><span class="tex">x = 1</span></article>',
            title="Shell Integrity",
            subtitle="",
            lang="en",
            mode="notes",
        )
        self.assertIn("data:font/woff2;base64,", built)
        self.assertIn('font-family: "Vazirmatn"', built)
        self.assertIn("KaTeX_Main", built)
        self.assertIn("0.92em", built)
        self.assertIn(".math-seg", built)

    def test_runtime_verifier_does_not_require_internal_shell_tokens(self) -> None:
        built = self.build_html(
            '<article class="card"><span class="tex">x = 1</span></article>',
            title="Refactored Shell",
            subtitle="",
            lang="en",
            mode="notes",
        )
        refactored = built.replace("0.92em", "0.94em").replace(".math-seg", ".reflow-seg")
        report = self.verify_report(refactored)
        self.assertEqual(report.errors, ())
        self.assertEqual(report.warnings, ())

    def test_dark_mode_theme_contract_and_print_isolation(self) -> None:
        built = self.build_html(
            '<article class="card"><span class="tex">x = 1</span></article>',
            title="Dark Test",
            subtitle="",
            lang="en",
            mode="notes",
        )
        self.assertIn("--diagram-bg:", built)
        self.assertIn("@media not print", built)
        self.assertIn("color-scheme: dark;", built)

        data = self.run_dom_script(
            built,
            """
            const initial = document.documentElement.getAttribute('data-theme');
            window.StudyEngine.setTheme('dark');
            const afterDark = document.documentElement.getAttribute('data-theme');
            window.StudyEngine.setTheme('light');
            const afterLight = document.documentElement.getAttribute('data-theme');
            return { initial, afterDark, afterLight };
            """,
        )
        self.assertEqual(data["initial"], "light")
        self.assertEqual(data["afterDark"], "dark")
        self.assertEqual(data["afterLight"], "light")

    def test_shell_provides_standalone_tex_block_and_normalized_diagram_svg_sizing(self) -> None:
        fragment = '<div class="result"><div class="tex-block">x = 1</div></div>'
        built = self.build_html(
            fragment,
            title="Shell Math & SVG",
            subtitle="",
            lang="fa",
            mode="notes",
        )
        self.assertRegex(
            built,
            r"\.tex-block,\s*\.formula-block\s*\{[^}]*direction:\s*ltr;[^}]*text-align:\s*center;",
        )
        self.assertRegex(built, r"\.diagram-box svg,\s*\.circuit-box svg\s*\{[^}]*max-width:\s*580px;")
        report = self.verify_report(built)
        self.assertEqual(report.errors, ())
        self.assertEqual(report.warnings, ())

    def test_bundler_hoists_styles_and_relocates_executable_scripts(self) -> None:
        fragment = """
        <style id="top-style">.top-custom { padding: 4px; }</style>
        <article class="card">
          <style media="screen">.nested-custom { color: var(--primary); }</style>
          <p><span class="tex">x = 1</span></p>
          <div class="diagram-box">
            <svg viewBox="0 0 100 40">
              <style>.svg-local { stroke: var(--accent); }</style>
              <line x1="10" y1="20" x2="90" y2="20" class="svg-local" />
            </svg>
          </div>
          <template id="tpl"><style>.tpl-css { color: red; }</style><script>window.__fromTpl = true;</script></template>
          <script type="application/json" id="widget-data">{"n": 42}</script>
          <script data-order="1">window.__order = [1];</script>
        </article>
        <script data-order="2">window.__order.push(2);</script>
        """
        built = self.build_html(fragment, title="Hoist Test", subtitle="", lang="en", mode="notes")
        head = built.split("<head>", 1)[1].split("</head>", 1)[0]
        main = built.split('<main class="container">', 1)[1].split("</main>", 1)[0]
        after_main = built.split("</main>", 1)[1]

        self.assertIn('<style id="top-style">.top-custom { padding: 4px; }</style>', head)
        self.assertIn('<style media="screen">.nested-custom { color: var(--primary); }</style>', head)
        self.assertLess(head.index(".circuit-box"), head.index("top-style"))
        self.assertLess(head.index("top-style"), head.index("nested-custom"))
        self.assertNotIn("top-custom", main)
        self.assertNotIn("nested-custom", main)

        self.assertIn(".svg-local", main)
        self.assertNotIn(".svg-local", head)
        self.assertIn(".tpl-css", main)
        self.assertIn("window.__fromTpl", main)
        self.assertNotIn(".tpl-css", head)
        self.assertIn('<script type="application/json" id="widget-data">{"n": 42}</script>', main)
        self.assertNotIn('id="widget-data"', after_main)

        self.assertNotIn("window.__order", main)
        self.assertIn('<script data-order="1">window.__order = [1];</script>', after_main)
        self.assertIn('<script data-order="2">window.__order.push(2);</script>', after_main)
        self.assertLess(after_main.index("DOMContentLoaded"), after_main.index('data-order="1"'))
        self.assertLess(after_main.index('data-order="1"'), after_main.index('data-order="2"'))

        res = self.build_and_verify(fragment, title="Hoist Test", subtitle="", lang="en", mode="notes")
        self.assertEqual(res.returncode, 0, msg=res.stderr)

    def test_bundler_derives_custom_guide_tabs_and_preserves_default_fallback(self) -> None:
        four_tab_fragment = """
        <section id="tab-summary" class="tab-panel active"><p><span class="tex">x = 1</span></p></section>
        <section id="tab-cheat" class="tab-panel"><p>Cheat</p></section>
        <section id="tab-qa" class="tab-panel"><p>QA</p></section>
        <section id="tab-sim" class="tab-panel" data-tab-label="4. Interactive Lab">
          <div id="tab-inner" class="tab-panel" data-tab-label="Nested Should Ignore">Inner</div>
        </section>
        """
        built_four = self.build_html(four_tab_fragment, title="4-Tab", subtitle="", lang="en", mode="guide")
        header_four = built_four.split("<header>", 1)[1].split("</header>", 1)[0]
        self.assertIn('<button class="tab-btn active" type="button" data-tab="summary">1. Summary</button>', header_four)
        self.assertIn('<button class="tab-btn" type="button" data-tab="cheat">2. Formula Sheet</button>', header_four)
        self.assertIn('<button class="tab-btn" type="button" data-tab="qa">3. Practice &amp; Quiz</button>', header_four)
        self.assertIn('<button class="tab-btn" type="button" data-tab="sim">4. Interactive Lab</button>', header_four)
        self.assertNotIn("Nested Should Ignore", header_four)

        no_active_fragment = """
        <section id="tab-overview" class="tab-panel" data-tab-label="Overview"><p><span class="tex">y = 2</span></p></section>
        <section id="tab-deep_dive" class="tab-panel"><p>More</p></section>
        """
        built_two = self.build_html(no_active_fragment, title="2-Tab", subtitle="", lang="en", mode="guide")
        header_two = built_two.split("<header>", 1)[1].split("</header>", 1)[0]
        self.assertIn('<button class="tab-btn active" type="button" data-tab="overview">Overview</button>', header_two)
        self.assertIn('<button class="tab-btn" type="button" data-tab="deep_dive">Deep Dive</button>', header_two)
        self.assertNotIn('data-tab="summary"', header_two)

        fallback_fragment = '<article class="card"><p><span class="tex">z = 3</span></p></article>'
        built_fallback = self.build_html(fallback_fragment, title="Fallback", subtitle="", lang="en", mode="guide")
        header_fallback = built_fallback.split("<header>", 1)[1].split("</header>", 1)[0]
        self.assertIn('<button class="tab-btn active" type="button" data-tab="summary">1. Summary</button>', header_fallback)
        self.assertIn('<button class="tab-btn" type="button" data-tab="cheat">2. Formula Sheet</button>', header_fallback)
        self.assertIn('<button class="tab-btn" type="button" data-tab="qa">3. Practice &amp; Quiz</button>', header_fallback)

    def test_bundler_emits_ascii_digit_persian_default_tab_labels(self) -> None:
        fa_fragment = """
        <section id="tab-summary" class="tab-panel active"><p><span class="tex">x = 1</span></p></section>
        <section id="tab-cheat" class="tab-panel"><p>فرمول‌ها</p></section>
        <section id="tab-qa" class="tab-panel"><p>تمرین</p></section>
        """
        built_fa = self.build_html(fa_fragment, title="آمار", subtitle="فصل 1", lang="fa", mode="guide")
        header_fa = built_fa.split("<header>", 1)[1].split("</header>", 1)[0]
        self.assertIn('<button class="tab-btn active" type="button" data-tab="summary">1. خلاصه و مفاهیم</button>', header_fa)
        self.assertIn('<button class="tab-btn" type="button" data-tab="cheat">2. برگه فرمول</button>', header_fa)
        self.assertIn('<button class="tab-btn" type="button" data-tab="qa">3. تمرین و خودآزمایی</button>', header_fa)
        self.assertNotIn("۱.", header_fa)
        self.assertNotIn("۲.", header_fa)
        self.assertNotIn("۳.", header_fa)

    def test_bundler_generalized_bcp47_lang_and_dir_override(self) -> None:
        frag = '<article class="card"><p><span class="tex">E = mc^2</span></p></article>'

        de_html = self.build_html(frag, title="Physik", subtitle="", lang="de", mode="notes")
        self.assertIn('<html lang="de" dir="ltr" data-theme="light">', de_html)
        self.assertIn("Print / PDF", de_html)
        self.assertEqual(
            self.build_and_verify(frag, title="Physik", subtitle="", lang="de", mode="notes").returncode,
            0,
        )

        ar_html = self.build_html(frag, title="فيزياء", subtitle="", lang="ar", mode="notes")
        self.assertIn('<html lang="ar" dir="rtl" data-theme="light">', ar_html)
        self.assertIn("Print / PDF", ar_html)

        fa_ir_html = self.build_html(frag, title="فیزیک", subtitle="", lang="fa-IR", mode="notes")
        self.assertIn('<html lang="fa-IR" dir="rtl" data-theme="light">', fa_ir_html)
        self.assertIn("چاپ / PDF", fa_ir_html)

        ar_ltr_html = self.build_html(
            frag, title="Bilingual", subtitle="", lang="ar", mode="notes", direction="ltr"
        )
        self.assertIn('<html lang="ar" dir="ltr" data-theme="light">', ar_ltr_html)

        with tempfile.TemporaryDirectory() as tmp:
            frag_path = Path(tmp) / "frag.html"
            out_path = Path(tmp) / "out.html"
            frag_path.write_text(frag, encoding="utf-8")
            bad = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_SCRIPT),
                    "--input",
                    str(frag_path),
                    "--output",
                    str(out_path),
                    "--title",
                    "Bad",
                    "--lang",
                    'en" onclick="x',
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad.returncode, 0)

    def test_runtime_study_engine_api_dynamic_math_and_theme_events(self) -> None:
        fragment = """
        <article class="card">
          <div id="widget">
            <span id="live-eq" class="tex">y = 2x</span>
          </div>
          <script>
            window.__events = [];
            document.addEventListener('study-theme-change', (e) => {
              window.__events.push(e.detail.theme);
            });
            window.__apiAtLoad = {
              hasKatex: typeof katex === 'object' && typeof katex.render === 'function',
              hasEngine: typeof window.StudyEngine === 'object',
              isFrozen: typeof window.StudyEngine === 'object' && Object.isFrozen(window.StudyEngine),
              initialTheme: window.StudyEngine ? window.StudyEngine.getTheme() : null,
            };
          </script>
        </article>
        """
        built = self.build_html(fragment, title="Widget Test", subtitle="", lang="en", mode="notes")
        data = self.run_dom_script(
            built,
            """
            const eq = document.getElementById('live-eq');
            const initialHasKatex = Boolean(eq.querySelector('.katex'));
            const initialLatex = eq.dataset.latex;

            eq.textContent = 'y = 5x + 1';
            const renderedCount = window.StudyEngine.renderMath(eq, { reflow: true });
            const updatedHasKatex = Boolean(eq.querySelector('.katex'));
            const updatedLatex = eq.dataset.latex;

            window.StudyEngine.setTheme('dark');
            window.StudyEngine.setTheme('dark');
            window.StudyEngine.toggleTheme();
            const finalTheme = window.StudyEngine.getTheme();

            return {
              apiAtLoad: window.__apiAtLoad,
              initialHasKatex,
              initialLatex,
              renderedCount,
              updatedHasKatex,
              updatedLatex,
              events: window.__events,
              finalTheme,
            };
            """,
        )
        self.assertTrue(data["apiAtLoad"]["hasKatex"])
        self.assertTrue(data["apiAtLoad"]["hasEngine"])
        self.assertTrue(data["apiAtLoad"]["isFrozen"])
        self.assertEqual(data["apiAtLoad"]["initialTheme"], "light")
        self.assertTrue(data["initialHasKatex"])
        self.assertEqual(data["initialLatex"], "y = 2x")
        self.assertEqual(data["renderedCount"], 1)
        self.assertTrue(data["updatedHasKatex"])
        self.assertEqual(data["updatedLatex"], "y = 5x + 1")
        self.assertEqual(data["events"], ["dark", "light"])
        self.assertEqual(data["finalTheme"], "light")

    def test_runtime_reflow_broad_targets_and_four_stage_indivisible_cascade(self) -> None:
        fragment = """
        <article class="card">
          <figure>
            <figcaption id="figcap"><strong><span id="cap-eq" class="tex">a + b = c + d</span></strong></figcaption>
          </figure>
          <div id="emergency-fit" class="formula-block tex-block">\\begin{pmatrix} 1 &amp; 2 &amp; 3 \\\\ 4 &amp; 5 &amp; 6 \\end{pmatrix}</div>
          <div id="wide-matrix" class="formula-block tex-block">\\begin{pmatrix} 1 &amp; 2 &amp; 3 &amp; 4 &amp; 5 &amp; 6 \\\\ 7 &amp; 8 &amp; 9 &amp; 10 &amp; 11 &amp; 12 \\end{pmatrix}</div>
        </article>
        """
        built = self.build_html(fragment, title="Reflow Test", subtitle="", lang="en", mode="notes")
        layout_hook = """{
          clientWidth(el) {
            if (el._customWidth !== undefined) return el._customWidth;
            if (el.tagName === 'FIGCAPTION' || el.classList.contains('formula-block')) return 320;
            return undefined;
          },
          rectWidth(el) {
            const owner = el.closest('.tex, .tex-block') || el;
            const scale = parseFloat(owner.style.fontSize) || 1.12;
            if (owner.id === 'cap-eq') {
              return 350 * (scale / 1.12);
            }
            if (owner.id === 'emergency-fit') {
              return 408 * (scale / 1.12);
            }
            if (owner.id === 'wide-matrix') {
              return 560 * (scale / 1.12);
            }
            return 100;
          },
        }"""
        data = self.run_dom_script(
            built,
            """
            const cap = document.getElementById('cap-eq');
            const emFit = document.getElementById('emergency-fit');
            const wide = document.getElementById('wide-matrix');
            const beforeWiden = {
              capSize: cap.style.fontSize,
              emFitSize: emFit.style.fontSize,
              emFitOverflow: emFit.classList.contains('math-overflow-x'),
              wideSize: wide.style.fontSize,
              wideOverflow: wide.classList.contains('math-overflow-x'),
            };
            wide._customWidth = 650;
            window.StudyEngine.reflowMath(wide);
            const afterWiden = {
              wideSize: wide.style.fontSize,
              wideOverflow: wide.classList.contains('math-overflow-x'),
            };
            return { beforeWiden, afterWiden };
            """,
            layout_hook_js=layout_hook,
        )
        self.assertEqual(data["beforeWiden"]["capSize"], "0.98em")
        self.assertEqual(data["beforeWiden"]["emFitSize"], "0.85em")
        self.assertFalse(data["beforeWiden"]["emFitOverflow"])
        self.assertEqual(data["beforeWiden"]["wideSize"], "0.82em")
        self.assertTrue(data["beforeWiden"]["wideOverflow"])
        self.assertEqual(data["afterWiden"]["wideSize"], "")
        self.assertFalse(data["afterWiden"]["wideOverflow"])

    def test_runtime_scoped_tabs_composed_search_filter_and_localized_toggles(self) -> None:
        fragment = """
        <section id="tab-overview" class="tab-panel" data-tab-label="Overview">
          <div class="inner-tabs">
            <button id="inner-tab-btn" class="tab-btn" type="button">Method B</button>
            <div id="inner-panel" class="tab-panel active"><p><span class="tex">a = 1</span></p></div>
          </div>
        </section>
        <section id="tab-qa" class="tab-panel" data-tab-label="Practice">
          <div class="qa-toolbar">
            <button id="filter-review" class="filter-btn" type="button" data-qfilter="needs-review">Needs Review</button>
          </div>
          <div class="qa-section" data-qtype="calc">
            <div id="q1" class="qa-item searchable needs-review">
              <div class="qa-q">Gauss law flux</div>
              <button id="ans-btn-1" class="toggle-ans-btn" type="button" onclick="toggleAnswer(this)">Show Answer</button>
              <div class="qa-a ans-hidden">
                <p>Flux result</p>
                <button id="mark-q1" class="quiz-mark-btn got-it" type="button" onclick="markQuizItem(this, 'mastered')">Got it</button>
              </div>
            </div>
            <div id="q2" class="qa-item searchable mastered">
              <div class="qa-q">Ohm law voltage</div>
              <button id="ans-btn-2" class="toggle-ans-btn" type="button" onclick="toggleAnswer(this)">Show Answer</button>
              <div class="qa-a ans-hidden"><p>V = IR</p></div>
            </div>
          </div>
        </section>
        """
        built = self.build_html(fragment, title="Runtime Interactions", subtitle="", lang="en", mode="guide")
        data = self.run_dom_script(
            built,
            """
            const overview = document.getElementById('tab-overview');
            const qa = document.getElementById('tab-qa');
            const innerBtn = document.getElementById('inner-tab-btn');
            const innerPanel = document.getElementById('inner-panel');
            const autoActivatedOverview = overview.classList.contains('active');

            innerBtn.click();
            const overviewActiveAfterInnerClick = overview.classList.contains('active');

            document.querySelector('header .tab-btn[data-tab="qa"]').click();
            const qaActive = qa.classList.contains('active');
            const overviewInactive = !overview.classList.contains('active');
            const innerPanelStillActive = innerPanel.classList.contains('active');

            document.getElementById('filter-review').click();
            const q1 = document.getElementById('q1');
            const q2 = document.getElementById('q2');
            const search = document.getElementById('searchInput');
            search.value = 'Gauss';
            search.dispatchEvent({ type: 'input', target: search });
            search.value = '';
            search.dispatchEvent({ type: 'input', target: search });
            const q2StillFilteredAfterSearchClear = q2.classList.contains('hidden-by-filter');
            const q1VisibleAfterSearchClear = !q1.classList.contains('hidden-by-filter') && !q1.classList.contains('hidden-by-search');

            document.getElementById('mark-q1').click();
            const q1VisibleAfterMark = !q1.classList.contains('hidden-by-filter') && q1.classList.contains('mastered');

            const btn1 = document.getElementById('ans-btn-1');
            btn1.click();
            const openLabel = btn1.textContent;
            btn1.click();
            const closedLabel = btn1.textContent;

            return {
              autoActivatedOverview,
              overviewActiveAfterInnerClick,
              qaActive,
              overviewInactive,
              innerPanelStillActive,
              q2StillFilteredAfterSearchClear,
              q1VisibleAfterSearchClear,
              q1VisibleAfterMark,
              openLabel,
              closedLabel,
            };
            """,
        )
        self.assertTrue(data["autoActivatedOverview"])
        self.assertTrue(data["overviewActiveAfterInnerClick"])
        self.assertTrue(data["qaActive"])
        self.assertTrue(data["overviewInactive"])
        self.assertTrue(data["innerPanelStillActive"])
        self.assertTrue(data["q2StillFilteredAfterSearchClear"])
        self.assertTrue(data["q1VisibleAfterSearchClear"])
        self.assertTrue(data["q1VisibleAfterMark"])
        self.assertEqual(data["openLabel"], "Hide Answer")
        self.assertEqual(data["closedLabel"], "Show Answer")

    def test_authoring_contract_entrypoint_is_concise_and_delegates_token_catalog(self) -> None:
        skill_text = SKILL_MD.read_text(encoding="utf-8")
        contract_text = CONTRACT_MD.read_text(encoding="utf-8")

        self.assertLessEqual(len(skill_text.splitlines()), 70)
        self.assertIn("references/html-contract.md", skill_text)
        self.assertNotIn("--surface-2", skill_text)
        self.assertNotIn("omit SVG if too dense", skill_text)

        self.assertIn("Tier 1", contract_text)
        self.assertIn("Tier 2", contract_text)
        self.assertIn("Tier 3", contract_text)
        self.assertIn("--diagram-bg", contract_text)
        self.assertIn("window.StudyEngine", contract_text)


if __name__ == "__main__":
    unittest.main()
