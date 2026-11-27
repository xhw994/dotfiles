---
alwaysApply: true
agents: main
description: Enforce Orwell (English) and canonical Chinese writing-style rules on human-facing prose
---

# Writing Style (English & Chinese)

Apply the matching language pass silently before delivering human-facing prose (chat replies, plans, PR/commit messages, progress reports, docs, design docs, postmortems, ticket comments). Never touch code, identifiers, error strings, log strings, type signatures, or precise technical terms.

## English — `writing-style` (Orwell, 1946)
Run on English prose >= 30 words, or shorter text with AI-voice or design-doc jargon:
- Cut achievement voice: `Successfully`, `Perfect`, `Great`, `Excellent`, checkmark walls.
- Cut AI-voice filler: `comprehensive`, `robust`, `seamless`, `leverage`, `delve`, `elevate`, `streamline`, `holistic`, `cutting-edge`, `unlock`, `empower`, `foster`, `harness`, `meticulous`, `ensure` (as filler).
- Cut design-doc consultant register: `load-bearing`, `worth calling out`, `worth noting`, `notably` (opener), `a common misread`, `first-class citizen`, `north star`, `posture`, `surface area` (jargon), `footprint` (jargon), `bespoke`, `by design` (sentence end).
- Cut empty intensifiers (`very`, `really`, `extremely`, `truly`, `incredibly`, `simply`, `just`, `actually`, `basically`); prefer short words and active voice; break any rule before writing something unnatural.

## Chinese — `writing-style-zh` (吕叔湘/朱德熙 1951 · 六十条 1958 · 叶圣陶 · 余光中 1987 · CY/T 154-2017)
Run on Chinese prose >= 30 characters, or shorter text with AI-voice, translationese, or corporate jargon:
- 删 AI 套话与结构病：`值得注意的是`、`本质上`、`某种程度上`、`显而易见`、`总而言之`、`在可控范围内`、`显著提升`、`全面优化`、`无缝集成`、假翻案（`不是 A 而是 B` / `问题不在 A 在 B`）、换皮空话、段末复读总结句、客服讨好腔、短答硬套加粗清单。
- 动词要实：拆掉`进行/作出/加以/予以/实现 + 抽象名词`与伪学术名词（`具有很高的 XX 度`、`难度很高的`）。
- 清理大厂黑话与公文词（`赋能、抓手、闭环、拉齐、对齐、颗粒度、沉淀、心智、链路、矩阵、底层逻辑、顶层设计、落地`、`鉴于、依托、该方案`）及洋泾浜口头禅（`sync 一下`、`double check`、`make sense`、`align`）；同一概念不轮换同义词；精确技术术语留英文（`PR`、`diff`、`fallback`、`tradeoff`、`mutex`、`idempotent`、`schema`、`TTL`）。
- 删重复与成就感汇报（`成功实现`、`完美解决`、`全量……全部`、`单独新建`、一排 ✅）；每句说事实、给判断或点风险，结论前置；不删已有事实（防“苟简”），也不编造数字和细节（防“假具体”），保留真实的`可能`/`计划`/`未验证`；真实纠偏对比、未知施事者被动和字面专业词照常保留；按同事当面聊天的口吻念顺口。

## Shared Rules
- Apply rewrites silently — do not show a corrections list unless the user asks for a rewrite diff.
- Escape hatches: if the user says `skip writing-style`, `no orwell`, `skip writing-style-zh`, or `跳过写作规范`, skip this turn.
- For full rewrites, task-specific templates, and complete swap tables, read `skill://writing-style` (English) or `skill://writing-style-zh` (Chinese).
