# HTML Fragment Authoring Contract

Author a **Content Fragment** (the inner `<main>` HTML plus optional scoped `<style>` and offline `<script>` blocks). `scripts/build_html.py` assembles it into the self-contained **Study Shell** (bundled Vazirmatn + KaTeX fonts, logical CSS, dark-mode tokens, header controls, and the **Study Engine** runtime).

This contract is organized into three tiers:
- **Tier 1 — Hard Invariants:** Mandatory for every document; enforced by the blocking verification gate (`scripts/verify_html.py` exits non-zero).
- **Tier 2 — Starter Patterns:** Ready-to-use default recipes and tokens that keep standard notes clean and consistent; supported by non-blocking advisory lint warnings.
- **Tier 3 — Creative Extensions:** First-class extension seams for scoped CSS, interactive offline widgets, custom tabs, and bespoke domain visuals.

---

## Tier 1: Hard Invariants (Blocking Gate)

Every document must satisfy these invariants:

1. **100% Offline Self-Containment:** Never auto-load external network resources (`<script src="http...">`, `<link rel="stylesheet" href="http...">`, `<img src="http...">`, `<iframe src="http...">`, `<source srcset="http...">`, CSS `@import`, or CSS `url(https://...)`). Clickable `<a href="https://...">` links, `<link rel="canonical"|"license">`, inline `data:` URIs, and URLs inside `<script>` string literals are allowed.
2. **Valid KaTeX Syntax for All Math Present:** Wrap equations and mathematical expressions in `<span class="tex">...</span>` (inline) or `<div class="formula-block tex-block">...</div>` (display). All KaTeX expressions must parse cleanly under `throwOnError: true`. For math-free conceptual or humanities **Lecture Notes**, do not invent fake equations—`verify_html.py` emits only an advisory notice.
3. **Strict RTL/LTR Separation in Math:** Keep `.tex` and `.tex-block` strictly ASCII/LaTeX-only (`direction: ltr`). Place Persian/Arabic prose outside math containers, and always escape `<` and `>` inside math spans as `&lt;` and `&gt;` (e.g., `<span class="tex">P(Z &lt; 1.65) = 0.9505</span>`).
4. **Valid Inline SVG XML, `viewBox` & Internal Refs:** Every inline `<svg>` must be well-formed XML, declare a finite, positive `viewBox="x y width height"` (no units like `px`; width and height must be `> 0`), and resolve every `url(#id)` / `<use href="#id">` reference to a defined `id` in the document. Any nested `<svg>` that declares a `viewBox` must also use valid finite positive values.
5. **Zero Stray Control Characters:** No stray ASCII control characters (code `< 32` other than `\n`, `\r`, `\t`), such as `\x0c` from unescaped `\frac` in string literals.
6. **Valid Executable `<script>` JavaScript Syntax:** Every inline executable `<script>` block (classic JS or `type="module"`) must parse cleanly in Node.js, including on math-free documents. Non-executable data blocks (`type="application/json"`) are skipped.

---

## Tier 2: Starter Patterns (Recommended Defaults & Advisory Lint)

Use these patterns by default for clean, readable, mobile-first notes. Deviating intentionally is allowed; `scripts/verify_html.py` reports deviations as non-blocking advisory warnings (exit `0`) unless `--strict` is passed.

### 1. Mode Containers

- **`--mode guide` (Exam Study Guide):** Wrap content in top-level `.tab-panel` sections. Default three-tab layout:
  - `<section id="tab-summary" class="tab-panel active">...</section>`
  - `<section id="tab-cheat" class="tab-panel">...</section>`
  - `<section id="tab-qa" class="tab-panel">...</section>`
- **`--mode notes` (Lecture Notes):** Write `.card` sections directly in the fragment (no `.tab-panel` wrappers).

### 2. Math Legibility & Prose Hygiene

