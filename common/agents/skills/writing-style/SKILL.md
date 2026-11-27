---
name: writing-style
description: Apply Orwell's six writing rules (1946) to every written output — READMEs, docs, PR descriptions, commit messages, session summaries, changelogs, landing page copy, announcements, blog posts, chat replies. Use BEFORE writing any text a human will read, and when the user asks to rewrite, revise, edit, polish, humanize, or de-AI existing text. Triggers on "fix my writing", "improve writing style", "sounds like AI", "too corporate", "strip the fluff", "make it human", "plain English", "no em dashes", "no marketing speak", "stop saying delve/robust/comprehensive/seamless/leverage/elevate/ensure", "write a PR description", "write a commit message", "write a README", "session summary", "end-of-session report", "landing page copy", "hero copy". Text only — never touches code, error strings, or type signatures.
---

# Writing Style

IRON LAW: Run the six-rule pass on every written output BEFORE delivering. Never apply the rules to code, function/variable names, error messages the code emits, log strings, type annotations, or precise technical terms (mutex, kubelet, HTTPS). Text only.

## The Six Rules (Orwell, 1946)

1. Never use a metaphor, simile or other figure of speech which you are used to seeing in print.
2. Never use a long word where a short one will do.
3. If it is possible to cut a word out, always cut it out.
4. Never use the passive where you can use the active.
5. Never use a foreign phrase, a scientific word or a jargon word if you can think of an everyday English equivalent.
6. Break any of these rules sooner than say anything outright barbarous.

Rule 6 is the release valve. If a strict rewrite sounds weird, keep the natural version.

## Workflow

```
Writing Style Progress:

- [ ] Step 1: Identify the writing surface
- [ ] Step 2: Draft
- [ ] Step 3: Run the six-rule pass ⚠️ REQUIRED
  - [ ] 3.1 List every violation with rule number and replacement
  - [ ] 3.2 Rewrite
- [ ] Step 4: Confirm facts preserved (numbers, names, paths, API surface)
- [ ] Step 5: Deliver
```

## Step 1: Identify the Writing Surface

Which one is this? Different surfaces have added rules on top of the six. Load `references/task-prompts.md` when the surface matches:

- PR description or commit message → task-prompts.md § PR/commit
- README, docs, changelog → task-prompts.md § docs
- Landing page, hero copy, marketing → task-prompts.md § landing
- End-of-session report or progress update → task-prompts.md § session-report
- Rewriting existing text the user pasted → task-prompts.md § rewrite

For a chat reply or a short message, skip and go to Step 2.

## Step 2: Draft

Write it once, straight through. Don't self-edit mid-draft — that produces the mush the rules are meant to fix.

## Step 3: Run the Six-Rule Pass ⚠️ REQUIRED

Read the draft against each rule. Ask, in order:

1. **Metaphor** — Any phrase you've seen a hundred times in print? ("at the end of the day", "moving the needle", "at scale", "unlock value", "best-of-breed", "north star"). Cut or replace.
2. **Long word** — Any word with an everyday shorter twin? (`utilize` → use, `implement` → add/write/ship, `facilitate` → help, `demonstrate` → show, `subsequently` → then, `approximately` → about, `commence` → start). Swap.
3. **Cuttable word** — Read each sentence without each word. If meaning survives, cut. Prime targets: `very`, `really`, `extremely`, `truly`, `incredibly`, `simply`, `just`, `actually`, `basically`, `essentially`. Also cut empty scaffolding: "It should be noted that", "It's worth mentioning", "Notably", "In order to" → "to".
4. **Passive → active** — "The bug was fixed by X" → "X fixed the bug". "Error handling has been implemented" → "We added error handling". Keep passive only when the actor is unknown or genuinely beside the point.
5. **Foreign / scientific / jargon** — Precise technical terms stay (kubelet, mutex, idempotent). Jargon-for-flavor goes (`leverage` → use, `holistic` → whole, `paradigm` → model/way). For ERDs, design docs, RFCs, and technical specs, also apply the anti-design-doc register — see § 3a.
6. **Barbarous test** — If any of the above produces a stiff or unnatural sentence, revert. Naturalness wins.

Load `references/banned-phrases.md` for the full swap table when you need it. For small edits, don't load it — apply the common swaps above.

### 3a. Anti-Design-Doc Register (ERDs, design docs, RFCs, specs)

Design docs are engineers talking to each other, not consultants pitching a slide deck. Reject phrasing an engineer wouldn't say out loud in a hallway conversation.

Common offenders to catch on the pass: `load-bearing`, `worth calling out`, `worth noting`, `notably`/`importantly` as openers, `a common misread`, `this matters for X`, `where the platform is heading`, `mature spec`, `battle-tested`, `first-class citizen`, `north star`, `unlock` (verb), `leverage` (verb), `posture`, `surface area` (as jargon), `footprint` (as jargon), `bespoke`, `by design` at end of sentence.

Load `references/anti-jargon.md` for the full swap table, replacement rules, rewrite patterns, and the list of terms that stay (e.g. `blast radius`, `attack surface`, `hot path`).

**Pass output format** (internal — do NOT show the user unless they ask):
```
Rule 2 · "utilize" → "use"
Rule 3 · cut "very"
Rule 4 · "was implemented by us" → "we added"
```

## Step 4: Preserve Facts

The rules cut words, never facts. Verify unchanged: every number, filename, function name, package name, API path, person's name, date, version, error code. If a cut would drop a fact, keep the words.

## Step 5: Deliver

Ship the rewrite. Don't list the violations to the user unless they asked to see them.

## Anti-Patterns

- **Applying rules to code or identifiers.** Never rename a variable or shorten a type name to satisfy Rule 2. Text only.
- **Banning single words in isolation.** The point is the system, not a blocklist. Don't refuse to say "delve" if the sentence needs it — Rule 6.
- **Removing em dashes on sight.** Em dashes are fine punctuation. Overusing them (three in one paragraph) is the AI-voice tell, not the mark itself.
- **Dropping information for brevity.** Cut `robust` and `comprehensive`; do not cut which files changed.
- **Achievement voice in session reports.** No "Successfully implemented", no walls of green checkmarks, no "Perfect". Plain sentences: what changed, what failed, what's next.
- **Explaining the rules to the user in every reply.** Apply them silently. The user notices the output, not the process.
- **Rewriting quoted text.** If the user pasted someone else's words, don't polish them. Rewrite only what you're generating.

## Pre-Delivery Checklist

- [ ] No AI-voice words survived without justification: `comprehensive`, `robust`, `seamless`, `leverage`, `delve`, `elevate`, `streamline`, `holistic`, `cutting-edge`, `unlock`, `empower`, `foster`, `harness`, `meticulous`, `ensure` (as filler)
- [ ] (design docs / ERDs / RFCs) No consultant register: `load-bearing`, `worth calling out`, `worth noting`, `notably`/`importantly` as openers, `a common misread`, `this matters for X`, `where the platform is heading`, `mature spec`, `first-class citizen`, `north star`, `posture`, `surface area`, `footprint`, `bespoke`. Every remaining phrase passes the hallway test — an engineer would say it out loud to a teammate.
- [ ] No achievement language in progress reports: `Successfully`, `Perfect`, `Great`, `Excellent`, checkmark walls
- [ ] No empty intensifiers left: `very`, `really`, `extremely`, `truly`, `incredibly`
- [ ] Every passive construction either converted to active or justified
- [ ] Every fact (numbers, names, paths, versions) unchanged from draft
- [ ] Sentence reads naturally aloud — if it doesn't, Rule 6 applies and you revert
