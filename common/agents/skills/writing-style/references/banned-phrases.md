# Banned Phrases and Swaps

Load only when you're doing a full rewrite and want the extended table. For small edits, the common cases in SKILL.md Step 3 are enough.

## AI-Voice Words → Plain Replacements

| Instead of      | Try                        |
|-----------------|----------------------------|
| comprehensive   | full, complete, every, all |
| robust          | works, solid, holds up     |
| seamless        | smooth, direct, no gaps    |
| leverage        | use                        |
| utilize         | use                        |
| implement       | add, write, ship, build    |
| facilitate      | help, let, allow           |
| demonstrate     | show                       |
| elevate         | raise, improve, lift       |
| streamline      | simplify, shorten          |
| holistic        | whole, full                |
| cutting-edge    | new, recent                |
| best-in-class   | (cut it)                   |
| unlock          | open, enable, let          |
| empower         | let, help                  |
| foster          | build, grow                |
| harness         | use                        |
| meticulous      | careful                    |
| meticulously    | carefully                  |
| delve into      | look at, dig into          |
| ensure (filler) | (usually cuttable)         |
| in order to     | to                         |
| approximately   | about                      |
| subsequently    | then, later                |
| commence        | start                      |
| terminate       | end, stop                  |
| additional      | more                       |
| numerous        | many                       |
| sufficient      | enough                     |
| requires        | needs                      |
| assist          | help                       |
| obtain          | get                        |
| purchase        | buy                        |
| endeavor        | try                        |
| paradigm        | model, way                 |
| ecosystem (metaphor) | stack, world, system  |

## Empty Intensifiers → Cut

| Word          | Rule 3 verdict |
|---------------|----------------|
| very          | cut            |
| really        | cut            |
| extremely     | cut            |
| truly         | cut            |
| incredibly    | cut            |
| simply        | cut            |
| just          | cut (usually)  |
| actually      | cut            |
| basically     | cut            |
| essentially   | cut            |
| literally     | cut            |
| quite         | cut            |
| rather        | cut            |
| somewhat      | cut            |

## Empty Scaffolding → Cut or Replace

| Instead of                    | Try             |
|-------------------------------|-----------------|
| It should be noted that       | (cut)           |
| It's worth mentioning that    | (cut)          |
| It's important to note that   | (cut)           |
| Notably,                      | (cut)           |
| Interestingly,                | (cut)           |
| In fact,                      | (cut)           |
| Of course,                    | (cut)           |
| Needless to say,              | (cut)           |
| At the end of the day,        | (cut)           |
| When it comes to X            | For X           |
| The fact that                 | that            |
| In terms of                   | for, about, on  |
| With respect to               | for, about, on  |
| Due to the fact that          | because         |
| For the purpose of            | to, for         |
| In the event that             | if              |
| Prior to                      | before          |
| Subsequent to                 | after           |
| A number of                   | several, some   |
| A majority of                 | most            |

## Achievement Language (session reports, PRs, commits) → Kill

| Instead of              | Try                     |
|-------------------------|-------------------------|
| Successfully X          | X (just say it worked)  |
| Perfect!                | (cut)                   |
| Great!                  | (cut)                   |
| Excellent!              | (cut)                   |
| Comprehensive fix       | Fix (say what it fixed) |
| Robust solution         | (describe what it does) |
| Elegant approach        | (describe the approach) |
| ✅ Done                 | Done                    |
| 🎉 Shipped              | Shipped                 |

## Marketing Metaphors → Kill or Replace

| Instead of              | Try                          |
|-------------------------|------------------------------|
| moving the needle       | (say the actual metric)      |
| at scale                | for large workloads (or cut) |
| north star              | goal                         |
| game-changer            | (cut)                        |
| next-generation         | new                          |
| under the hood          | inside                       |
| out of the box          | by default                   |
| first-class             | (cut, or say what it does)   |
| enterprise-grade        | (cut, or say what it does)   |
| production-ready        | ready to run                 |
| battle-tested           | tested in production         |

## What NOT to Swap

Keep these — they're precise, not jargon-for-flavor:

- Named technical terms: HTTPS, TCP, kubelet, mutex, semaphore, idempotent, monotonic, atomic
- Named tools and libraries: React, Postgres, Redis, Kafka, Kubernetes
- Product / company / person names
- Error codes, HTTP status codes, exit codes
- File paths, function names, package names, environment variables
- Domain terms of art the reader will know (retail: "SKU", finance: "T+1", ML: "logits")