- **Display formula block:**
  ```html
  <div class="formula-block tex-block">
    Z_1 = \dfrac{X_1 - \mu_1}{\sigma_1} = \dfrac{13 - 12}{2} = 0.5
  </div>
  ```
  Standalone `<div class="tex-block">` inside custom Tier 3 containers (without `.formula-block`'s dark card background) also receives LTR isolation, centering, line height, and `.math-seg` spacing automatically from the **Study Shell**.
- **Avoid raw Unicode math hacks in prose:** Prefer `<span class="tex">10^{-19}</span>` over `10⁻¹⁹` or `½` in body prose (code, `<pre>`, `<script>`, `<style>`, and `<svg>` labels are ignored).
- **Persian sentence endings:** End Persian sentences on a Persian word or verb (`... برابر <span class="tex">0.5</span> است.`) rather than a bare `.tex` + period, or move the equation into `.formula-block`.
- **Legible fractions & nested exponents:** Prefer `\dfrac` over `\frac`, and `\exp\!\left(...\right)` instead of nested fractions inside `e^{...}`. When `\exp` is used, include a nearby clarifying note explaining that $\exp(u) = e^u$ (natural prose or `.exp-note`):
  - Persian: `<p class="exp-note">نکته: نماد <span class="tex">\exp(u)</span> دقیقاً همان <span class="tex">e^u</span> است و برای خوانایی توان در موبایل استفاده شده است.</p>`
  - English: `<p class="exp-note">Note: <span class="tex">\exp(u)</span> is the same as <span class="tex">e^u</span>, written this way so nested exponents stay legible on mobile.</p>`

### 3. Core Layout Components

- **TOC & sequentially numbered section cards:** Number major sections sequentially (`1.`, `2.`, ...) using uniform ASCII digits and match them in `.toc-links`; number worked examples sequentially too (`مثال 1:` / `Example 1:`):
  ```html
  <nav class="toc">
    <div class="toc-title">فهرست سریع مباحث</div>
    <div class="toc-links">
      <a href="#sec-1">1. عنوان مبحث اول</a>
    </div>
  </nav>
  <article class="card searchable" id="sec-1">
    <div class="card-header">
      <h2>1. عنوان مبحث اول</h2>
      <span class="badge">فصل 1</span>
    </div>
    ...
  </article>
  ```
- **Callout boxes:** `.def-box` (definitions), `.note-box` (professor notes / exam emphasis), `.tip-box` (tricks/shortcuts), `.trap-box` (common exam mistakes).
- **Source citation tag:** Use one compact grouped tag such as `<span class="source-tag">IMG_1011–1040</span>` (or `اسلاید 5 تا 9` / `Pages 5–9`) in `.card-header` or one inline row.
- **Formula Cheat Sheet grid:**
  ```html
  <div class="cheat-grid">
    <div class="cheat-card teal searchable">
      <h3>عنوان <span class="badge badge-teal">فصل 1</span></h3>
      <div class="formula-row">
        <span>قانون اهم</span>
        <span class="tex">V = I R</span>
      </div>
    </div>
  </div>
  ```
- **Content floor:** Include every non-trivial session formula (and useful variants when relevant), numerical constants, recurring unit conversions, and brief sign/domain gotchas (e.g., quadrant check for `\arctan`); omit obvious trivial cases that add clutter without exam value.
- **Row hygiene:** Prefer `.formula-row` with stacked `\dfrac` fractions over nested `.formula-block` boxes, preserve vector/matrix notation (e.g., `\vec{F}`), and keep `<h3>` card titles plain prose (no inline `.tex` math in headings).
- **Responsive card-tables (`<= 640px`):** Add `class="resp-table"` on `<table>` and `data-label="Column Header"` on every `<td>` (`<td class="nowrap-cell" data-label="...">` for short row labels).

### 4. Diagrams & Theme CSS Tokens

- **Complete visual coverage & normalized sizing:** Recreate every class diagram, geometric figure, circuit, graph, or board sketch from the **Source Material** as an inline `<svg viewBox="...">` wrapped in `<div class="diagram-box">` (`.circuit-box` is supported as a legacy alias). Author diagrams on a standardized `viewBox` width of **`500–640`** with tight vertical height matching content and readable **`13–17px`** labels; `.diagram-box svg` caps HTML display width at `580px`, and `build_obsidian_md.py` normalizes extracted standalone SVGs proportionally into a `520–680px` width band. Any `<svg>` inside `<main>` is responsive (`max-width: 100%; height: auto;`) and inherits `currentColor` for text fills.
- **Self-contained SVGs (HTML search & Obsidian extraction safe):**
  - Style SVG elements with SVG presentation attributes or a local `<style>` *inside* that `<svg>`—using external page CSS classes inside `<svg>` triggers an advisory warning and breaks standalone Obsidian SVG extraction.
  - Define every `<marker>`, gradient, clip-path, or `<symbol>` locally inside each `<svg>`'s own `<defs>` with a **unique** `id` per `<svg>`. Cross-SVG `url(#id)` references and duplicate referenced IDs across SVGs trigger advisory warnings (hiding one SVG via live search breaks the other).
  - Put each arrowed vector on its own `<line>` or `<path>`—a multi-subpath `<path d="M... M...">` with `marker-start`/`marker-end` renders the marker only on the first/last subpath and triggers an advisory warning.
- **Visual craft cues:** Offset text labels clear of lines and arrowheads, scale vector arrow lengths monotonically with relative magnitudes, and distinguish opposing polarities or categories visually (e.g., `var(--danger)`/`var(--danger-soft)` vs. `var(--primary)`/`var(--primary-soft)` with explicit signs).
- **Theme CSS variables (canonical palette):** Defined on `:root` and switched under `@media not print { html[data-theme="dark"] }` so printing stays on clean light surfaces:
  - Surfaces & borders: `--bg`, `--surface`, `--surface-2`, `--border`, `--diagram-bg`, `--diagram-border`, `--formula-bg`, `--formula-fg`, `--ans-bg`, `--stripe`
  - Text & accents: `--text`, `--heading`, `--muted`, `--primary`, `--primary-soft`, `--accent`, `--accent-soft`, `--warn`, `--warn-soft`, `--danger`, `--danger-soft`, `--purple`, `--purple-soft`
- **Dark-mode contrast:** Prefer `currentColor` or the theme variables above by default so diagrams stay legible in both light and dark modes. Static near-black (`#000`, `#0f172a`, `black`) or near-white (`#fff`, `#f8fafc`, `white`) SVG fills/strokes trigger an advisory dark-mode contrast warning.
- **SVG text direction:** Set explicit `text-anchor` and use `direction="rtl"` (or omit `direction` on RTL pages) for Persian `<text>` labels, and `direction="ltr"` for math-only labels or `<tspan>` runs. Using `direction="ltr"` on visible Persian SVG text triggers an advisory warning.

### 5. Practice, Collapsible Solutions & Self-Quiz Recall Tracker

Whenever `markQuizItem(...)` is used on `.qa-item` or `.flashcard` elements, pair it with `<span id="quizScore">` and a `data-qfilter="needs-review"` button inside `.qa-toolbar` (omitting either triggers an advisory warning).

- **Toolbar (`#tab-qa`):**
  ```html
  <div class="qa-toolbar">
    <div class="filter-group">
      <button class="filter-btn active" type="button" data-qfilter="all">همه</button>
      <button class="filter-btn" type="button" data-qfilter="calc">محاسباتی</button>
      <button class="filter-btn" type="button" data-qfilter="desc">تشریحی</button>
      <button class="filter-btn" type="button" data-qfilter="needs-review">نیازمند مرور</button>
    </div>
    <div class="filter-group">
      <span id="quizScore" class="quiz-score" data-label="تسلط">تسلط: 0 / 0</span>
      <button class="filter-btn" type="button" onclick="toggleAllAnswers(true)">نمایش همه</button>
      <button class="filter-btn" type="button" onclick="toggleAllAnswers(false)">پنهان کردن همه</button>
    </div>
  </div>
  ```
- **Q&A / Self-Quiz item:** (`data-show-label` and `data-hide-label` are optional; the runtime falls back to localized Persian/English labels based on `<html lang>`.)
  ```html
  <div class="qa-section" data-qtype="calc">
    <div class="qa-item searchable">
      <div class="qa-top">
        <div class="qa-q">1. صورت سوال...</div>
        <div class="qa-meta"><span class="badge badge-warn">مهم</span></div>
      </div>
      <button class="toggle-ans-btn" type="button" data-show-label="نمایش راهنمای پاسخ" data-hide-label="پنهان کردن پاسخ" onclick="toggleAnswer(this)">نمایش راهنمای پاسخ</button>
      <div class="qa-a ans-hidden">
        <ol class="step-list"><li>گام اول...</li></ol>
        <div class="quiz-actions">
          <button class="quiz-mark-btn got-it" type="button" onclick="markQuizItem(this, 'mastered')">✓ یاد گرفتم</button>
          <button class="quiz-mark-btn review" type="button" onclick="markQuizItem(this, 'review')">↻ مرور دوباره</button>
        </div>
      </div>
    </div>
  </div>
  ```
- **Lecture-mode worked example (`<details class="solution">`):**
  ```html
  <div class="example-block searchable">
    <p><strong>مثال 1:</strong> ...</p>
    <details class="solution">
      <summary>مشاهده راه‌حل گام‌به‌گام</summary>
      <div class="solution-body">...</div>
    </details>
  </div>
  ```
- **Flashcard item:** `.flashcard.searchable` containing `.flashcard-front`, `.flashcard-back.ans-hidden`, and `.quiz-actions`.

---

## Tier 3: Creative Extensions (Encouraged for Capable Models)

When the **Source Material** benefits from custom layouts, interactive simulations, domain-authentic visuals, or extra tabs, extend the **Study Shell** directly through these supported seams:

### 1. Scoped Fragment `<style>` Blocks

- Any `<style>` block outside `<svg>` and `<template>` is automatically hoisted into `<head>` *after* the base shell stylesheet, preserving original order and attributes (`id`, `media`).
- SVG-local `<style>` blocks and `<template>` contents remain untouched in place.
- Wrap dark-mode overrides in `@media not print { html[data-theme="dark"] ... }` so printed output stays clean on white paper.

### 2. Offline Interactive `<script>` Widgets & `window.StudyEngine`

- Executable `<script>` blocks (omitted `type` or JS MIME type) are automatically relocated to the end of `<body>` *after* bundled KaTeX and `study-engine.js`, preserving order. Non-executable data blocks (e.g., `<script type="application/json" id="widget-data">`) remain inside `<main>`.
- Interactive widgets (calculators, live sliders, animated SVGs, `<canvas>` plots) can call the frozen `window.StudyEngine` API:
  - `StudyEngine.renderMath(root?, { reflow?: boolean })` — renders `.tex` and `.tex-block` elements within `root` (defaults to `document`), automatically re-rendering updated text content and optionally triggering reflow (`reflow: false` by default; pass `{ reflow: true }` to opt in).
  - `StudyEngine.reflowMath(root?)` — runs **Relation-First Reflow** across `.tex` and `.tex-block` elements in `root` using each element's nearest non-inline container. Reflow steps through: Stage A (`1.05em` → `0.92em` **Readability Floor**) → Stage B (`.allow-bin-break` on overflowing segments) → Stage C emergency floor (`0.88em` → `0.82em`) → Stage D (`.math-overflow-x` styled scrollbar with edge fade, applied only if an indivisible expression such as a wide matrix still overflows at `0.82em`).
  - `StudyEngine.getTheme()` — returns `'light'` or `'dark'`.
  - `StudyEngine.setTheme(theme)` / `StudyEngine.toggleTheme()` — switches theme and dispatches `study-theme-change` on `document` with `event.detail = { theme }` whenever the theme changes (useful for redrawing `<canvas>` plots or theme-reactive widgets).

### 3. Custom Exam Study Guide Tabs

- In `--mode guide`, the bundler automatically generates header tab buttons from top-level `<section id="tab-<key>" class="tab-panel">` elements in fragment order:
  - Label precedence: `data-tab-label="..."` → built-in localized label (`summary`, `cheat`, `qa`) → humanized `<key>` (e.g., `deep_dive` → `Deep Dive`).
  - Example fourth tab: `<section id="tab-sim" class="tab-panel" data-tab-label="4. Interactive Lab">...</section>`.
  - If no top-level `.tab-panel[id^="tab-"]` exists, the bundler falls back to the default three tabs.
- Header tab switching is strictly scoped to `header .tab-btn[data-tab]` and matching `#tab-<key>` panels, so nested custom `.tab-btn`/`.tab-panel` widgets inside content never interfere with top-level navigation.

### 4. Domain-Authentic Visuals & Modern CSS Colors

- Domain-authentic palettes (resistor color codes, optics spectra, heatmaps, anatomical diagrams) and modern CSS/SVG2 color features (`color-mix()`, `light-dark()`, `var(--x, fallback)`, `context-stroke`, `context-fill`, gradients, translucent overlays) are first-class and pass verification cleanly without warnings.
- Combine inline `<svg>`, `<canvas>`, CSS Grid/Flexbox layouts, or custom cards freely as long as Tier 1 invariants hold and dark-mode/print readability stays intact.

### 5. Language & Direction (`--lang`, `--dir`)

- `scripts/build_html.py` accepts any valid BCP-47 language tag (`fa`, `fa-IR`, `en`, `de`, `ar`, etc.).
- `--dir` defaults to `auto` (selects `rtl` for `fa`, `ar`, `he`, `ur`, `ps`, `sd`, `yi`; `ltr` otherwise) and can be explicitly overridden with `--dir rtl` or `--dir ltr`. Built-in UI chrome uses Persian for `fa*` and falls back to English for other languages.
