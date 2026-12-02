# 0006: Hybrid Obsidian Companion Pipeline

status: accepted

We generate an **Obsidian Companion** through a hybrid three-stage pipeline rather than authoring Markdown from scratch or relying purely on deterministic conversion. Stage 1 runs a deterministic script over the verified HTML **Content Fragment** to emit Obsidian-native Markdown (flattening **Exam Study Guide** tabs into top-level headings, converting `<details class="solution">` into collapsible `> [!example]-` callouts, normalizing KaTeX math into Obsidian MathJax-safe `$...$` / `$$...$$` with callout `> ` prefixes, extracting inline `<svg>` diagrams into sibling `attachments/<final-stem>-fig-##.svg` files embedded via `![[...]]`, and replacing `<script>` interactive widgets with callouts pointing back to the offline HTML). Stage 2 has the agent enrich YAML frontmatter, tags, aliases, and vault-aware `[[wiki-links]]` by scanning existing note titles in the course folder. Stage 3 runs a lightweight two-tier Markdown verification gate checking valid YAML frontmatter, balanced math delimiters, zero leaked `<script>`/`<style>`/shell HTML tags, and existing `![[asset]]` paths. Links back to the offline HTML bundle are stored as reference-only metadata rather than copying the bundled HTML into the vault.

## Considered Options

- **Agent-authored Markdown alongside the Content Fragment:** Rejected because authoring two full study documents from the same **Source Material** risks silent math/derivation drift against the verified HTML and roughly doubles authoring token cost.
- **Pure deterministic HTML-to-Markdown conversion:** Rejected because a script cannot infer curated tags, bilingual aliases, or vault-aware `[[wiki-links]]` that connect naturally into the user's existing Obsidian graph.
- **Copying the offline HTML bundle into vault `attachments/`:** Rejected to prevent bloating Obsidian Sync and Git-backed vaults with multi-hundred-kilobyte font/KaTeX bundles; reference-only metadata keeps the vault lightweight while preserving a clickable link where supported.

## Consequences

- Guarantees 1:1 structural and mathematical parity between the HTML document and the **Obsidian Companion** before agent enrichment, while still producing idiomatic Obsidian notes.
- Extracted SVG prefixes must be derived from the final disambiguated filename stem (after collision resolution) so "save as new" never clobbers an older note's diagrams, and explicit overwrites clean up stale `<stem>-fig-*.svg` files owned by that note.
- Conversion must explicitly bridge KaTeX (HTML) to MathJax v3 (Obsidian), especially around multi-line `$$` blocks inside callouts and RTL text inside math expressions.
- Because Obsidian installations may be sandboxed (e.g., Flatpak) or synced across devices, HTML back-link references are treated as best-effort metadata rather than a hard runtime dependency.
