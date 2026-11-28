# 0001: Two-Stage Relation-First Math Reflow

status: accepted

We render block equations using KaTeX inline mode paired with `\displaystyle`, then group KaTeX base tokens into indivisible segments terminating at relational operators (`=`, `\implies`, `\to`, `<`, `>`, `\le`, `\ge`, `\mid`) before applying a bounded font-size step-down (hard floor `0.92em`) and targeted binary-operator wrapping fallback.

## Considered Options

- **`overflow-x: auto` on `displayMode: true` blocks:** Rejected because mobile overlay scrollbars fade out on Android/iOS, silently hiding trailing equation terms off-screen.
- **Unconditional CSS `white-space: normal` on all KaTeX tokens:** Rejected because long equations break greedily at early `+`/`-` operators even when keeping the expression intact or breaking at `=` is far more readable.
- **Unbounded scale-to-fit:** Rejected because long equations shrink exponents and fractions below readable sizes on 360px phones.

## Consequences

- Generated HTML must keep prose outside KaTeX and author block equations via `.tex-block` containers rather than raw `$$...$$` display mode when relation-first reflow is active.
- Reflow must re-run via `requestAnimationFrame` whenever hidden containers (inactive tabs, collapsed answers, filtered search results) become visible.
