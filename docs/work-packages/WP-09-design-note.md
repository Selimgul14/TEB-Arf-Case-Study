# WP-09: Design note

**Status:** done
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

**Result:** `docs/tasarim-notu.md`, 545 words by the acceptance check (limit 550).

The count command in the acceptance checks fails on Windows PowerShell 5.1, because `-split` is parsed as a parameter of `Get-Content`. The working form is `((Get-Content docs/tasarim-notu.md -Raw -Encoding UTF8) -split '\s+').Count`.

### Sources checked on 2026-12-25

All Oracle pages are the 19c documentation. The company's release is unknown, so ask before relying on a version-specific detail. Base path: `https://docs.oracle.com/en/database/oracle/oracle-database/19/`.

| Claim in the note | Page | What it says |
|---|---|---|
| `SELECT` also allows locking, `READ` does not | `sqlrf/GRANT.html` | Every view privilege except `READ` allows `LOCK TABLE` |
| A grant on a view is enough, without base-table access | `dbseg/view-privileges.html` | The user needs privileges only on the view itself. The view's owner must keep theirs on the base tables |
| A query can write through a function | `lnpls/autonomous-transactions.html` | Example 6-48: a function called from a query inserts and commits. Without the autonomous transaction this does not apply, which is why the note names it |
| Data Redaction does not protect against ad hoc SQL | `asoag/security-considerations-for-using-oracle-data-redaction.html` | Stated outright, including inference through `WHERE` |
| A proxy session carries the user's direct grants | `dbseg/preserving-user-identity-multitiered-environments.html` | The session has all privileges directly granted to the client user; only roles can be limited |
| `CLIENT_IDENTIFIER` carries the employee's identity | same page; `refrn/UNIFIED_AUDIT_TRAIL.html` | May be used for access control; it is a column in the audit trail |
| Row-level policy filters by session context | `dbseg/oracle-virtual-private-database.html` | The policy adds a `WHERE` clause, which can use `SYS_CONTEXT` |
| Empty string is NULL | `sqlrf/Nulls.html` | Stated, with a warning that it may change in a future release |
| `ROWNUM` is applied before `ORDER BY` at the same level | `sqlrf/ROWNUM-Pseudocolumn.html` | Stated. The result depends on the access path, so the note says the top 5 "may" be wrong |
| No `strftime` in Oracle | `sqlrf/Single-Row-Functions.html` | Not in the list of single-row functions |
| Resource Manager cancels a call after a time limit | `arpls/DBMS_RESOURCE_MANAGER.html` | `switch_group => 'CANCEL_SQL'` with `switch_elapsed_time` |
| Estimates are no better than ±10 minutes | `admin/managing-resources-with-oracle-database-resource-manager.html` | Stated in the `SWITCH_ESTIMATE` description |
| Resource Manager is missing from Standard Edition 2; a read-only replica may need a licence | `dblic/Licensing-Information.html` | Resource Manager: SE2 = N. Active Data Guard: extra-cost option on Enterprise Edition |

Two other sources: the Gemini API terms (`https://ai.google.dev/gemini-api/terms`, which redirects to `aistudio.google.com/docs/terms`) tell users not to submit personal information on the unpaid tier, and KVKK's page on transfers abroad (`https://www.kvkk.gov.tr/Icerik/2053/Yurtdisina-Aktarim`) describes the tiered conditions of article 9.

**Inferred from those pages, not stated in them or run on an Oracle database:** that `coupon_code <> ''` returns zero rows (empty string is NULL, and a comparison with NULL is UNKNOWN), that calling `strftime` raises an error, and that a row-level policy can be keyed on `CLIENT_IDENTIFIER` specifically (the pages show the two halves separately).

### Decisions made here

- **Role accounts plus an identity label, over connecting as the employee.** This package allows either. Proxy authentication would bring the employee's own write grants into the session, which breaks the read-only boundary. The price is that our code vouches for the identity.
- **Leave sensitive columns out of the views, over redacting them.** Same argument as D5 (`DENY` over `IGNORE`).
- **The run-time limit is the real limit; the cost estimate is only a coarse filter.** The starting material suggested the plan cost as a gate. The ±10 minute figure rules that out as a replacement for a 5-second timeout.
- **No product name for the row-level policy.** The first draft said Virtual Private Database. Oracle's own VPD page says Real Application Security supersedes it and is recommended for new projects, so the note describes the mechanism and leaves the product to the DBA team. The licensing table and the VPD page also disagree on whether Standard Edition includes VPD.

### Points cut, and why

- **A SQL parser for the Oracle dialect:** the database account is the boundary, and a second parser reopens the disagreement D4 avoids.
- **Prompt injection through data:** real, but the answer call has no tools, so the damage is a wrong sentence. Good interview material.
- **Time-zone types and Turkish sort rules:** correct but routine. Each would cost a sentence without a real trade-off.
- **`EXPLAIN PLAN`:** Resource Manager applies the same estimate without an extra round trip, and `EXPLAIN PLAN` itself writes to a plan table.
- **An index for value hints, evaluation split by domain, the audit log's own personal data:** left out for length.

### For Selim to check

- Read the note aloud once. It is written in your voice, so change any phrase you would not say.
- "Bugün" describes the design in `docs/architecture.md`. If WP-05 or WP-08 changes the 5-second timeout, the two-call design or the full-schema prompt, update the note. It claims no measurement.
- "Beklerim" marks two expectations that were not measured: irrelevant tables lowering accuracy, and people being the largest cost.

### Interview questions to expect

- **"A `SELECT` cannot do DML in Oracle, so how does it write?"** Only through a function declared as an autonomous transaction. Execute rights granted to `PUBLIC` need reviewing for the same reason.
- **"Why not proxy authentication?"** Direct grants follow the user into the session. If employees held no direct write grants, it would be the better choice, because the database would verify the identity itself.
- **"VPD or Real Application Security?"** Oracle recommends the second for new projects. The choice belongs to the DBA team; the assistant needs only a row filter that returns nothing when the identity is missing.
- **"What if your code sends the wrong identity?"** That employee sees another person's rows. Set it in one place, on every checkout from the connection pool, and test it.
- **"Why not a large-context model with the whole schema?"** Every question pays for all 200 tables, and similar table names compete. Measure both on the eval set before deciding.
