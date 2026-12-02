# 0003: Two-Tier Document Verification (Hard Invariants vs. Advisory Lint)

status: accepted

We split document verification in `scripts/verify_html.py` into two explicit **Document Verification Tiers**: a blocking **Hard Invariant Gate** (exit `1`) reserved strictly for zero-false-positive structural breaks (offline self-containment, stray ASCII control characters, unescaped `<`/`>` or nested tags in math, RTL characters inside KaTeX, KaTeX syntax failures under `throwOnError: true`, malformed inline `<svg>` XML, and missing/invalid `<svg>` `viewBox`) and a non-blocking **Advisory Lint** channel (exit `0` by default, promotable to exit `1` via `--strict`) for weaker-model quality hints (math-free notices, KaTeX strict-mode diagnostics, `\exp(u) = e^u` clarity notes, prose Unicode math hacks, and SVG dark-mode contrast-trap and RTL direction diagnostics; see ADR-0004 for the retirement of static SVG layout heuristics).

## Considered Options

- **Keep ADR-0002's single flat hard-blocking gate:** Rejected because heuristic guardrails designed for weaker models repeatedly block valid creative outputs from capable models (math-free conceptual notes, modern CSS SVG colors, domain-colored diagrams, interactive scripts, valid KaTeX Unicode units like `\text{ Ω}`) and trigger wasteful retry loops.
- **Delete all heuristic checks entirely (prompt-only guidance):** Rejected because weaker models still benefit from visible, actionable build-time hints when they emit dark-mode contrast traps, forgotten `.tex` markup, or Unicode math hacks in prose.

## Consequences

- Supersedes the hard-blocking SVG color and static geometry gate clause of ADR-0002; ADR-0002's Deep Slate dark-mode palette and `@media not print` print isolation remain in effect.
- Offline self-containment strictly forbids automatic external network loading (HTML resource tags plus CSS `@import` / `url(http(s)://...)` inside `<style>`) while permitting clickable navigational links (`<a href>`) and passive metadata `<link>` elements.
- `verify_file(path)` returns a pure, frozen `VerificationReport(errors, warnings)` object with no stdout side effects, while static bundled-shell checks (`0.92em`, `.math-seg`) move to `tests/test_skill.py`.
