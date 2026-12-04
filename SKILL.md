---
name: notes-to-html
description: >-
  Convert class notes, whiteboard pictures, or professor PDFs into 100% offline,
  mobile-first KaTeX HTML study guides or lecture notes (Persian RTL, English LTR,
  or any BCP-47 language). Use when turning course materials, lecture photos, or
  handwritten notes into interactive HTML notes, formula cheat sheets, or exam
  practice sheets.
---

# Notes to Offline Mobile-First KaTeX HTML

Turn raw class notes, whiteboard photos, and professor PDFs into a single-file, 100% offline HTML document with bundled Vazirmatn + KaTeX fonts, dark mode, print support, and relation-first mobile equation reflow.

## Step 1: Session Mini-Grill (1–3 Rounds)

Run `python3 <skill-dir>/scripts/obsidian_vault.py --cwd .` and `python3 <skill-dir>/scripts/prose_companion.py` silently first; stay silent about Obsidian if no vault is detected, and stay silent about `clean-prose` installation if it is already installed. If a `grilling` skill exists, follow its frontier-round interview style (batching options with `ask_question`) for **1 to 3 rounds**. Skip items already specified upfront.

Settle:
1. **Source Material & Session Scope:** Which files/photos/PDFs to include, and exact chapter/page/lecture boundaries (exclude out-of-scope material).
2. **Language & Direction:** Persian (`fa`, `rtl`), English (`en`, `ltr`), another BCP-47 language (`--lang` / `--dir`), or bilingual technical terms.
3. **Output Mode:**
   - **Exam Study Guide (`guide`):** Multi-tab study guide (default: Summary, Formula Cheat Sheet, Practice & Self-Quiz; extensible with custom tabs) + live search.
   - **Lecture Notes (`notes`):** Single-scroll study notes with collapsible `<details class="solution">` blocks.
4. **Optional Interactive Features & Output Path:** Self-quiz recall tracker / flashcards (enabled by default on practice items), interactive widgets or custom visuals, and output `.html` path. Match the target course folder's existing convention first; otherwise use 3-digit zero-padded uppercase `S###` + lowercase ASCII kebab-case topic (`notes/S###-<topic>.html`, e.g., `S001-electrostatics.html`), `guides/<scope>.html`, or `<scope>.html`.
5. **Obsidian Companion (only if a vault was detected):** Pre-select the active/most-recent vault, propose `Study Notes/<Course>/<Title>.md` (root/course overridable) as a default-on opt-in, and check collisions via `obsidian_vault.py` (`overwrite` / `save as new` / `skip`; never silently overwrite).
6. **Prose Companion (only if `clean-prose` was not detected):** Offer a one-step `git clone <clone_url> <suggested_install_dir>` (from `prose_companion.py` JSON) for immediate use in this session, or skip for the session without blocking conversion.

## Step 2: Source Inventory & Content Fragment

1. **Source Inventory (visual/handwritten Source Material):** For whiteboard photos, handwritten notes, or scanned PDFs, first write `.scratch/source-inventory.md` listing every problem's givens, signs, subscripts, target variables, every class shape/diagram/sketch to recreate as inline `<svg>`, and every omitted or illegible detail flagged with a **Missing Context Marker** (`[نامشخص / از قلم افتاده در عکس]` or `[Missing in source]`). Digital text and clean digital PDFs may skip this file.
2. **Author the Content Fragment** (e.g., `.scratch/content.html`) after reading [html-contract.md](references/html-contract.md):
   - **Tier 1 (Hard Invariants):** Mandatory for every document (offline self-containment, valid KaTeX, RTL/LTR math hygiene, valid SVG XML/`viewBox`/internal refs, valid executable `<script>` JS syntax, zero stray control chars).
   - **Tier 2 (Starter Patterns):** Default components, theme CSS tokens, normalized self-contained SVGs, responsive tables, and wired **Self-Quiz Recall Tracker** markup.
   - **Tier 3 (Creative Extensions):** Scoped `<style>` hoisting, offline `<script>` widgets via `window.StudyEngine`, custom guide tabs, and domain-authentic visuals.
