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

- **Section card & TOC:** `<nav class="toc">...` + `<article class="card searchable" id="sec-1">...`
- **Callout boxes:** `.def-box` (definitions), `.note-box` (professor notes / exam emphasis), `.tip-box` (tricks/shortcuts), `.trap-box` (common exam mistakes).
- **Source photo citation:** `<span class="source-tag">IMG_1234.jpg</span>`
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
- **Inline vector diagrams:** Wrap `<svg viewBox="0 0 ...">` inside `<div class="circuit-box">` and add `direction="ltr"` on any `<text>` with math signs (`-a`, `P(Z < 1.65)`).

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
