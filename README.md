# notes-to-html

An agent skill and offline bundler for converting class notes, whiteboard pictures, and professor PDFs into **100% self-contained, mobile-first KaTeX HTML** study guides and lecture notes (Persian RTL, English LTR, or any BCP-47 language).

## Features

- **100% Offline Single-File Output:** Embeds variable-weight **Vazirmatn** (`.woff2`) and **KaTeX 0.19.1** CSS, JS, and 20 math `.woff2` fonts directly as Base64 data URIs—no external CDNs or relative asset folders.
- **Two Output Modes & Extensible Tabs:**
  - `guide`: Multi-tab **Exam Study Guide** (default: Summary, Formula Cheat Sheet, Practice & Self-Quiz; automatically derives custom tabs from top-level `.tab-panel[id^="tab-"]` sections) with live search.
  - `notes`: Single-scroll **Lecture Notes** with collapsible `<details class="solution">` blocks.
- **Relation-First Mobile Math Reflow:** Renders block math with `displayMode: false` + `\displaystyle`, groups tokens at relational operators (`=`, `\implies`, `\to`, `<`, `>`), scales down gently to the `0.92em` **Readability Floor**, enables `+`/`-` wrapping on overflowing segments, and falls back to an emergency floor (`0.82em`) and styled horizontal scroll only for truly indivisible wide expressions (such as large matrices).
- **Extensible Study Shell & Runtime API:** Automatically hoists fragment `<style>` blocks into `<head>` after base shell CSS, relocates executable `<script>` blocks after KaTeX and `study-engine.js`, and exposes a frozen `window.StudyEngine` API (`renderMath`, `reflowMath`, `getTheme`, `setTheme`, `toggleTheme`) plus `study-theme-change` events for interactive offline widgets.
- **Tiered Authoring Contract:** Separates mandatory **Tier 1 Hard Invariants**, recommended **Tier 2 Starter Patterns** (including `.diagram-box` / `.circuit-box`, responsive card-tables, and the **Self-Quiz Recall Tracker**), and **Tier 3 Creative Extensions** in [references/html-contract.md](references/html-contract.md).
- **Two-Tier Build & Verification Gate:** Blocking hard invariants (offline self-containment, stray control chars, HTML math escaping, RTL/LTR math boundaries, Node.js KaTeX syntax validation with `throwOnError: true`, and HTML-aware SVG XML/`viewBox`) paired with non-blocking advisory lint warnings (KaTeX strict notices, math-free notice, `\exp` clarity note, prose Unicode math hacks, and SVG dark-mode contrast / Persian RTL hints), promotable to errors on demand via `--strict`.
- **Optional Obsidian Companion Export:** Automatically detects an Obsidian vault (ancestor `.obsidian/` or OS `obsidian.json`), confirms target placement (`Study Notes/<Course>/<Title>.md`) and collision handling in the **Session Mini-Grill**, converts the verified HTML **Content Fragment** into Obsidian-native Markdown with extracted themed SVGs (`attachments/<stem>-fig-##.svg`), supports vault-aware `[[wiki-links]]` enrichment, and verifies the note with a two-tier Markdown gate.

## Repository Structure

```text
.
├── SKILL.md                  # Agent skill entrypoint (mini-grill + workflow)
├── assets/                   # Offline bundled KaTeX, Vazirmatn WOFF2, shell CSS/JS
├── references/
│   ├── html-contract.md      # Tiered authoring contract (Tier 1 / 2 / 3)
│   └── obsidian-contract.md  # Obsidian Companion formatting & enrichment contract
├── scripts/
│   ├── build_html.py         # Single-file offline HTML bundler
│   ├── verify_html.py        # Two-tier offline HTML & structural SVG verifier
│   ├── obsidian_vault.py     # Cross-platform Obsidian vault detector & path resolver
│   ├── build_obsidian_md.py  # HTML Content Fragment -> Obsidian Companion converter
│   └── verify_obsidian_md.py # Two-tier Obsidian Companion Markdown verifier
├── tests/
│   ├── dom_harness.js        # Zero-dependency Node DOM runtime test harness
│   ├── test_skill.py         # Interface-anchored HTML/Study Engine test suite
│   └── test_obsidian_companion.py # Interface-anchored Obsidian Companion test suite
├── docs/
│   ├── adr/                  # Architecture decision records (ADR-0001..0006)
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
  --dir auto \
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
