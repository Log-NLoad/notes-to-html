# notes-to-html

An agent skill and offline bundler for converting class notes, whiteboard pictures, and professor PDFs into **100% self-contained, mobile-first KaTeX HTML** study guides and lecture notes (Persian RTL or English LTR).

## Features

- **100% Offline Single-File Output:** Embeds variable-weight **Vazirmatn** (`.woff2`) and **KaTeX 0.19.1** CSS, JS, and 20 math `.woff2` fonts directly as Base64 data URIs—no external CDNs or relative asset folders.
- **Two Output Modes:**
  - `guide`: Multi-tab **Exam Study Guide** (Summary, Formula Cheat Sheet, Practice & Self-Quiz) with live search.
  - `notes`: Single-scroll **Lecture Notes** with collapsible `<details class="solution">` blocks.
- **Relation-First Mobile Math Reflow:** Renders block math with `displayMode: false` + `\displaystyle`, groups tokens at relational operators (`=`, `\implies`, `\to`, `<`, `>`), gently scales down only when needed (hard `0.92em` readability floor), and falls back to `+`/`-` wrapping only on segments that still exceed viewport width—eliminating horizontal scrolling on narrow phone screens.
- **Legible Powers & Fractions:** Uses `\dfrac` and `\exp\!\left(...\right)` (paired with an automatic $\exp(u) = e^u$ clarity note check) plus minimum `.reset-size6` exponent/subscript scale floors (`0.78em` / `0.70em`).
- **Interactive & Print-Ready:** Collapsible solutions, self-quiz/flashcard recall tracker, light/dark theme toggle, responsive mobile card-tables (`table.resp-table`), inline SVGs, and auto-expanded `@media print` styling.
- **Two-Tier Build & Verification Gate:** Blocking hard invariants (offline self-containment, stray control chars, HTML math escaping, RTL/LTR math boundaries, Node.js KaTeX syntax validation with `throwOnError: true`, and SVG XML/`viewBox`) paired with non-blocking advisory lint warnings (KaTeX strict notices, math-free notice, `\exp` clarity note, prose Unicode math hacks, and SVG theme/layout hints), promotable to errors on demand via `--strict`.

## Repository Structure

```text
.
├── SKILL.md                  # Agent skill entrypoint (mini-grill + workflow)
├── assets/                   # Offline bundled KaTeX, Vazirmatn WOFF2, shell CSS/JS
├── references/               # HTML fragment authoring contract
├── scripts/
│   ├── build_html.py         # Single-file offline HTML bundler
│   └── verify_html.py        # Self-containment + strict KaTeX validator
├── tests/
│   └── test_skill.py         # Positive and negative automated smoke tests
├── docs/
│   ├── adr/                  # Architecture decision records
│   └── agents/               # Repo agent conventions
├── AGENTS.md
├── GLOSSARY.md
├── LICENSE
└── THIRD_PARTY_LICENSES.md
```

## Installation as an Agent Skill

Copy or symlink this repository into your global or project skills folder:

```bash
# Global skill installation
ln -s /path/to/notes-to-html ~/.gemini/config/skills/notes-to-html

# Or project-local skill installation
ln -s /path/to/notes-to-html .agents/skills/notes-to-html
```

## Manual Build & Verification

Requires **Python 3.10+** and **Node.js** (no third-party `pip` or `npm` packages needed).

```bash
python3 scripts/build_html.py \
  --input content.html \
  --output study-guide.html \
  --title "عنوان درس" \
  --subtitle "فصل ۱ تا ۳" \
  --lang fa \
  --mode guide

python3 scripts/verify_html.py study-guide.html
# Or promote advisory lint warnings to blocking errors:
python3 scripts/verify_html.py --strict study-guide.html
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## Licensing

Project code and documentation are licensed under the [MIT License](LICENSE). Bundled offline fonts and KaTeX assets are covered by [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
