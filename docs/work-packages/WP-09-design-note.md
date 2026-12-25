# WP-09: Design note

**Status:** todo
**Depends on:** WP-01 (only so the repository layout exists). Reads `docs/architecture.md`
**Wave:** 2 (parallel with WP-02, WP-03, WP-04, WP-07)
**Estimated effort:** 45–60 minutes
**Grading weight this serves:** design note (15%)

## Goal

`docs/tasarim-notu.md`: one page, in Turkish, answering the brief's question. If this system moved to an environment with 200 tables, real personal data, and the company's Oracle database, what would change? The brief names five angles: security, authorisation, schema size, SQL dialect, cost. The graders are looking for "the ability to see real-world risks and trade-offs".

Fifteen percent of the grade rides on about 500 words. Each sentence should carry a decision and its price.

## File you own

`docs/tasarim-notu.md`

## How to write it

Follow `docs/CLAUDE.md`: Selim's voice, first person, plain Turkish. **At most 550 words**; count them before you finish.

Shape: two sentences of framing, then one short section per angle, then two sentences on what stays the same. Under each angle, say what changes, why, and what it costs. The sentence form "X yerine Y, çünkü Z; bedeli W" does the work.

Start from what the current system actually does (`docs/architecture.md`), because the strongest note is the one that says "this mechanism I rely on today does not exist there". Do not list every idea below; choose the ones with a real trade-off and cut the rest. A page that makes eight sharp points beats one that names twenty.

**Verify every Oracle-specific statement against Oracle's documentation before writing it.** The points below are from general knowledge and are a starting list, not checked facts. A wrong claim about Oracle in front of people who run Oracle costs more than leaving the claim out.

## Material to choose from

### What does not survive the move

- **The authorizer.** Today's security boundary is SQLite's authorizer callback, which Oracle does not have. The boundary moves into the database's own privilege system.
- **The whole schema in the prompt.** Six tables fit; two hundred do not, and accuracy falls well before the context window fills.
- **Fixed `+3 hours`.** A string modifier is acceptable for one country with no daylight saving; a real system uses proper time-zone types.
- **The free tier.** Its terms allow human review of prompts. With real personal data it is not an option.

### Security

- A dedicated database account that has `SELECT` on a set of curated views and nothing else: least privilege, enforced by Oracle, independent of our code.
- Read-only transactions and a statement timeout set on the connection; row limits in the query; database-side resource limits per session so one bad query cannot starve production.
- Run against a reporting replica, not the transactional database.
- Validate generated SQL with a real parser for the Oracle dialect before sending it, since there is no engine callback to lean on. Trade-off: a second parser can disagree with the database, which is exactly what the current design avoided.
- Audit every question, generated query and requesting user.
- Prompt injection through data grows with 200 tables of free text; result rows stay marked as data and the output filter stays.

### Personal data

- Classify columns; the model is never shown, and the account can never read, the sensitive ones. Masking or redaction at the database layer, so the protection does not depend on our application.
- KVKK: where the data goes matters. Result rows reach the LLM in the answer step. Options: a model hosted in-house, or a provider under a contract with no retention and a suitable region; and replacing names with placeholders before the wording call and restoring them after. Trade-off: in-house models are weaker and need hardware; placeholders add a step that can itself fail.

### Authorisation

- Today everyone sees everything. In a company, the assistant must not become a way around permissions: a marketing user asking about salaries must get what their own account would get.
- The query runs as the asking user, or as a role mapped from them, so that the database's row- and column-level policies apply. The schema shown to the model is filtered by the same role, so it cannot even propose a table the user may not read.
- Cached answers are keyed by role. Trade-off: fewer cache hits, more connections.

### Schema size

- Retrieve before generating: index table and column descriptions, fetch the most relevant few for the question, add the tables that join them. This is the bonus item skipped at six tables and essential at two hundred. Trade-off: a table missed by retrieval is a wrong answer that looks right.
- A semantic layer: curated views and named metric definitions ("ciro") owned by the data team, so the model composes vetted building blocks. Trade-off: someone must own and maintain it; this is a people cost, not a token cost.
- The quality of column descriptions becomes the limit. Two hundred tables usually means cryptic names and duplicated concepts.
- Value hints cannot list everything; they need an index of their own.
- Evaluation is split by business domain, and the regression set grows with every reported mistake.

### SQL dialect

- Oracle differs in ways that break silently: row limiting, date and time-zone functions, string functions, hierarchical queries, and the fact that an empty string is NULL. Turkish case and sort rules are a session setting there, where today they are a hand-written expression.
- The prompt's patterns and the few-shot bank are rewritten for the dialect, and the eval set is re-verified on Oracle. The pipeline shape does not change.
- Ask the database for the execution plan before running: it validates the SQL and gives a cost estimate that can refuse a runaway query. Trade-off: one more round trip per question.

### Cost

- Tokens: retrieval shrinks the prompt; the stable part of the prompt is cached; the cheap model keeps writing the sentence; frequent questions are answered from a cache.
- Database: the plan-cost gate, the replica, and resource limits. An analyst's badly phrased question must not become a full scan of the largest table.
- People: the semantic layer, the descriptions and the eval set need an owner. This is the largest cost and the easiest to leave out of a design note.

### What stays the same

The pipeline (plan, check, execute, repair, word), failing closed, stating assumptions, and measuring every change on a held-out set before it ships.

## Acceptance checks

- The file exists, is in Turkish, and covers all five angles the brief names, each with at least one explicit trade-off.
- At most 550 words. On Windows PowerShell: `(Get-Content docs/tasarim-notu.md -Raw -Encoding UTF8 -split '\s+').Count`.
- Every Oracle-specific claim in it has been checked against Oracle's documentation; list the pages you checked in your hand-off notes.
- It refers to at least two concrete mechanisms of the current system and says what replaces each.
- It reads as one person's judgement. No bullet list of every technology that exists.

## Out of scope

- Building any of it.
- Diagrams. One page of prose is what was asked for.

## Interview notes for Selim

Expect the interviewers to pick one paragraph and push on it. For each angle, be ready with the alternative you rejected and why. The most likely questions:

- "Why not just give the model the whole schema with a large-context model?" Cost per question, and accuracy drops as irrelevant tables crowd in.
- "Who is the database user?" The asking employee or their role, never a shared super-account.
- "What is the first thing you would build?" The read-only account on curated views and the audit log: they bound the damage of everything else.

## Hand-off notes

_Fill in when done: the word count, the Oracle documentation pages you checked, which points you cut and why._
