# 0005: Bundler and Study Shell Extension Seam

status: accepted

We open the **Study Shell** around a single fragment-first extension seam: `scripts/build_html.py` uses an HTML-aware parser to hoist non-`<svg>`, non-`<template>` `<style>` blocks into `<head>` after base styles, relocate executable `<script>` blocks after embedded KaTeX and `assets/study-engine.js`, derive **Exam Study Guide** header tabs from top-level `.tab-panel[id^="tab-"]` elements when `data-tab-label` or custom panel IDs are present, and accept any valid BCP-47 `--lang` with `--dir {auto,rtl,ltr}`. On the client, `assets/study-engine.js` exposes a frozen `window.StudyEngine` API (`renderMath`, `reflowMath`, `getTheme`, `setTheme`, `toggleTheme`) plus a `study-theme-change` custom event on `document`, and extends **Relation-First Reflow** with two strictly post-Stage-B emergency stages for indivisible wide constructs: an emergency step-down to `0.82em` (Stage C) followed only if still overflowing by clearly visible contained horizontal scrolling via `.math-overflow-x` (Stage D).

## Considered Options

- **Separate CLI flags (`--extra-css`, `--extra-js`, `--tabs`) instead of fragment hoisting and HTML-derived tabs:** Rejected because single-file **Content Fragment** authoring is far less error-prone for AI agents and avoids multi-file invocation drift while keeping existing CLI calls 100% backwards compatible.
- **Unconditional `overflow-x: auto` on `.formula-block` (or keeping unconditional `overflow: hidden`):** Unconditional `overflow-x: auto` risks weakening ADR-0001's no-scroll discipline; unconditional `overflow: hidden` silently amputates wide indivisible matrices and `\begin{cases}` blocks. Gating an emergency `0.82em` floor and clearly visible `.math-overflow-x` scroll strictly behind post-Stage-B overflow preserves ADR-0001 for all normal equations while preventing data loss.
- **Auto-reflowing inside `StudyEngine.renderMath()` by default:** Rejected so batch widget updates can render multiple formulas before triggering a single `StudyEngine.reflowMath(root)` layout pass (with `{ reflow: true }` available as a one-line opt-in).

## Consequences

- Extends ADR-0001 with Stage C (`0.82em` emergency floor) and Stage D (visible `.math-overflow-x` scroll cue) strictly when an indivisible segment still overflows after Stage B; normal equations continue to respect the `0.92em` **Readability Floor** with zero horizontal scrolling.
- Fragment `<script>` blocks run after KaTeX and `window.StudyEngine` exist, so interactive widgets should locate their DOM nodes by `id` / `data-*` selectors rather than `document.currentScript.previousElementSibling`.
- Top-level tab switching binds strictly to `header .tab-btn[data-tab]` and their matching `#tab-<key>` panels, search (`.hidden-by-search`) and quiz filters (`.hidden-by-filter`) compose independently, and `html, body` uses `overflow-x: clip` so `position: sticky` works inside fragments.
