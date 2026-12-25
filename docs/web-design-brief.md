# Web page design brief

What the page built in [WP-11](work-packages/WP-11-web-interface.md) looks like, how it behaves on screen, and why. Product facts are in [PRODUCT.md](../PRODUCT.md). The server, the API and the tests are in WP-11.

Selim chose the direction on 26 December 2026.

## 1. Job and audience

A Kuzey Market employee in sales, operations or marketing, at a desk by day, asks a handful of questions in one sitting. They cannot read SQL, and they act on the number they get. The page has one job: take a Turkish question and show what came back, so that nobody can mistake a refusal, a question back or a failure for an answer.

The interviewers are the second audience. They want the SQL, the time and the cost. That evidence sits under each reply, one click or one line away.

## 2. Outcome and proof

- The employee asks by typing or by pressing an example, and reads the answer sentence first.
- Each reply opens with its outcome as a word. The assumptions are in the answer sentence, at the same size as the answer.
- The proof is the product's own: the rows the query returned, the SQL that ran, and the measured seconds, tokens and cost.

## 3. Direction

**The category standard, on purpose: a chat thread like the assistants employees already use, at the craft level of Gemini.**

Selim picked it from three sketches. The other two were a departure board and an invoice form.

- **Why:** nobody has to learn the page. A reader who has used any chat assistant knows where to type and where the reply appears, so the page disappears into the task.
- **Cost:** a chat suggests that the assistant remembers the conversation, and this one does not. Three things on the page say so: the note under the composer, the notice that appears during a clarification, and the line that names the question a reply answers.
- **Convention is the commitment.** Every control is the standard one. Nothing is added for flavour.
- **The reference sets the level of finish.** The page takes Gemini's spacing, calm and consistency. It takes none of Gemini's own marks: no spark, no gradient text, no Google typeface.

What the look consists of:

| Part | Decision |
|---|---|
| Ground | White. Light only: the page is used at an office desk by day |
| Type | The system font stack, one family. No font files ship |
| Colour | One accent for the action (Sor, links, focus). One soft surface tint for the question bubble, the composer, table heads and the SQL block. Outcome colours carry meaning and appear only on outcomes |
| Shape | Fully round for controls and pills, softly rounded boxes for tables and code |
| Density | One reading column of 760 px. An answer line holds at most 68 characters |
| Images and icons | None. Every control is a word |

## 4. Scope and boundaries

