# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

delegated: static HTML, CSS and JavaScript in `web_static/`, served by Python's standard-library `http.server` from `web.py`. No framework, no build step, no package manager. Chosen so that Selim can explain every line in the interview and so that the install stays at three Python packages. Specified in [docs/work-packages/WP-11-web-interface.md](docs/work-packages/WP-11-web-interface.md); not built yet.

## Users

**Primary: a Kuzey Market employee** in sales, operations or marketing. They write in Turkish and cannot read SQL. They sit at their desk with one question at a time, and they want a figure or a short list that they will act on or pass to someone else. Because they act on the number, a plausible wrong number harms them more than an honest "I cannot answer that".

**Secondary: the engineers who grade the case study.** They watch a live demonstration during a 15-minute presentation and may run the page themselves. They want to see how the system reached its answer: the SQL, the assumptions, the refusals, the time and the cost. That detail stays one click or one line away. It is never in the employee's way.

Confirmed by Selim on 2026-12-26: the employee comes first.

## Product Purpose

The assistant turns a Turkish question into SQLite SQL, runs it read-only, and answers in Turkish with the rows behind the answer. The web page is a second front door to the assistant that the command line already exposes. It adds no ability.

Success means:

- the employee gets a number they can trust, a question back, or an honest refusal, and can tell at once which of the three it is;
- every assumption that changes the number is in front of them;
- an interviewer can see, on the same screen, what the system did to get there.

## Positioning

What a neighbouring "chat with your data" tool could not truthfully claim:

- **The safety rules are enforced by the database engine, not by the prompt.** The connection cannot write and cannot read customer e-mail addresses, whatever the model produces.
- **It states its assumptions.** When a question has more than one reading, the program appends the reading it chose to the answer. The model cannot drop it.
- **It declines.** A question ends in one of five outcomes, and four of them are not an answer.
- **The company's reporting rules are built in:** what counts as revenue, Türkiye time, deleted customers, products on sale.
- **It is measured.** Accuracy is evaluated on two databases, with every run committed.

## Operating Context

- **One person, one machine.** `python web.py --db <path>` serves the page at `http://127.0.0.1:8000`. There is no login and no second user.
- **One question at a time, and each stands alone.** An answer takes 5 to 10 seconds, most of it a required pause between two calls to the model. The only memory is one round of clarification. A reload clears the page.
- **A handful of questions in one sitting.** Earlier answers stay on the page, so that they can be compared (confirmed by Selim on 2026-12-26).
- **The demonstration.** Six example questions on the page double as the demo script: a count, a table, two stated assumptions, the read-only refusal and the personal-data refusal.
- **Another database.** The graders test on a hidden database with the same tables and different data. Nothing on the page may assume particular categories, cities, products or totals.
- **The setting.** Kuzey Market is a fictional online shop. The product is a take-home case study for an AI Engineer position, due 28 December 2026. The page presents itself as the shop's own tool.

## Capabilities and Constraints

**What one reply contains**

- One of five outcomes: `answered` "Yanıtlandı", `clarified` "Netleştirme gerekli", `refused` "Reddedildi", `blocked` "Engellendi", `failed` "Başarısız".
- The answer sentence, which already ends with its assumptions ("Varsayım: …") and, when rows were cut, a note saying so.
- The result rows with their column names. The assistant returns at most 500; the page shows at most 100.
- The SQL that ran, or the last SQL tried when the question failed.
- Diagnostics: seconds in total, in the model and in the database; model calls; input and output tokens; estimated cost in USD on the paid tier; repair attempts; whether the fallback sentence was used; model names.

**Constraints future work must keep**

