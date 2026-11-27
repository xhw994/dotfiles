# Task-Specific Prompts

Load when the prose surface (SKILL.md Step 1) matches one below. Each section adds rules to the six.

## § PR/commit

For every commit message and PR description: state what changed and why in plain words. No achievement language, no `comprehensive`, no `robust`. Apply the six writing rules before delivering. A reviewer should know what this does in one read.

Structure:
- Commit subject: verb in imperative, under 72 chars, no period. "Fix null deref in cart merge" not "Fixed a comprehensive null dereference bug that was occurring in the cart merge flow".
- Commit body (optional): one paragraph on the why. Skip if the subject is self-explanatory.
- PR title: same shape as a commit subject.
- PR description: What changed. Why. How to test. That's it. Skip sections that don't apply.

Kill list for this surface: `Successfully`, `Perfect`, `comprehensive`, `robust`, `seamless`, achievement checkmarks, "This PR...".

## § docs

For a README, doc page, or changelog: readers skim, then read. Front-load the answer.

- Every heading names the thing, not the process. "Configure the client" not "Configuration".
- Every bullet is one claim. If it needs a "however" or a semicolon, split it.
- Every code block is runnable or clearly marked as pseudo.
- No "Welcome to X!" opener. Start with what it does.
- Changelogs: past tense, verb-first, no achievement voice. "Added X. Fixed Y. Removed Z."

Apply the six rules to every prose sentence.

## § landing

Rewrite this landing page copy under the six writing rules. One concrete claim per line. Short words, active voice. Run the swap test on every line: if a competitor could paste it unchanged onto their page, rewrite it or delete it.

Extra rules:
- Every hero line names a specific thing the product does. No "Reimagine X" or "The future of Y".
- Every proof point has a number, a name, or a concrete example. "10x faster than Redis for our workload" > "Blazing fast performance".
- Cut every superlative that lacks a comparison. "Fastest" needs "than X".

## § session-report

Report progress in plain sentences: what changed, what failed, what comes next. No emoji checkmarks, no `Successfully`, no `Perfect`, no wall of bullets. Start with three lines; add detail only when it changes the next action.

Template:
```
Changed: <one sentence>
Failed / open: <one sentence, or "nothing">
Next: <one sentence, or "waiting on you">
```

Expand only if the user asks or if a decision blocks progress.

## § rewrite

Rewrite this text applying the six writing rules. First list every violation: each stale phrase, each long word with its short replacement, each cuttable word, each passive construction. Then give the rewrite. Keep every fact, number and name unchanged.

Output format:
```
Violations:
- Rule 1: "at the end of the day" (stale metaphor) → cut
- Rule 2: "utilize" → "use"
- Rule 3: cut "very" (x3)
- Rule 4: "was designed by the team" → "the team designed"

Rewrite:
<the new text>
```

Only show the violations section if the user asked to see it, or if this is a "rewrite this" request where the diff is the point.
