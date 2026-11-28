"""Smoke tests for scripts/build_html.py and scripts/verify_html.py."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_SCRIPT = ROOT / "scripts" / "build_html.py"
VERIFY_SCRIPT = ROOT / "scripts" / "verify_html.py"


class NotesToHtmlSkillTests(unittest.TestCase):
    def build_and_verify(
        self, fragment: str, *, title: str, subtitle: str, lang: str, mode: str
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            frag_path = tmp_dir / "fragment.html"
            out_path = tmp_dir / "output.html"
            frag_path.write_text(fragment, encoding="utf-8")

            subprocess.run(
                [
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
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            return subprocess.run(
                [sys.executable, str(VERIFY_SCRIPT), str(out_path)],
                capture_output=True,
                text=True,
            )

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

    def test_rejects_exp_without_clarifying_note(self) -> None:
        fragment = '<article class="card"><div class="formula-block tex-block">\\exp(-x^2)</div></article>'
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("exp(u) = e^u", res.stderr)

    def test_rejects_rtl_inside_katex(self) -> None:
        fragment = '<article class="card"><span class="tex">x = \\text{سلام}</span></article>'
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="fa", mode="notes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("RTL/Persian", res.stderr)

    def test_rejects_unescaped_angle_bracket_in_math(self) -> None:
        fragment = '<article class="card"><span class="tex">P(Z < 1)</span></article>'
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertNotEqual(res.returncode, 0)

    def test_rejects_unicode_math_hack(self) -> None:
        fragment = '<article class="card"><p>Charge is 10⁻¹⁹ C</p><span class="tex">q = 1</span></article>'
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Unicode math hack", res.stderr)

    def test_rejects_invalid_latex_syntax(self) -> None:
        fragment = '<article class="card"><span class="tex">\\dfrac{1}{</span></article>'
        res = self.build_and_verify(fragment, title="T", subtitle="", lang="en", mode="notes")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("KaTeX strict parse failures", res.stderr)


if __name__ == "__main__":
    unittest.main()
