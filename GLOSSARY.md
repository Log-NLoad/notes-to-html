# Notes-to-HTML Domain Glossary

Canonical vocabulary for transforming class notes, whiteboard pictures, and professor PDFs into offline, mobile-first interactive HTML study documents.

## Language

**Source Material**:
Raw inputs supplied for a conversion run, such as whiteboard photographs, handwritten student notes, or professor lecture PDFs and slides.
_Avoid_: Raw dump, attachments

**Session Scope**:
The explicit lecture, chapter, or page range declared for a single conversion run; topics outside this boundary are excluded.
_Avoid_: Full syllabus, unfiltered notes

**Lecture Notes**:
A single-scroll interactive HTML study document covering one lecture session, optionally paired with an **Obsidian Companion**.
_Avoid_: Raw transcript, session dump

**Exam Study Guide**:
A multi-tab interactive HTML preparation document organized into a Conceptual Summary, Formula Cheat Sheet, and Practice Bank, optionally paired with an **Obsidian Companion**.
_Avoid_: Mega-doc, plain summary

**Obsidian Companion**:
An editable, Obsidian-native Markdown study note paired with a **Lecture Notes** or **Exam Study Guide** document inside a user's Obsidian vault.
_Avoid_: MD export, vault copy

**Formula Cheat Sheet**:
A high-density reference section grouping constants, unit prefixes, core laws, and comparison tables for rapid exam lookup.
_Avoid_: Formula appendix, equation dump

**Editorial Expansion**:
Reorganizing source material logically, filling skipped derivation steps, and silently correcting minor board arithmetic slips while explaining why each step holds.
_Avoid_: Blind transcription, silent fabrication

**Missing Context Marker**:
An explicit placeholder inserted whenever source photographs or notes omit part of a problem statement, leave parameters unwritten on a qualitative sketch, or contain illegible values, preventing invented exam prompts or guessed data.
_Avoid_: Guessed prompt, silent omission

**Source Inventory**:
A pre-authoring transcription record capturing every problem's givens, signs, subscripts, target variables, visual diagrams, and omitted or illegible items directly from visual or handwritten **Source Material** before **Editorial Expansion**.
_Avoid_: Scratch dump, rough draft

**Relation-First Reflow**:
Reflowing overflowing equations cleanly after relational operators before falling back to binary operators only when an indivisible segment still exceeds viewport width.
_Avoid_: Horizontal scrolling, arbitrary line breaks

**Readability Floor**:
The strict minimum display scale below which math expressions, exponents, and subscripts are never shrunk on narrow screens.
_Avoid_: Shrink-to-fit, micro-scaling

**Self-Quiz Recall Tracker**:
An interactive recall workflow where solutions start hidden and the learner marks each item as mastered or needing review against a live score counter.
_Avoid_: Static answer key

**Session Mini-Grill**:
A bounded 1–3 round alignment interview run at the start of a skill invocation to confirm Session Scope, language, mode, and optional interactive features.
_Avoid_: Blind generation

**Document Verification Tier**:
The two-level severity classification separating blocking structural invariants from non-blocking advisory lint hints so weaker-model quality checks never reject valid documents.
_Avoid_: Flat error list, hard guardrail, blocking warning

**Study Shell**:
The self-contained offline HTML, CSS, and JavaScript wrapper (bundled fonts, KaTeX, theme tokens, header controls, and runtime) into which a **Content Fragment** is assembled.
_Avoid_: Base template, wrapper page

**Content Fragment**:
The authored study body HTML—optionally including scoped `<style>` and interactive `<script>` blocks—passed to the bundler to produce a standalone study document.
_Avoid_: Raw HTML, body snippet, main-only fragment

**Study Engine**:
The bundled client-side runtime exposed to offline interactive widgets for on-demand KaTeX rendering, **Relation-First Reflow**, and theme synchronization.
_Avoid_: Reflow script, shell JS

**Prose Companion**:
An optional external bilingual writing skill paired with a conversion run for deterministic surface typography cleanup and non-blocking prose quality diagnostics.
_Avoid_: Built-in humanizer, prose filter