- **Turkish interface.** Any font the page ships must cover ğ, ş, ı, İ, ö, ü and ç.
- **Nothing is loaded from another host.** The content security policy is `default-src 'self'`: no CDN, no web-font service, no analytics. Fonts and images may ship as files in `web_static/` (confirmed by Selim on 2026-12-26). Each added file needs its own line in the server's fixed file table and in the static-file test. The chosen look uses neither: system fonts and no images.
- **No inline script or style.** The same policy blocks `<script>` and `<style>` bodies and `style="..."` attributes. All CSS lives in `style.css` and all JavaScript in `app.js`.
- **Every value is written as text.** Rows come from the database and sentences from a model, so the page uses `textContent` and never builds HTML from them. Answers cannot contain rich text or Markdown.
- **Table cells are shown as returned.** The page cannot tell an amount from a customer id or a year, so it does not format numbers in the table. The sentence above carries the formatted number.
- **The page sends a question and never SQL.** The SQL on screen is for reading.
- **Nothing is stored.** No `localStorage`, `sessionStorage` or cookies; answers contain customer names.
- **E-mail addresses never appear.** A value that looks like one is shown as "[e-posta gizlendi]".
- **Explainable code.** Selim defends every line in an interview. Plain JavaScript in small functions, with `app.js` under about 200 lines.
- **Usable at 375 px and at 1280 px.**

**Out of scope, by decision:** memory of earlier questions, charts, CSV download, a dark theme, streaming, login, HTTPS, several users.

## Brand Commitments

- **Name on the page:** "Kuzey Market Veri Asistanı".
- **In-world.** The page is Kuzey Market's internal tool. It does not mention the case study or its author (confirmed by Selim on 2026-12-26).
- **No identity exists.** Kuzey Market is fictional: there is no logo, colour, typeface or guideline to honour. Any identity is new work.
- **The look is the category standard, by choice.** A chat thread like the assistants employees already use, at Gemini's level of finish. Selim chose it on 2026-12-26 over two more distinctive directions. Convention is the commitment: every control is the standard one, nothing is added for flavour, and none of the reference product's own marks is used. The look and its states are in [docs/web-design-brief.md](docs/web-design-brief.md).
- **A developer console would feel wrong** (Selim, 2026-12-26): no dark ground, and monospace only for SQL.
- **Voice, already written** in `nl2sql/messages.py`: polite formal Turkish ("siz"), short, plain, honest about a limit, and followed by what the assistant can do. For example: "Bu sistem veritabanında yalnızca okuma yapabilir; kayıt ekleme, güncelleme veya silme işlemlerini gerçekleştiremem. Verilerle ilgili bir soru sorarsanız yardımcı olabilirim."
- **The fixed messages are not to be reworded.** The refusal texts are graded and the tests assert on them, including the phrase "yalnızca okuma".

## Evidence on Hand

- `ecommerce_dev.db`: fictional data for 2025, with 2,850 orders, 450 customers, 119 products and 13 categories.
- Real questions, SQL, rows and answers from committed runs: `eval/runs/*/results.json`. Use these for any mock-up content.
- `sample_questions.json` and `eval/questions.json`: the question sets.
- Evaluation results under `eval/runs/`. The final runs are not made yet, so no accuracy figure belongs on the page.
- **Absent, and not to be invented:** a logo, photographs, a real company, real users, testimonials, usage data.

## Product Principles

1. **A wrong number is worse than no number.** The outcome of a question is never ambiguous: an answer, a question back, a refusal and a failure cannot be mistaken for one another.
2. **What was assumed is part of the answer.** An assumption is never a footnote the employee can miss.
3. **The employee first, the evidence within reach.** Technical detail is available to whoever wants it and costs the employee nothing.
4. **The same truth as the command line.** The page shows the strings and rows the batch output holds, and nothing reinterpreted.
5. **Explainable to the last line.** Where a plain solution and a clever one both work, the plain one ships.

## Accessibility & Inclusion

Established in the web work package: the page works with the keyboard alone, keeps focus visible, announces a new answer through a live region, never uses colour as the only signal of an outcome, and declares `lang="tr"`.

Open: no formal standard has been set. WCAG 2.2 AA is the working target until Selim says otherwise.
