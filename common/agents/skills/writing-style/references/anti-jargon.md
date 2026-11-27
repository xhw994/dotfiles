# Anti-Design-Doc Register

Load when writing or reviewing an ERD, design doc, technical spec, RFC, or any long-form doc for engineers. Extends Rule 2 (long words) and Rule 5 (jargon) with a swap table for the register move — the corporate design-doc phrasing that engineers never say out loud.

## Rule of Thumb

If you can't imagine an engineer saying this phrase out loud in a hallway conversation with a teammate, don't write it in a design doc. Design docs are engineers talking to each other, not consultants pitching a slide deck.

## Swap Table

| Banned | Replace with |
|---|---|
| `load-bearing` | `the key idea` / `the whole reason` / `what actually matters` (or drop the labeling and just state the fact) |
| `worth calling out` / `worth noting` | drop the phrase; let the sentence stand |
| `it should be noted that` | drop |
| `notably` / `importantly` (as sentence openers) | drop |
| `a common misread` / `a common misconception` | `people sometimes assume X — it doesn't` |
| `this matters for X` | `the key thing: …` or fold the fact into the surrounding sentence |
| `where the platform is heading` | `where we're going` / `the direction we're going` |
| `mature spec` / `battle-tested` | `fully written up` / `well-proven` |
| `first-class citizen` | rewrite — say what specifically it supports |
| `north star` | drop or say the actual goal |
| `unlock` (as verb — "unlock value", "unlock a capability") | `enable` / `make possible` / drop |
| `leverage` (as verb) | `use` |
| `posture` (as in "our posture on X") | `stance` / `approach` |
| `surface area` (as jargon — "reduce surface area") | `scope` / `code paths` / say what specifically |
| `footprint` (as jargon) | `size` / `scope` |
| `bespoke` (in engineering context — "bespoke code path") | `custom` / `special` / `one-off` |
| `on purpose thin` | `thin on purpose` (word order) |
| `by design` at the end of sentence | often droppable; keep only when it's the point |

## Rewrite Patterns

**Labeling the important part instead of just saying it:**
- Before: `"This matters for parity: the target renders every placement type."`
- After: `"The key thing: the target renders every placement type."`

**Consultant-voice framing around a correction:**
- Before: `"A common misread is to assume X. It does not."`
- After: `"People sometimes assume X. It doesn't."`

**Self-referential doc scaffolding:**
- Before: `"The migration proposed here"`
- After: `"This migration"`

**Vision language that softens a concrete fact:**
- Before: `"Aligned with where the platform is heading."`
- After: `"Matches where we're going."`

**Announcing that something is important before saying it:**
- Before: `"This is worth calling out because it looks like a blocker and is not."`
- After: `"One thing to head off: this looks like a blocker but isn't."`

## What NOT to Swap

These stay — they're precise engineering terms, not register-jargon:

- `blast radius` in an incident postmortem — established term of art
- `attack surface` in a security context — precise
- `hot path` / `cold path` — precise runtime terms
- `load-bearing` when literally describing a structural dependency in code (e.g. a comment on a line others depend on) — precise; still prefer plain phrasing in prose
- `by design` when the reader would otherwise think it's a bug
