# 0002: Dark-Mode SVG Theme Contract and Static Geometry Gate

status: superseded by ADR-0003

We use a low-glare Deep Slate dark palette with a dark `--diagram-bg` surface in `assets/study-shell.css`, require inline `<svg>` elements to style all colors via `currentColor` or theme CSS variables (rejecting hardcoded hex/rgb/named colors in `scripts/verify_html.py`), and enforce static SVG geometry checks (`viewBox`, text-to-text overlap, `viewBox` clipping, Persian `direction="ltr"` misuse, text-to-line collision, and filled-`<rect>` overflow) with relaxed grazing margins.

## Considered Options

- **Dark diagram surface with CSS `invert(0.88) hue-rotate(180deg)` fallback (Prototype Variant A):** Rejected because filter inversion distorts brand/accent colors and lets models keep emitting light-only SVGs instead of fixing the root cause.
- **Dimmed soft-paper `.circuit-box` card with forced dark ink in dark mode (Prototype Variant B):** Rejected because a light diagram box inside a dark study page breaks visual cohesion during night reading.
- **Prompt-only SVG layout guidance without verifier checks:** Rejected because less capable models still emit colliding labels, clipped legends, and scrambled RTL `<text>` unless caught deterministically at build verification time.

Prototype comparison archived on branch `prototype/dark-mode-variants`.

## Consequences

- Every inline `<svg>` must declare a valid `viewBox` and draw exclusively with `currentColor`, theme CSS variables (`--muted`, `--primary`, `--accent`, `--warn`, `--danger`, `--purple`, `--surface-2`, `--border`, and `-soft` fills), `none`, `transparent`, `inherit`, or `url(#...)`.
- Dark-mode tokens are scoped under `@media not print`, so printing from dark mode automatically inherits `:root` light tokens on white paper without duplicating palette definitions.
- Static bounding-box checks estimate glyph widths heuristically and skip axis-aligned collision math on rotated `<text>` to avoid false positives on valid rotated axis labels.
