---
name: notes-to-html
description: >-
  Convert class notes, whiteboard pictures, or professor PDFs into 100% offline,
  mobile-first KaTeX HTML study guides or lecture notes (Persian RTL or English LTR).
  Use when turning course materials, lecture photos, or handwritten notes into
  interactive HTML notes, formula cheat sheets, or exam practice sheets.
---

# Notes to Offline Mobile-First KaTeX HTML

Turn raw class notes, whiteboard photos, and professor PDFs into a single-file, 100% offline HTML document with bundled Vazirmatn + KaTeX fonts, legible exponents/fractions, and relation-first mobile equation reflow.

## Step 1: Session Mini-Grill (1–3 Rounds)

If a `grilling` skill exists (e.g. `~/.gemini/config/skills/grilling/SKILL.md` or `.agents/skills/grilling/SKILL.md`), read and follow its frontier-round interview style (batching options with `ask_question` when clear choices exist) for **1 to 3 rounds** as needed to align with the user before writing content. Skip items the user already specified upfront.

Settle:
1. **Source Material & Session Scope:** Which files/photos/PDFs to include, and exact chapter/page/lecture boundaries (exclude out-of-scope material).
2. **Language & Direction:** Persian (`fa`, `dir="rtl"`), English (`en`, `dir="ltr"`), or bilingual technical terms.
3. **Output Mode:**
   - **Exam Study Guide (`guide`):** Three tabs (Summary, Formula Cheat Sheet, Practice & Self-Quiz) + live search.
   - **Lecture Notes (`notes`):** Single-scroll study notes with collapsible `<details class="solution">` blocks + optional companion `.md`.
4. **Optional Interactive Features & Output Path:** Self-quiz recall tracker / flashcards (enabled by default on practice items), dark-mode toggle, and output `.html` path. Match the target course folder's existing convention first; otherwise suggest a lowercase ASCII kebab-case path from these overridable defaults:
   - **Session-based:** `notes/S##-<topic>.html` (or `guides/<scope>.html` for guides)
   - **Topic-numbered:** `lessons/01-<topic>.html`
   - **Flat:** `<scope>.html` in the course root

## Step 2: Author the Content Fragment

Read [html-contract.md](references/html-contract.md) for exact markup classes and localized labels, then write a temporary content HTML fragment (e.g. `.scratch/content.html`) obeying every invariant below:

- **Editorial Expansion:** Reorganize logically for study clarity, fill skipped derivation steps, silently fix minor board arithmetic slips, and mark unphotographed/omitted problem statements explicitly as `[نامشخص / از قلم افتاده در عکس]` (or `[Missing in source]`).
- **KaTeX Everywhere:** Render every variable, unit power, fraction, integral, and equation via `.tex` or `.tex-block`; zero raw math or Unicode superscripts/fractions.
- **Strict RTL/LTR Separation:** Keep `.tex` and `.tex-block` strictly ASCII/LaTeX-only (`direction: ltr`). Place all Persian prose outside math containers, escape `<`/`>` as `&lt;`/`&gt;`, and end Persian sentences on a Persian word/verb rather than a bare `.tex` + period.
- **Large Powers & Fractions:** Use `\dfrac` for fractions and `\exp\!\left(...\right)` instead of nested fractions inside `e^{...}`. Whenever `\exp` replaces `e^`, include a brief note clarifying that $\exp(u) = e^u$.
- **Mobile-Ready Visuals & Tables:** Use theme-adaptive inline `<svg viewBox="...">` inside `.circuit-box` (omit SVG if too dense) and `table.resp-table` with `data-label` on every `<td>`.

## Step 3: Build & Verify Offline Bundle

1. Build the single-file offline HTML using [build_html.py](scripts/build_html.py) from this skill's directory (embeds Vazirmatn WOFF2, KaTeX CSS/JS/WOFF2, logical CSS, and the 2-stage `0.92em`-floor relation-first reflow engine):
   ```bash
   python3 <skill-dir>/scripts/build_html.py \
     --input <fragment.html> \
     --output <output.html> \
     --title "<Title>" \
     --subtitle "<Scope / Subtitle>" \
     --lang <fa|en> \
     --mode <guide|notes>
   ```
2. Run the mandatory verification gate via [verify_html.py](scripts/verify_html.py) (hard invariants for offline self-containment, math/RTL integrity, KaTeX syntax, and SVG XML/`viewBox`, plus non-blocking advisory lint warnings; pass `--strict` to fail on advisory warnings):
   ```bash
   python3 <skill-dir>/scripts/verify_html.py <output.html>
   ```
3. Fix every reported blocking error, review any advisory warnings, and re-run `verify_html.py` until verification passes (`ALL CHECKS PASSED` or `PASSED WITH WARNINGS`), then remove any temporary fragment files.
