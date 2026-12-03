# 0007: External Prose Companion Seam and Uniform ASCII-Digit Chrome

status: accepted

We integrate bilingual prose normalization and advisory prose linting through an external **Prose Companion** skill (`clean-prose`) rather than embedding typography and style rules inside `notes-to-html`. During the **Session Mini-Grill**, `scripts/prose_companion.py` silently checks standard harness and sibling skill roots; when `clean-prose` is absent, the user is offered a non-blocking one-step HTTPS `git clone` or a per-session skip. When installed, the authoring workflow runs `clean-prose --fix` and a focused prose and gloss review pass on the **Content Fragment** *before* HTML bundling (preserving ADR-0006's 1:1 parity between the HTML bundle and Stage 1 **Obsidian Companion**) and again on the **Obsidian Companion** after Stage 2 agent enrichment. Both verifiers (`scripts/verify_html.py`, scoped strictly to `<main>` on built bundles, and `scripts/verify_obsidian_md.py`) auto-detect `clean-prose` and map all reported surface diffs and prose warnings solely into ADR-0003's non-blocking **Advisory Lint** channel (exit `0` by default, promotable via `--strict`), silently skipping when absent and exposing `--no-prose-check` / `prose_check=False` for deterministic tests. In parallel, default Persian **Study Shell** tab labels (`1. خلاصه و مفاهیم`, `2. برگه فرمول`, `3. تمرین و خودآزمایی`) and authoring contract examples are aligned to uniform ASCII digits (`0–9`) so shell UI chrome matches the ASCII-digit house standard used across Persian prose and math.

## Considered Options

- **Embed a built-in normalizer and prose linter inside `notes-to-html`:** Rejected because bilingual technical writing rules apply across standalone Markdown, LaTeX, and HTML workflows; keeping `clean-prose` as a standalone sibling skill avoids duplicating rules and keeps `notes-to-html` focused on study-document assembly and verification.
- **Run prose normalization after `scripts/build_html.py` on the bundled `.html`:** Rejected because normalizing after bundling breaks ADR-0006's 1:1 parity with the Stage 1 **Obsidian Companion** derived from the **Content Fragment** and risks mutating bundled **Study Shell** chrome.
- **Promote `clean-prose` diagnostics to blocking errors or keep Persian `۱/۲/۳` digits in shell chrome:** Rejected because prose lint is heuristic and must never violate ADR-0003's **Document Verification Tier**, and retaining Persian digits in header tabs creates visual inconsistency against ASCII digits in equations, section headings, and tables.

## Consequences

- `notes-to-html` remains 100% functional with zero external dependencies when `clean-prose` is absent; both verifiers silently skip the hook without emitting noise.
- Unit tests remain deterministic regardless of host skill installations via `--no-prose-check` (CLI) and `prose_check=False` (Python API), while injectable `--prose-cli` and `--prose-skill-root` options enable isolated seam verification without touching `~/.gemini/`.
- Built offline HTML bundles and Stage 1 **Obsidian Companions** inherit identical normalized prose, while `<main>`-only scoping guarantees bundled fonts, styles, scripts, and header/footer chrome are never scanned by the HTML verifier's prose hook.