3. **Editorial Expansion, Math & Completeness Floor:**
   - Reorganize logically for study clarity, fill skipped derivation steps, silently fix minor board arithmetic slips while explaining why each step holds, and verify every non-trivial calculation, simplification, and rounded value with `python3`.
   - Recreate every class diagram, geometric figure, or sketch from the **Source Material** as a normalized, self-contained inline `<svg>`—leave none out.
   - Add concise, high-value **Exam Notes** (`.note-box` / `.tip-box`) and **Exam Traps** (`.trap-box`) wherever the material has genuine pitfalls—such as sign or direction conventions, quadrant/domain limits, unit conversions, symmetry assumptions, boundary conditions, or subtleties emphasized by the instructor. Keep them concrete and tied to specific mistakes (never add generic filler callouts).
   - For **Lecture Notes (`notes`)**, meet this baseline floor unless opted out in Step 1: TOC + numbered sections, inline `<svg>` figures for all geometry/visual problems, collapsible `<details class="solution">` derivations, a **Formula Cheat Sheet** summary card (covering every non-trivial session formula and useful variants, numerical constants, recurring unit conversions, and brief sign/domain gotchas), and a wired **Self-Quiz Recall Tracker** (`#quizScore` + `needs-review` filter) on practice items.
   - Apply the same **Formula Cheat Sheet** content floor to `#tab-cheat` in **Exam Study Guide (`guide`)** mode.
   - **Completion check:** Before building, verify every sign, subscript, target variable, diagram, and **Missing Context Marker** against the **Source Inventory** / **Source Material**.
4. **Prose Companion Pass (when `clean-prose` is installed):** Before bundling (preserving 1:1 parity with Stage 1 **Obsidian Companion**), run `python3 <cli_path> --fix <fragment.html>` (from `prose_companion.py`) and complete one focused prose & English-term gloss review pass per `clean-prose`'s `SKILL.md` without altering numbers, signs, equations, or quotes.

## Step 3: Build & Verify Offline Bundle

1. Build the single-file offline HTML with [build_html.py](scripts/build_html.py):
   ```bash
   python3 <skill-dir>/scripts/build_html.py \
     --input <fragment.html> \
     --output <output.html> \
     --title "<Title>" \
     --subtitle "<Scope / Subtitle>" \
     --lang <bcp47-lang> \
     --mode <guide|notes>
   ```
   (Optional: `--dir <auto|rtl|ltr>` to override direction auto-detection.)
2. Run the two-tier verification gate with [verify_html.py](scripts/verify_html.py):
   ```bash
   python3 <skill-dir>/scripts/verify_html.py <output.html>
   ```
3. Handle the two verification tiers distinctly:
   - **Blocking errors (non-zero exit):** Fix every reported error and re-verify until zero blocking errors remain.
   - **Advisory warnings (exit `0`, `PASSED WITH WARNINGS`):** Review each warning intentionally—fix unintended regressions (e.g., cross-SVG markers, external SVG classes, half-wired quiz tracker, dark-mode contrast, or auto-detected `clean-prose` findings on `<main>`), and keep intentional domain or creative choices (e.g., math-free humanities notes). Pass `--strict` to promote warnings to errors, or `--no-prose-check` to skip the optional prose hook.

## Step 4: Optional Obsidian Companion Export

If the user opted in during Step 1, follow [obsidian-contract.md](references/obsidian-contract.md): convert the verified **Content Fragment** via `scripts/build_obsidian_md.py`, enrich frontmatter `tags`/`aliases` and vault-aware `[[wiki-links]]`, run `clean-prose --fix` + focused prose/gloss review on the note when `clean-prose` is installed, and verify with `scripts/verify_obsidian_md.py` (which auto-runs advisory `clean-prose` checks when installed). Remove temporary fragment and inventory files (`.scratch/content.html`, `.scratch/source-inventory.md`) once all verifications pass.