- **One screen,** production-ready, from 375 px to 1280 px and wider.
- **Anti-goals:**
  - a developer console (Selim's words): no dark ground, and monospace only for SQL;
  - a bubble, an avatar or a mascot for the assistant;
  - emoji or symbols in place of words;
  - charts and number formatting in tables;
  - anything stored in the browser.
- **Not to be touched:** the fixed Turkish messages in `nl2sql/messages.py`, the answer string, and the API in WP-11.

## 5. States and ranges

**Ranges the layout must hold**

| Content | Smallest | Typical | Largest |
|---|---|---|---|
| Question | 1 word | 1 sentence | 1,000 characters |
| Answer | 1 short sentence | 2 to 3 sentences with assumptions | about 15 lines, with line breaks |
| Rows | none | 1 to 12 | 100 shown, of up to 500 returned |
| Columns | 1 | 2 to 4 | about 10 |
| SQL | none | 1 to 5 lines | about 30 lines |
| A session | 1 question | 5 to 10 | about 20 |

**States**

| State | What the employee sees |
|---|---|
| First run | A heading and one sentence above the examples, shown while the thread is empty |
| Waiting | The question bubble, then a soft line that counts the seconds: "Yanıt hazırlanıyor… 4 sn". The composer and the examples are disabled |
| `answered` | Green pill "Yanıtlandı", the answer, the rows, the SQL, the cost line |
| `clarified` | Amber pill "Netleştirme gerekli" and the question the assistant asks back. The notice appears above the composer |
| `refused` | Soft red pill "Reddedildi" and the reason |
| `blocked` | Solid red pill "Engellendi" and the reason. It is solid because the safety layer stopped a query |
| `failed` | Grey pill "Başarısız", the message, and "Denenen son SQL" when there is one |
| The request was not accepted, or the server cannot be reached | Grey pill "Gönderilemedi" and the error text |
| More rows than fit | The rows box scrolls inside itself, with the column names fixed at its top. Past 100 rows a note says how many are shown |
| A wide result | The rows box scrolls sideways inside itself. The page never does |
| An empty cell | "NULL", muted and italic |

Every reply from the assistant ends with the cost line, whatever its outcome. A request that was not accepted has none, because nothing ran.

A refusal or a failure keeps a full reply in the thread. It is never dimmed, collapsed or removed.

## 6. Interaction and layout

**Three regions, top to bottom**

1. **Header:** the name on the left; the database file, the model and "yalnızca okuma" on the right. On a narrow screen that line wraps under the name.
2. **Thread:** one centred column, oldest question first.
3. **Dock,** fixed to the bottom of the window: the examples, the clarification notice when it applies, the composer, and the note "Her soru tek başına yanıtlanır; önceki sorular hatırlanmaz."

**One exchange**

- **The question** is the only bubble: on the right, in the surface tint.
- **The reply** is plain text on the page, on the left, with no bubble. Its parts, in order:
  1. the outcome pill;
  2. when the reply answers an earlier question after a clarification, a small line that names that question;
  3. the answer, with its line breaks kept;
  4. the rows, in a box as wide as its content needs and at most about 12 rows tall;
  5. the SQL, folded;
  6. the cost line, small and muted.
- **Spacing shows what belongs together:** a question sits close to its own reply and far from the reply above it.

**Behaviour**

- **Asking:** Enter or "Sor". The question bubble and the waiting line appear at once. The page scrolls so that the new question is at the top of the window. The employee then reads the answer sentence first, even when a long table follows.
- **When the reply lands,** it replaces the waiting line, and the cursor returns to the composer.
- **Examples** ask at once. They wrap on a wide screen and become one line that scrolls sideways on a narrow one.
- **Clarification:** the notice appears above the composer with a "Vazgeç" button, and the placeholder changes to "Yanıtınızı yazın…". WP-11 holds the logic.
- **Focus** is always visible: a ring in the accent colour. The composer's outline thickens and turns to the accent.
- **Motion** marks a change of state and nothing else: a question and its reply each arrive in 180 ms. The waiting line does not animate, because its seconds already count up. With reduced motion on, nothing moves.

## 7. Constraints and open decisions

**Constraints a builder must keep**

- No inline `<style>` and no `style` attribute: the content security policy blocks both, and the page would lose its styling without an error on screen. Every visual rule is in `style.css`. The script changes class names and the `hidden` attribute.
- Every value is written with `textContent`. Line breaks in an answer are shown by CSS, not by markup.
- Colour is never the only signal: each outcome has its word.
- Every text colour pair on the page has a contrast ratio of at least 4.5 to 1. The lowest for text in use is 6.4; the examples drop to 4.5 while a question runs and they are disabled. The outlines of the examples and of the composer have 4.5 to 1 against the page.
- The page works with the keyboard alone. A rows box that scrolls can take focus and has a name for a screen reader. A screen reader hears a new reply once and does not hear the seconds tick.
- `app.js` stays under about 200 lines. Anything that would add a function belongs in CSS, or is left out.

**Values.** The colours, sizes and spacing are in `web_static/style.css`. That file began as the style block of a reference page that drew every state with no script. WP-11 deleted the reference when the real page existed; git history keeps it as `docs/work-packages/WP-11-page-reference.html`.

**Open, for Selim**

| Decision | Proposed |
|---|---|
| First-run text, which is new | "Verilerle ilgili bir soru sorun" and "Sorunuzu Türkçe yazın ya da aşağıdaki örneklerden birini seçin. Asistan veritabanında yalnızca okuma yapar." |
| The label for a request that was not accepted, which is new | "Gönderilemedi" |
| The line that names the question a reply answers, which is new | "Yanıtlanan soru: …" |
| Accessibility standard | WCAG 2.2 AA, as a working target |
