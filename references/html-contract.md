# HTML Fragment Contract

Author only the inner `<main>` content HTML fragment; `scripts/build_html.py` wraps it with Vazirmatn, KaTeX, CSS, and the reflow JS engine.

## 1. Mode Containers

- **`--mode guide` (Exam Study Guide):** Wrap content in three tab panels:
  - `<section id="tab-summary" class="tab-panel active">...</section>`
  - `<section id="tab-cheat" class="tab-panel">...</section>`
  - `<section id="tab-qa" class="tab-panel">...</section>`
- **`--mode notes` (Lecture Notes):** Write `.card` sections directly inside the fragment (no `.tab-panel` wrappers).

## 2. Math Markup & Hygiene

- **Inline math:** `<span class="tex">P(Z &lt; 1.65) = 0.9505</span>`
- **Display/formula block:**
  ```html
  <div class="formula-block tex-block">
    Z_1 = \dfrac{X_1 - \mu_1}{\sigma_1} = \dfrac{13 - 12}{2} = 0.5
  </div>
  ```
- **Always escape `<` and `>`** inside `.tex` / `.tex-block` as `&lt;` and `&gt;`.
- **Keep KaTeX strictly ASCII/LaTeX-only:** place Persian words outside `.tex` / `.tex-block`.
- **Never end a Persian sentence on a bare `.tex` + period:** write `... برابر <span class="tex">...</span> است.` or move into `.formula-block`.
- **Use `\dfrac` and `\exp\!\left(...\right)`** instead of `\frac` inside `e^{...}` superscripts. Whenever `\exp` is used, include a clarifying note right beside it:
  - Persian: `<p class="exp-note">نکته: نماد <span class="tex">\exp(u)</span> دقیقاً همان <span class="tex">e^u</span> است و برای خوانایی توان در موبایل استفاده شده است.</p>`
  - English: `<p class="exp-note">Note: <span class="tex">\exp(u)</span> is the same as <span class="tex">e^u</span>, written this way so nested exponents stay legible on mobile.</p>`

## 3. Core Components

- **TOC & numbered section cards:** Number major sections sequentially (`۱.` / `1.`) and match them in `.toc-links`; number worked examples sequentially too (`مثال ۱:` / `Example 1:`):
  ```html
  <nav class="toc">
    <div class="toc-title">فهرست سریع مباحث</div>
    <div class="toc-links">
      <a href="#sec-1">۱. عنوان مبحث اول</a>
    </div>
  </nav>
  <article class="card searchable" id="sec-1">
    <div class="card-header">
      <h2>۱. عنوان مبحث اول</h2>
      <span class="badge">فصل ۱</span>
    </div>
    ...
  </article>
  ```
- **Callout boxes:** `.def-box` (definitions), `.note-box` (professor notes / exam emphasis), `.tip-box` (tricks/shortcuts), `.trap-box` (common exam mistakes).
- **Source photo citation:** Use a single compact grouped tag such as `<span class="source-tag">IMG_1011–1040</span>` (or `اسلاید ۵ تا ۹` / `Pages 5–9`) in `.card-header` or one inline row instead of stacking raw filenames.
- **Cheat sheet grid & rows:**
  ```html
  <div class="cheat-grid">
    <div class="cheat-card teal searchable">
      <h3>عنوان <span class="badge badge-teal">فصل ۱</span></h3>
      <div class="formula-row">
        <span>قانون اهم</span>
        <span class="tex">V = I R</span>
      </div>
    </div>
  </div>
  ```
- **Responsive card-tables (`<= 640px`):** Add `class="resp-table"` on `<table>` and `data-label="Column Header"` on every `<td>` (`<td class="nowrap-cell" data-label="...">` for short row labels).
- **Theme-adaptive inline SVGs:** Wrap `<svg viewBox="0 0 ...">` inside `<div class="circuit-box">` and style every `fill`/`stroke` with `currentColor` or theme CSS vars (`--muted`, `--primary`, `--accent`, `--warn`, `--danger`, `--purple`, `--surface-2`, `--border`, and `-soft` fills)—no hardcoded hex/rgb/named colors. Set explicit `text-anchor`, use `direction="rtl"` on Persian `<text>` and `direction="ltr"` on math-only `<text>`, leave generous padding so labels clear lines and box edges, and omit the SVG when a diagram is too dense to lay out cleanly.

## 4. Practice, Collapsible Solutions & Self-Quiz Tracker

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
- **Q&A / Self-Quiz item:**
  ```html
  <div class="qa-section" data-qtype="calc">
    <div class="qa-item searchable">
      <div class="qa-top">
        <div class="qa-q">۱. صورت سوال...</div>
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
    <p><strong>مثال ۱:</strong> ...</p>
    <details class="solution">
      <summary>مشاهده راه‌حل گام‌به‌گام</summary>
      <div class="solution-body">...</div>
    </details>
  </div>
  ```
- **Flashcard item:** `.flashcard.searchable` containing `.flashcard-front`, `.flashcard-back.ans-hidden`, and `.quiz-actions`.
