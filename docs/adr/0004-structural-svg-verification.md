# 0004: HTML-Aware Structural SVG Verification

status: accepted

We retire all browser-less static SVG geometry and collision heuristics in `scripts/verify_html.py` (approximate character-width bounding boxes, text-to-text overlap, `viewBox` text clipping, line-to-text intersection, and filled-`<rect>` overflow) and replace regex `<svg>` extraction with an HTML-aware `HTMLParser` extractor. Inline SVG verification keeps strictly zero-false-positive structural invariants as blocking errors (malformed XML including unclosed `<svg>`, missing or invalid `viewBox` on top-level `<svg>`, and explicitly malformed `viewBox` on nested `<svg>`) and retains only two deterministic advisory lint checks: dark-mode contrast-trap colors (near-black `L <= 0.04` and low-chroma near-white `L >= 0.85`, `min(r, g, b) >= 220` on presentation attributes and inline `style`, ignoring low-alpha shadows and `<svg><style>` blocks) and effective inherited `direction="ltr"` on Persian/Arabic text runs.

## Considered Options

- **Keep static SVG geometry heuristics as Advisory Lint (ADR-0003 interim state):** Rejected because static XML parsing without a browser layout engine cannot model CSS font sizes, `%`/`em` units, `dominant-baseline`, inline `<tspan>` horizontal runs, `dx`/`dy` offsets, paint order, CAD knockout masks, or hidden interactive states, producing noisy false warnings on clean engineering and scientific diagrams.
- **Warn on all non-theme hardcoded SVG colors:** Rejected because domain-authentic mid-tone palettes (resistor color bands, optical light spectra, thermal maps, multi-curve plots) remain legible in both light and dark themes and should pass with zero warnings.
- **Add a headless browser (Playwright/Chromium) to compute `getBBox()`:** Rejected to keep the skill and test suite zero-dependency and fast offline.

## Consequences

- Updates ADR-0003's advisory lint scope by retiring SVG layout diagnostics while keeping its two-tier **Document Verification Tier** model intact.
- Modern SVG2 and CSS color syntax (`context-fill`, `context-stroke`, `var(--token, fallback)`, `color-mix(...)`, `light-dark(...)`) and mid-tone domain palettes pass with zero warnings; dark-mode contrast traps (`#000`, `#0f172a`, `#fff`, `#f8fafc`, `black`, `white`) emit non-blocking advisory warnings.
- `<script>`, `<style>`, `<template>`, and HTML comments are skipped during `<svg>` extraction so interactive widgets building `<svg>` template literals never trigger XML parse errors.
