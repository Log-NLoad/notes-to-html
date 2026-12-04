# Obsidian Companion Contract

Rules for the hybrid **Obsidian Companion** pipeline (see [ADR-0006](../docs/adr/0006-hybrid-obsidian-companion-pipeline.md)).

## Vault Path & Naming Convention

- **Default path:** `Study Notes/<Course>/<Title>.md` (flat inside each course folder; `mode` lives in frontmatter and tags). Always confirm or allow overriding the vault, root folder, and course name in the **Session Mini-Grill**.
- **Filenames:** Sanitized human-readable note titles using 3-digit zero-padded uppercase `S###` for session prefixes (e.g., `S003 - RC Low-Pass Filter.md` or `S003 - فیلتر پایین‌گذر RC.md`) so `[[wiki-links]]` and Quick Switcher sort and read cleanly.
- **Collisions:** Never silently overwrite an existing note. `build_obsidian_md.py` defaults to `--on-collision error`; pass `--on-collision overwrite` or `--on-collision new` only after user confirmation.
- **Attachments:** Extracted inline `<svg>` diagrams live in sibling `attachments/<final-stem-slug>-fig-##.svg` with transparent canvases and `@media (prefers-color-scheme: dark)` styling (zero unresolved `var(--...)` tokens).

## Minimal Frontmatter & HTML Back-Link

- Keep YAML frontmatter minimal: `title`, `course`, `mode` (`notes` | `guide`), `tags`, and optional `aliases`.
- Do **not** add `cssclasses: [rtl]` or raw `<div dir="rtl">` wrappers—rely on native Obsidian RTL.
- Keep the offline HTML reference in the top `> [!abstract]` callout (reference-only metadata; never copy the bundled `.html` into the vault).

## CLI Pipeline

1. **Stage 1 — Convert verified Content Fragment:**
   ```bash
   python3 <skill-dir>/scripts/build_obsidian_md.py \
     --input <fragment.html> \
     --vault "<vault-path>" \
     --course "<Course>" \
     --title "<Human-Readable Title>" \
     --mode <guide|notes> \
     --html-path <output.html> \
     --on-collision <error|overwrite|new>
   ```
2. **Stage 2 — Agent Enrichment (+ Prose Companion pass when `clean-prose` is installed):** See guidelines below.
3. **Stage 3 — Two-tier Markdown Verification:**
   ```bash
   python3 <skill-dir>/scripts/verify_obsidian_md.py "<note-path>"
   ```
   (When `clean-prose` is installed, `verify_obsidian_md.py` auto-runs it as a non-blocking advisory check; pass `--no-prose-check` to opt out.)

## Stage 2: Agent Enrichment Guidelines

After `scripts/build_obsidian_md.py` generates the base Markdown:

1. **Frontmatter enrichment:** Add helpful bilingual/topic `aliases` and refine `tags` (keep `study-notes`, course slug, and mode tag).
2. **Vault-aware `[[wiki-links]]`:** Inspect `existing_notes` returned by `obsidian_vault.py` / `build_obsidian_md.py`:
   - Link to real existing notes in `Study Notes/<Course>/` first.
   - Add restrained forward-links (`[[Core Concept]]`) only for major domain concepts—avoid linking every generic noun.
3. **MathJax v3 & Callout hygiene:**
   - Keep inline math as `$...$` and display math as fenced multi-line `$$\n...\n$$`.
   - Inside callouts (`> [!example]- ...`), ensure every line of a `$$` block is prefixed with `> `.
   - Avoid KaTeX-only macros (`\htmlClass`, `\htmlId`, `\htmlStyle`, `\htmlData`, `\KaTeX`).
4. **Prose Companion pass (when `clean-prose` is installed):** After Stage 2 enrichment, run `python3 <cli_path> --fix "<note-path>"` (from `prose_companion.py`) and complete one focused prose & English-term gloss review pass over any enriched prose or headings per `clean-prose`'s `SKILL.md` without altering numbers, signs, equations, `[[wiki-links]]`, or verbatim quotes.
5. **Verify:** Run `python3 <skill-dir>/scripts/verify_obsidian_md.py <note.md>` and fix all blocking errors (and unintended advisory warnings) before finishing.
