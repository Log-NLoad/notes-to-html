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

Run `python3 <skill-dir>/scripts/obsidian_vault.py --cwd .` silently first; if no vault is detected, stay silent about Obsidian. If a `grilling` skill exists (e.g. `~/.gemini/config/skills/grilling/SKILL.md` or `.agents/skills/grilling/SKILL.md`), follow its frontier-round interview style (batching options with `ask_question`) for **1 to 3 rounds**. Skip items already specified upfront.

Settle:
1. **Source Material & Session Scope:** Which files/photos/PDFs to include, and exact chapter/page/lecture boundaries (exclude out-of-scope material).
2. **Language & Direction:** Persian (`fa`, `rtl`), English (`en`, `ltr`), another BCP-47 language (`--lang` / `--dir`), or bilingual technical terms.
3. **Output Mode:**
   - **Exam Study Guide (`guide`):** Multi-tab study guide (default: Summary, Formula Cheat Sheet, Practice & Self-Quiz; extensible with custom tabs) + live search.
   - **Lecture Notes (`notes`):** Single-scroll study notes with collapsible `<details class="solution">` blocks.
4. **Optional Interactive Features & Output Path:** Self-quiz recall tracker / flashcards (enabled by default on practice items), interactive widgets or custom visuals, and output `.html` path. Match the target course folder's existing convention first; otherwise suggest lowercase ASCII kebab-case (`notes/S##-<topic>.html`, `guides/<scope>.html`, `lessons/01-<topic>.html`, or `<scope>.html`).
5. **Obsidian Companion (only if a vault was detected):** Pre-select the active/most-recent vault, propose `Study Notes/<Course>/<Title>.md` (root/course overridable) as a default-on opt-in, and check collisions via `obsidian_vault.py` (`overwrite` / `save as new` / `skip`; never silently overwrite).

## Step 2: Author the Content Fragment

Read [html-contract.md](references/html-contract.md) before writing your temporary **Content Fragment** (e.g. `.scratch/content.html`):
- **Tier 1 (Hard Invariants):** Mandatory for every document (offline self-containment, valid KaTeX for all math present, RTL/LTR math hygiene, valid SVG XML/`viewBox`, zero stray control chars).
- **Tier 2 (Starter Patterns):** Ready-to-use default components, theme CSS tokens, responsive tables, and self-quiz markup.
- **Tier 3 (Creative Extensions):** Scoped `<style>` hoisting, offline `<script>` widgets via `window.StudyEngine`, custom guide tabs, and domain-authentic visuals.

Apply **Editorial Expansion** throughout: reorganize logically for study clarity, fill skipped derivation steps, silently fix minor board arithmetic slips while explaining why each step holds, and mark any unphotographed or omitted problem statement with an explicit **Missing Context Marker** (`[نامشخص / از قلم افتاده در عکس]` or `[Missing in source]`).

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
   - **Advisory warnings (exit `0`, `PASSED WITH WARNINGS`):** Review each warning intentionally—fix unintended regressions (e.g., forgotten dark-mode contrast or missing `\exp` note), and keep intentional domain or creative choices (e.g., math-free humanities notes). Pass `--strict` only when you want warnings promoted to errors.

## Step 4: Optional Obsidian Companion Export

If the user opted in during Step 1, follow [obsidian-contract.md](references/obsidian-contract.md): convert the verified **Content Fragment** via `scripts/build_obsidian_md.py`, enrich frontmatter `tags`/`aliases` and vault-aware `[[wiki-links]]`, and verify with `scripts/verify_obsidian_md.py`. Remove any temporary fragment files once all verifications pass.
