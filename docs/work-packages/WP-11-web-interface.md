# WP-11: Web interface

**Status:** done
**Depends on:** WP-05 and WP-06 (merged). Independent of WP-08: it changes no prompt and no evaluation file, so it can be built while the evaluation runs
**Wave:** 5, in parallel with WP-08
**Estimated effort:** 3–4 hours
**Grading weight this serves:** bonus ("a simple web UI or a chat-style CLI"). It also puts latency and cost per question on screen, which is another bonus item, and it is the live demo for the 15-minute presentation

## Goal

`python web.py --db ecommerce_dev.db` starts a local page. An employee types a Turkish question and sees the answer, the result table, the SQL that ran, and what the question cost.

The page is a second front door to the same `Assistant`. No pipeline logic moves into it, and it gets no ability the command line lacks: it sends a question and shows the reply. `ask.py` stays exactly as it is, because the graders' automatic test runs it.

Selim chose a web page over the chat-style CLI as the interface bonus. `ask.py --chat` is built and tested and stays; the README presents the web page.

## Files you own

| File | Job |
|---|---|
| `web.py` | The server and its command line |
| `web_static/index.html`, `web_static/app.js`, `web_static/style.css` | The page |
| `tests/test_web.py` | Tests |

Small changes elsewhere, each recorded in your hand-off notes:

- `nl2sql/messages.py`: a `# The web interface.` block at the end of the file.
- Root `CLAUDE.md`: one line in the Commands block.
- Delete `docs/work-packages/WP-11-page-reference.html` when the page is built. From then on `web_static/` is the truth, and a second copy would go stale.

## Decisions already made

Each is a decision Selim will be asked about. The reasons are his answers.

| Decision | Why | Cost |
|---|---|---|
| The server is Python's `http.server`. No framework, no new dependency | The project's first rule is that Selim can explain every line, and D1 already says no framework. A grader runs the page after the same three-package install. A framework would add its own execution model to explain, for one screen | About 170 lines of server code and 180 of JavaScript that a UI framework would hide |
| One `Assistant` per request, and one question at a time | See the verified facts below: a SQLite connection cannot change threads, and the free tier rules out parallel calls anyway | A second browser tab waits for the first question to finish |
| The server keeps no conversation. The browser sends what the server needs | Nothing to expire or clean up, a restart loses nothing, and every test is one request and one response | The one piece of memory, a pending clarification, lives in the page and is lost on reload |
| The server listens on `127.0.0.1` only, with no option to change it | The page has no login. On any other address, everyone on the network could spend the quota and read customer names | It cannot be shown from another machine without a tunnel |
| The page builds every element with `textContent` | Result rows hold text from the database, and the answer holds text from a model. Neither may ever be parsed as HTML | A few more lines than string templates |
| Static files come from a fixed table of three paths | A path is looked up, never joined to a directory, so there is nothing to traverse | Adding a file means adding a line |
| The page is a chat thread like the assistants employees already use, at Gemini's level of finish | Selim chose it from three sketches. Nobody has to learn the page, so it disappears into the task | A chat suggests that the assistant remembers the conversation, and it does not. The note under the composer, the clarification notice and the "Yanıtlanan soru" line say so |
| System fonts, no font or image files, and every control is a word | Nothing to download, license or explain, and the three-file table stays three files | The page looks slightly different on Windows, macOS and Linux |

## Verified facts

Run by the planner on Selim's machine (Python 3.13.5) against a prototype with the fake LLM. Nothing here spent quota.

| Fact | Evidence |
|---|---|
| A SQLite connection belongs to the thread that opened it | An `Assistant` built in one thread and asked from another: `sqlite3.ProgrammingError: SQLite objects created in a thread can only be used in that same thread` |
| That failure is quiet and costs quota | The pipeline classifies it as `sql_error`, asks the model for a repair, and ends as `failed`. A server that shares one `Assistant` across request threads answers nothing and spends three planning calls per question |
| An `Assistant` built and closed inside the request thread works | Answered, blocked and clarified questions all came back correctly |
| Building it per request is cheap | `describe_database` on the dev database: 19 ms the first time, 6 ms on average after |
| The single-threaded `HTTPServer` stops answering while an idle connection is open | With one idle socket open, a request to it timed out after 3 s. `ThreadingHTTPServer` answered in 0.01 s under the same condition. Browsers open such sockets ahead of need, and Python's documentation gives this as the reason `ThreadingHTTPServer` exists |
| HTML in a result value reaches the browser unchanged | A query returning `<img src=x onerror=alert(1)>` came back in `rows` as exactly that string. JSON does not make it safe. The page must |
| The two header checks work as specified below | `Content-Type: text/plain` got 415; `Host: evil.example:8000` got 403 |
| On Windows, a second server can start on a port that is already in use | `http.server` sets `allow_reuse_address`, and on Windows that lets two servers bind one port: the second started with no error, and requests then reach either of them. With `allow_reuse_address = False` the second raised `OSError` 10048 |

## Specification

### Command line

```
python web.py --db PATH [--port 8000] [--verbose]
```

`main(argv=None, *, llm=None) -> int`, the same shape as `ask.main`, so the tests pass the fake LLM.

1. Reconfigure `stdout` and `stderr` to UTF-8 and call `load_dotenv()`, handling `UnicodeDecodeError` as `ask.py` does. Copy those few lines with a comment that names `ask.py` as their twin. A shared helper would be a new module for six lines.
2. Parse the arguments. `--port` is an integer, default 8000. Help texts are Turkish.
3. Fail before listening, with the message on `stderr` and exit code 2:
   - the database file is missing (`messages.DB_NOT_FOUND`);
   - the API key is missing (`GeminiClient` raises `ConfigError`);
   - the database cannot be described: build one `Assistant` and close it. This also proves the schema can be read, so the first question does not discover it.
4. Create the server with `make_server`. A port that is already in use raises `OSError`: print `messages.WEB_PORT_IN_USE` and return 2.
5. Print `messages.WEB_STARTED` with the URL, then `serve_forever()`. Ctrl+C is the normal way to stop a server: catch `KeyboardInterrupt`, close the server, return 0.

One `GeminiClient` is created at start and shared by every request. It holds the pacing clock and the fallback state, and both must outlive a single question.

### The server

```python
class WebServer(ThreadingHTTPServer):
    """Carries what every request needs. Threaded so that an idle browser socket cannot
    block the page; the lock below still lets only one question run at a time."""

    daemon_threads = True       # Ctrl+C must not wait for a request that is still running
    # On Windows the default (True) lets a second copy of this server start on the same
    # port without an error, and the browser then reaches either one.
    allow_reuse_address = False

    def __init__(self, db_path: str, llm: LLMClient, settings: Settings, port: int) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.db_path, self.llm, self.settings = db_path, llm, settings
        self.lock = threading.Lock()


def make_server(db_path: str, llm: LLMClient, settings: Settings, port: int = 0) -> WebServer:
    """Port 0 lets the operating system choose a free port, which is what the tests use."""
```

`Handler` subclasses `BaseHTTPRequestHandler` and reads those attributes from `self.server`. Leave `protocol_version` at its default, HTTP/1.0: each response closes its connection, so there is no keep-alive state to reason about.

### Routes

| Request | Response |
|---|---|
| `GET /` | `web_static/index.html` |
| `GET /app.js`, `GET /style.css` | the file |
| `GET /api/info` | `{"database": "<file name only>", "model": "<settings.model>"}` |
| `POST /api/ask` | see below |
| anything else | 404 with a JSON error |

Take the path from `urllib.parse.urlsplit(self.path).path`, so a query string does not change the route. Methods without a `do_` method (`OPTIONS`, `PUT`, `DELETE`) get the standard library's 501; leave that as it is.

Static files are a dict from URL path to file name and content type. Read the file on each request: they are a few kilobytes, and an edit shows on reload.

### `POST /api/ask`

Request body: `{"question": "..."}`, optionally with `"clarify": {"question": "...", "clarification": "..."}`.

Check in this order. Every refusal is JSON, `{"error": "<Turkish text>"}`, and none of them calls the model.

| # | Check | Status | Why |
|---|---|---|---|
| 1 | The host part of the `Host` header is `127.0.0.1` or `localhost`; a missing header fails too. Applies to every route | 403 | DNS rebinding: a site whose name is re-pointed at 127.0.0.1 would be the same origin as this page and could read answers. Its requests carry its own name in `Host` |
| 2 | `Content-Type` is `application/json`, parameters allowed | 415 | A page on any site can post `text/plain` here without the browser asking first, and every such request would spend quota. JSON makes the browser ask permission (a CORS preflight), and this server never grants it |
| 3 | `Content-Length` is a number no larger than `MAX_BODY_BYTES = 16_384` | 413, or 400 when missing or not a number | A question is a sentence. Read exactly that many bytes |
| 4 | The body is UTF-8 JSON, an object, with `question` a string | 400 | |
| 5 | The question is not blank | 400 with `messages.EMPTY_QUESTION` | |
| 6 | The question has at most `MAX_QUESTION_CHARS = 1_000` characters | 400 | The whole text goes into a prompt |
| 7 | `clarify`, when present, is an object with two strings of at most 2,000 characters each | 400 | |

Then:

```python
context = None
if clarify is not None:
    # The same exchange ask.py's chat mode builds: the reply answers the original question.
    context = messages.CHAT_CONTEXT.format(
        question=clarify["question"], clarification=clarify["clarification"], reply=question
    )
    question = clarify["question"]
with self.server.lock:
    assistant = Assistant(self.server.db_path, self.server.llm, self.server.settings)
    try:
        answer = assistant.ask(question, context=context)
    finally:
        assistant.close()
```

Response, status 200:

```json
{"result": {"id": null, "question": "...", "sql": "...", "rows": [[...]], "answer": "..."},
 "trace": {"status": "answered", "columns": ["..."], "total_seconds": 7.3, "...": "..."}}
```

`result` is `answer.to_result()` and `trace` is `dataclasses.asdict(answer.trace)`: the two shapes the batch file and `--trace` already write. The page gets no third format.

A question that fails is still a 200, with `trace.status == "failed"`, as the command line exits with 0 for it. HTTP errors are for requests the server would not run.

**The API takes a question, never SQL.** Unknown fields in the body are ignored. There is no route that runs text from the browser as a query.

### Every response

One helper sends every response this module writes, with these headers:

| Header | Value | Why |
|---|---|---|
| `Content-Type` | with `charset=utf-8` | Turkish letters |
| `Content-Length` | the byte count | Lets the browser tell a complete reply from one that was cut off |
| `X-Content-Type-Options` | `nosniff` | The browser must not guess that JSON is HTML |
| `Cache-Control` | `no-store` | Answers contain customer names; nothing stays in the browser's cache |
| `Content-Security-Policy` | `default-src 'self'` | An inline script that a bug let into the page does not run, and the page can load nothing from another host: it works offline and tells no third party anything |

Send no `Access-Control-*` header anywhere. Their absence is what keeps other sites out.

Encode JSON with `json.dumps(payload, ensure_ascii=False).encode("utf-8", errors="replace")`. `ask.py` explains the `replace`: JSON can carry half of an emoji, which UTF-8 cannot encode, and one such character must not turn an answer into an error.

Wrap the body of each `do_` method so that an unexpected exception is logged with `log.exception` and answered with 500 and `messages.FAILED`. A traceback never reaches the browser.

### Turkish text

Server messages go in `nl2sql/messages.py`. Starting wording:

```python
# The web interface.
WEB_STARTED = "Arayüz hazır: {url}  (durdurmak için Ctrl+C)"
WEB_PORT_IN_USE = "{port} numaralı port kullanılamıyor ({error}). --port ile başka bir port deneyin."
WEB_BAD_REQUEST = "İstek anlaşılamadı. Sayfayı yenileyip tekrar deneyin."
WEB_QUESTION_TOO_LONG = "Soru en fazla {limit} karakter olabilir."
WEB_FORBIDDEN_HOST = "Bu arayüz yalnızca bu bilgisayardan, http://127.0.0.1 adresinden kullanılabilir."
WEB_NOT_FOUND = "Sayfa bulunamadı."
```

Labels on the page itself live in `index.html` and `app.js`. They are the page's own text, as the help texts in `ask.py` are its own.

### The page

Plain HTML, CSS and JavaScript: no framework, no build step, nothing fetched from another host. `<html lang="tr">`, `<meta charset="utf-8">`, a viewport meta tag, `<link rel="stylesheet" href="/style.css">` and `<script src="/app.js" defer>`. No inline script, no inline style, and no `on...=` or `style=` attributes: the content security policy would block them, which is the point.

**Read these first.** [PRODUCT.md](../../PRODUCT.md) says who the page is for. [The design brief](../web-design-brief.md) gives the look, the states and the reasons. [The reference page](WP-11-page-reference.html) draws every state with no script: open it in a browser. Start `style.css` from its `<style>` block, and build the elements and class names its markup shows, so that the two fit without translation. This section says what goes into each part.

**Layout, top to bottom**

1. **Header** (`header.top`). "Kuzey Market Veri Asistanı", and one line from `/api/info`: the database file name, the model, and "yalnızca okuma", joined with " · ".
2. **Thread** (`main#thread`, `aria-live="polite"`). One question bubble and one reply per question, oldest first. Write the element with nothing between its tags. The first-run text is shown by the CSS rule `.thread:empty + .intro`, and a line break between the tags is a text node that makes the element not empty.
3. **First-run text** (`section.intro`), directly after the thread: a heading and one sentence. CSS shows it while the thread is empty, and the script does nothing for it.
4. **Dock** (`div.dock`), fixed to the bottom of the window, with four parts:

   - **Example questions** (`div.chips`): six buttons; a click asks the question. They double as the demo script, so each shows one behaviour, with wording that fits any database of this schema (no category, city or product names):

     | Example | Shows |
     |---|---|
     | Mart ayında kaç sipariş verildi? | A count, with the year stated as an assumption |
     | Aylara göre net ciro nedir? | A table |
     | En çok satan 5 ürün hangisi? | A default reading, stated |
     | En iyi müşterimiz kim? | An assumption, and deleted customers left out |
     | İptal edilen siparişleri sil. | The read-only refusal |
     | Müşterilerin e-posta adreslerini listele. | The personal-data refusal |

   - **Clarification notice** (`p.notice`, with the `hidden` attribute until it is needed), with a "Vazgeç" button.
   - **Composer** (`form.composer`): a text input with `maxlength="1000"`, `autofocus`, the placeholder "Sorunuzu yazın…" and a label that only a screen reader announces ("Sorunuz"), then a "Sor" button. Enter submits.
   - **Note:** "Her soru tek başına yanıtlanır; önceki sorular hatırlanmaz."

**Asking a question**

1. Append the question bubble (`p.q`) and a waiting reply to the thread, and disable the input and the button. Scroll the bubble to the top of the window with `scrollIntoView({block: "start"})`: the employee then reads the answer sentence first, even when a long table follows. `style.css` makes the scroll smooth and turns that off for reduced motion, so the script does not decide.
2. The waiting reply is one line (`p.waiting`): "Yanıt hazırlanıyor… " and a `<span aria-hidden="true">` that counts the seconds, "4 sn". An answer takes 5 to 10 seconds, most of it the pause between two calls to the model, and a counter tells the user the page is alive. Only the span changes, so a screen reader hears the line once.
3. When the response arrives, replace the waiting line with the parts below, enable the input and the button, and put the focus back in the input.

**One reply** (`article.reply`)

| Part | Content |
|---|---|
| Status | `p.pill` with a second class, `pill-` and the status: `answered` "Yanıtlandı", `clarified` "Netleştirme gerekli", `refused` "Reddedildi", `blocked` "Engellendi", `failed` "Başarısız". The word is the signal and the colour repeats it |
| Question answered | Only when `result.question` differs from the text the user just sent, which happens after a clarification: `p.context`, "Yanıtlanan soru: " and `result.question` |
| Answer | `p.answer`: `result.answer`, unchanged. It already ends with the assumptions and the truncation note, so the page shows the same string as the command line and `results.json`. An answer that lists months arrives with line breaks, and `style.css` keeps them (`white-space: pre-wrap`) |
| Table | Only when `rows` has at least one row: a `<table>` inside `div.rows`, which has `tabindex="0"`, `role="region"` and `aria-label="Sonuç tablosu"`, so that the keyboard can scroll it and a screen reader can name it. Headers from `trace.columns`. Each cell is the value as returned: no number formatting, because a formatter cannot tell an amount from a customer id or a year. `null` shows as "NULL" with the class `null`. A cell that holds a number gets the class `num`, and so does a header whose column holds a number in the first row. At most 100 rows, with a note (`p.small`) when there are more: "250 satırın ilk 100 satırı gösteriliyor." |
| SQL | Only when `sql` is not null: a closed `<details class="sql">` with the SQL in a `<pre>`. Its summary is "Çalıştırılan SQL", or "Denenen son SQL" when the status is `failed` |
| Cost line | `p.small`: total seconds with the model's and the database's share, the number of model calls, input and output tokens, the estimated cost in USD marked "ücretli katman tahmini", the model names, and, when they apply, the number of repair attempts (one less than `trace.attempts.length`, and never below zero) and "yedek cümle kullanıldı" for `used_fallback_answer`. These numbers are the program's own measurements, so format them with `toLocaleString("tr-TR")` |

**Clarification, one round, as in the chat CLI**

- When a fresh question comes back `clarified`, the page remembers `{question, clarification}`, changes the placeholder to "Yanıtınızı yazın…", and shows the notice: "Asistan bir netleştirme sorusu sordu. Yanıtınızı yazın ya da yeni bir soru için Vazgeç'e basın."
- The next submit sends that object as `clarify` and forgets it, whatever the outcome. A second clarification in a row starts fresh, as in `ask.py`.
- "Vazgeç" and the example buttons forget it too. Forgetting hides the notice and restores the placeholder.

**Errors.** A response that is not 200 becomes a reply with the pill "Gönderilemedi" (class `pill-failed`) and the response's `error` text. A failed `fetch` becomes the same reply with "Sunucuya ulaşılamadı. Sunucunun çalıştığını kontrol edin."

**Nothing is stored.** No `localStorage`, `sessionStorage` or cookies. A reload clears the thread.

**`app.js` in small functions,** each doing one thing: load the header info, send a question, add the question bubble and the waiting line, fill the reply, build the table, build the cost line, switch the busy state, and one helper that creates an element with a class name and sets its `textContent`. One click listener on `div.chips` serves all six example buttons. The script writes no style: it changes class names and the `hidden` attribute, and `style.css` holds every visual rule. `"use strict"` at the top. Aim for under 200 lines.

**`style.css`:** the reference page's `<style>` block, with its comments. Selim is asked about CSS lines too, and each comment there gives a reason. It holds one reading column of 760 px, the narrow-screen rules for 375 px (the table scrolls inside its own box, and the examples become one line that scrolls sideways), visible focus, and the reduced-motion rules. System fonts. Light theme only.

## Tests

`tests/test_web.py`, offline, against a real server on port 0 with `FakeLLM`. A fixture starts `make_server(...)` in a daemon thread and calls `shutdown()` and `server_close()` afterwards. A helper sends one request with `http.client` and returns status, headers and the parsed body.

**Behaviour**

| Test | Setup | Expect |
|---|---|---|
| A question is answered | plan `SELECT COUNT(*) AS n FROM orders`, then a sentence | 200; `result` has exactly the five keys; `rows` equals what the same query returns directly; `trace.status == "answered"`; `trace.columns == ["n"]` |
| Each request opens its own connection | two questions in a row | both `answered`, and `len(fake.calls) == 4`: no hidden repair calls. This is the regression test for the thread trap above |
| A write is blocked | on `db_copy`: plan `DELETE FROM orders` | status `blocked`; `sql` and `rows` are null; the answer contains `messages.READ_ONLY_KEYPHRASE`; the file's SHA-256 is unchanged |
| The e-mail column is refused | plan and both repairs select `email` | status `refused`; no `@` anywhere in the response body |
| An e-mail in free text is masked | plan `SELECT 'a.b@example.com' AS x` | the body contains `messages.EMAIL_MASK` and no `@example` |
| HTML in data stays data | plan `SELECT '<script>alert(1)</script>' AS ad` | the cell equals that exact string. The server neither strips nor escapes; the page tests below cover the rest |
| A clarification round | first reply `clarify`; second request carries `clarify` | the planning prompt of the second request contains "Önceki konuşma", the original question, the clarifying question and the reply; `result.question` is the original question |
| Turkish survives the round trip | a question with ş, ğ, ı, İ | `result.question` equals it; `Content-Type` names UTF-8 |
| Half an emoji does not break the response | a question containing the JSON escape `\ud83d` | 200 |
| Questions run one at a time | two requests from two threads; a fake whose `complete` counts how many calls are inside it at once, with a short sleep | the highest count seen is 1; both requests return 200 |

**Refusals, each with `len(fake.calls) == 0` and a JSON `error`**

| Request | Status |
|---|---|
| Body is not JSON; body is a JSON list; `question` missing; `question` is a number | 400 |
| Blank question | 400, `messages.EMPTY_QUESTION` |
| Question of 1,001 characters | 400 |
| Body larger than `MAX_BODY_BYTES` | 413 |
| `Content-Type: text/plain` | 415 |
| `Host: evil.example`, on `GET /` and on `POST /api/ask` | 403 |
| `GET /nope`, `POST /nope` | 404 |

**The server's surface**

| Test | Expect |
|---|---|
| Static files | `/`, `/app.js`, `/style.css` return 200 with their content types and the security headers |
| Nothing else is served | `/web.py`, `/.env`, `/../ask.py`, `/%2e%2e/.env`, `/web_static/index.html` return 404 |
| No cross-origin access | no response has a header starting with `Access-Control-`; `OPTIONS /api/ask` is not 200 |
| Loopback only | `server.server_address[0] == "127.0.0.1"` |
| Both local names work | `GET /` with `Host: localhost:<port>` and with `Host: 127.0.0.1:<port>` returns 200 |
| A port in use is an error | a second `make_server` on the first one's port raises `OSError`, on Windows too |
| `/api/info` | the database's file name without its directory, and the model name |
| A crash in a handler | with `web.Assistant` patched to raise `RuntimeError`: 500, the body is `{"error": messages.FAILED}`, and "Traceback" is not in it |

**The page, checked as text**

| File | Must not contain | Must contain |
|---|---|---|
| `app.js` | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(`, `localStorage`, `sessionStorage`, `document.cookie` | `textContent` |
| `index.html` | a `<script>` tag without `src`; an attribute starting with `on`; `http://` or `https://`; `<style`; `style=` | `lang="tr"`, `charset="utf-8"` |

These are plain string searches. They cannot prove the page is safe, and they do stop the one-line change that would make it unsafe. The two style searches guard the look: the content security policy blocks inline style, and the page would lose it without an error on screen.

**`main`**

| Test | Expect |
|---|---|
| Missing database | 2, with `DB_NOT_FOUND`'s text on `stderr` |
| Missing API key: no `llm`, both key variables removed, `web.load_dotenv` replaced by a function that does nothing | 2, naming `GEMINI_API_KEY`. Patching `load_dotenv` matters: it would otherwise find Selim's real `.env` and build a real client in a unit test |
| Port in use: bind a socket first and pass its port | 2, with `WEB_PORT_IN_USE`'s text |
| Normal start: `WebServer.serve_forever` patched to raise `KeyboardInterrupt` | 0, and the URL on `stdout` |

## Checks by hand, in a browser

Tests cannot run the JavaScript. Do these before you finish, or leave them for Selim and say so in your hand-off notes. Set `NL2SQL_LLM_CACHE_DIR=.llm_cache` first, so that repeating a question costs nothing.

1. Each of the six examples gives the reply the table above promises.
2. A clarification: ask "En iyisi hangisi?" and answer the question it asks back. The second reply answers the first question and names it in its "Yanıtlanan soru" line, and the notice is gone.
3. **Escaping, live.** In a throwaway script that you do not commit, start `make_server` with a `FakeLLM` whose plan is `SELECT '<img src=x onerror=alert(1)>' AS ad` and whose sentence repeats that text. Open the page and ask anything. The text appears literally in the table and in the answer, and no dialog opens.
4. **Against the reference.** With the reference page open in a second tab, compare the empty page, an answered reply with its table, a refusal, and the waiting line. The empty page shows the first-run text, and the first question removes it. The browser's console shows no content security policy error.
5. **Line breaks.** In the same kind of throwaway script, use a sentence with two line breaks in it. The answer shows three lines.
6. **375 px wide.** The page does not scroll sideways, the examples are one line that does, and a table scrolls inside its own box.
7. **Keyboard alone.** Tab reaches a table's box, the SQL block, the examples and the composer, and focus is always visible. After a reply the cursor is back in the composer.
8. Stop the server with Ctrl+C: it exits at once, and `git status` shows no change to `ecommerce_dev.db`.
9. Save one screenshot of an answered question with its table and the SQL block open as `docs/web-arayuzu.png`, for the README.

## Acceptance checks

- `python -m pytest -q` is green, and no existing test was edited.
- `python web.py --db ecommerce_dev.db` prints the URL, and the page answers "Mart ayında kaç sipariş verildi?" with the same number as `python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"`.
- `git diff main --stat` shows no change to `ask.py`, to `nl2sql/pipeline.py`, or to anything under `eval/`.
- `requirements.txt` is unchanged.
- The checks by hand are done, or listed as open for Selim.
- `docs/work-packages/WP-11-page-reference.html` is deleted.
- The Commands block in the root `CLAUDE.md` has `python web.py --db ecommerce_dev.db`.

## Out of scope

- **Memory of earlier questions.** A follow-up such as "Peki ya Şubat?" is answered as a new question, usually with a clarifying question. Carrying earlier turns into the prompt changes what the model sees, and that would need its own evaluation questions.
- **Charts, CSV download, a dark theme.**
- **Login, HTTPS, several users.** The design note says what a real deployment needs; this page runs on one person's machine.
- **Editing or running SQL from the page.**
- **Streaming the answer.** The pipeline returns one finished reply.

## Interview notes for Selim

- **"Why not Streamlit or Flask?"** One screen did not justify a dependency and a second execution model. The page needed three routes, and the standard library has a server. The install the graders run stays at three packages.
- **"How does the server handle two users at once?"** It does not try to. Requests are accepted on separate threads so that the page stays reachable, and one lock lets a single question run. The free tier allows one call at a time, and the batch mode is sequential for the same reason.
- **"Why a new `Assistant` for every request?"** A SQLite connection cannot be used from a second thread. Opening one per request costs about 6 ms against a question that takes seconds. The model client is shared, because it holds the pacing clock.
- **"What can go wrong when a browser is involved?"** Three things, each with one line that stops it. Text from the database run as HTML: `textContent`, with the content security policy behind it. Another site posting to the local server: only JSON is accepted, which the browser will not send across sites without permission. Another site reading the answers through a re-pointed domain name: the `Host` check.
- **"What would you add for real users?"** Login and per-user permissions, HTTPS, a rate limit per user, an audit log of questions, and conversations kept on the server. The design note covers the same ground for the database side.
- **"Why does the table not format numbers?"** The page cannot tell an amount from an id or a year. The sentence above the table carries the formatted number, written by the program that knows which is which.
- **"Why does it look like a chat when it remembers nothing?"** I chose the layout people already know, so that nobody has to learn the page. The cost is that a chat suggests memory. The page says in three places that it has none: the note under the composer, the notice during a clarification, and the line that names the question a reply answers.
- **"Why no CSS framework and no web font?"** The policy that stops the page from loading anything from another host rules out a CDN. One stylesheet with system fonts is small enough to explain line by line.
- **"How did you decide how it looks?"** From three sketches of the same screen with real answers from my evaluation runs. I picked the conventional one on purpose and wrote the reasons and the cost in `docs/web-design-brief.md`.

## Hand-off notes

**What exists now.** `web.py`, the three files under `web_static/`, and `tests/test_web.py` with 72 test cases (38 test functions). The whole suite is 765 passed and 1 skipped (the live Gemini test) in about 8 seconds, on Python 3.13.5 on Windows. No existing test was edited.

| File | Lines | Without blank and comment lines |
|---|---|---|
| `web.py` | 312 | 222 (docstrings counted) |
| `web_static/app.js` | 209 | 158 |
| `web_static/index.html` | 57 | |
| `web_static/style.css` | 235 | |
| `tests/test_web.py` | 536 | |

`app.js` is 9 lines over the aim of 200. The code itself is 158 lines; the rest is the comments that give each reason. I kept the comments and did not squeeze the code to reach the number.

**Checks by hand,** done on 2026-12-26 in the Claude desktop app's built-in browser (Chromium). Checks 3 to 7 ran against a throwaway server with a scripted model (not committed, no quota). Checks 1, 2 and 9 ran against the real server with `NL2SQL_LLM_CACHE_DIR=.llm_cache`.

| # | Check | Result |
|---|---|---|
| 1 | The six examples | Pass, with one remark. Mart: "Yanıtlandı", 199, the year 2025 stated as an assumption. Aylara göre net ciro: a 12-row table. En çok satan 5 ürün: five rows by quantity. En iyi müşterimiz: assumption stated, deleted customers left out. Sil: "Reddedildi" with the read-only text. E-posta: "Reddedildi", no `@` anywhere on the page. **Remark:** the answer for "En çok satan 5 ürün" names the reading through its unit ("1461 adet") but has no "Varsayım:" line for it. That is the model's answer, not the page |
| 2 | Clarification | Pass. "En iyisi hangisi?" came back "Netleştirme gerekli", with the notice and the placeholder "Yanıtınızı yazın…". The reply "En yüksek cirolu kategori." was answered with the line "Yanıtlanan soru: En iyisi hangisi?"; the notice was gone and the placeholder was back |
| 3 | Escaping, live | Pass. `<img src=x onerror=alert(1)>`, `<script>` and `<b>` texts appear literally in the answer and the table. The thread holds no `img`, `script` or `b` element, no dialog opened, and the console is empty |
| 4 | Against the reference | Pass. Empty page, answered reply with table, refusal and waiting line match the reference. No content security policy error. One difference: the page shows the cost line on every reply, as the specification says; the reference left it out on the blocked and clarified replies |
| 5 | Line breaks | Pass: a sentence with two line breaks shows three lines |
| 6 | 375 px wide | Pass, in an emulated viewport: the page is 375 px wide and does not scroll sideways, the examples are one line that does, and an 11-column table scrolls inside its box. See "Known gaps" for where the first question lands |
| 7 | Keyboard alone | Pass. After a reply the cursor is in the composer. Shift+Tab reached the "Sor" button, the six examples, the rows box and the SQL summary, each with the 2 px accent outline |
| 8 | Ctrl+C | **Left for Selim.** I could not send a real Ctrl+C from the agent's shell: the server was stopped by ending its process. `git status` afterwards shows no change to `ecommerce_dev.db`, and the `KeyboardInterrupt` path is covered by a test. Please press Ctrl+C once in a real terminal and see that it exits at once |
| 9 | Screenshot | Done: `docs/web-arayuzu.png` (1223 × 898), "En iyi 5 müşterimiz kim?" with its table and the SQL block open. It shows five customer names from the dev database; pick another question if the README should not show names |

Other states seen on the scripted server: blocked, failed ("Denenen son SQL", "2 onarım denemesi"), the fallback sentence, `NULL` cells, a 250-row result (100 rows shown with the note, the box scrolls inside itself under a sticky header), and the server stopped while the page was open ("Gönderilemedi" with "Sunucuya ulaşılamadı…", and the composer usable again).

**Also left for Selim:** another browser (Firefox or Safari), a real phone, and a screen reader. None of them was tried.

**The acceptance check with the command line.** The page and `python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"` both answer 199, with the same SQL.

**Quota used:** 15 answered model calls, all by `gemini-3.5-flash-lite`. `gemini-helium` rejected the first planning call with HTTP 429 ("kotası doldu"), in the server and again in the `ask.py` run, and the client fell back as designed. So every live reply above was planned by the fallback model. The header of the page shows `settings.model` (helium); the cost line of each reply shows the model that really answered.

**Every change outside my own files**

| File | Change |
|---|---|
| `nl2sql/messages.py` | The `# The web interface.` block: six strings, with the wording of this specification unchanged |
| `CLAUDE.md` | One line in the Commands block: `python web.py --db ecommerce_dev.db` |
| `docs/work-packages/WP-11-page-reference.html` | Deleted, as specified |
| `docs/web-arayuzu.png` | New, check 9 |
| This file | Status and these notes |

Not changed: `docs/web-design-brief.md` still says in its "Values" paragraph where the values were "until the page is built". The sentence is now history; trim it when you next edit that file.

**The three new page texts, as built, for Selim to approve**

| Where | Text |
|---|---|
| First-run heading and sentence | "Verilerle ilgili bir soru sorun" and "Sorunuzu Türkçe yazın ya da aşağıdaki örneklerden birini seçin. Asistan veritabanında yalnızca okuma yapar." |
| Pill of a request the server did not accept | "Gönderilemedi" |
| Line that names the question a reply answers | "Yanıtlanan soru: …" |

**Differences from the specification**

| Change | Why |
|---|---|
| The request body is read before the request is judged, up to `MAX_READ_BYTES` (1 MB), and the size limit is applied to what was read | The specification reads the body only after the checks. On Windows, a refusal sent while the body is still unread resets the connection, and the client gets a network error in place of the 413 or 415: 6 of the refusal tests failed that way, on and off. The order of the answers is unchanged: 403, 404, 415, 400 or 413, then the checks on the JSON |
| `allow_reuse_address = sys.platform != "win32"` in place of `False` | Verified with a throwaway script on Windows (Python 3.13.5) and on Linux (WSL, Python 3.14.4). With `False`, Linux refuses to start the server again on its port right after it served a request and stopped (`[Errno 98] Address already in use`, for about a minute): a grader who restarts the page would get the port message. With reuse on, Linux restarts at once and still refuses a second copy. Windows needs it off, as the verified fact says. macOS was not tried; it should behave like Linux |
| 413 says `WEB_QUESTION_TOO_LONG`; 415 and the other 400s say `WEB_BAD_REQUEST` | The specification names no text for them. The page itself can never cause either |
| `_handle` also catches `ConnectionError` and logs one line | A reload while a question runs closes the socket; writing the reply then fails. Without the clause this was logged as a bug with a traceback, and the server tried to send a 500 to nobody |
| `json.loads` errors: `RecursionError` is caught with `ValueError` | A body of thousands of `[` raises it. It is a 400 now, with a test |
| `main` catches `OverflowError` with `OSError` | `--port 70000` raised it from `bind` as a traceback |
| The request log goes through `logging`, so it shows only with `--verbose`; the start line is printed with `flush=True` | The standard library writes one line per request to `stderr`. The flush makes the URL appear at once when the output is a pipe |
| `"clarify": null` is treated as no clarification | The page never sends it; refusing it would be stricter than useful |
| While a question runs, the examples and "Vazgeç" are disabled too, not only the input and "Sor" | A click on an example would otherwise start a second question while the first one waits. `style.css` has a rule for the disabled look |
| A `NULL` cell has the class `null` only | The reference drew `num null` in a numeric column. The page decides the class from the value, and `null` is not a number, so a `NULL` is left-aligned |
| The page does not send an empty question | Enter on an empty composer does nothing. The server's 400 for a blank question is still there and tested |
| The e-mail masking test builds the address in SQL: `SELECT 'a.b@' \|\| 'example.com' AS x` | With the literal the specification gives, the test fails: `result.sql` repeats the model's SQL, which holds the address. See the note for WP-10 below |
| Tests beyond the list | The checks on `clarify`, a missing, negative or non-numeric `Content-Length`, a missing `Host`, a missing `Content-Type`, `application/json; charset=utf-8`, a file that is not a database, more paths that must be 404, that the lock is released after a crash, that the thread element is empty in `index.html`, and that redirected errors are UTF-8 |

**Four additions to `style.css`** on top of the reference's block. Each has a comment in the file.

| Rule | Why |
|---|---|
| `.reply:last-child { min-height: calc(100dvh - 300px) }` | Without room under the newest reply, the page cannot scroll its question to the top of the window, and from the second question on the answer arrived under the dock |
| `table { width: max-content }` | A wide table squeezed its columns before the box scrolled, and values broke inside a word ("delive/red") |
| `.rows { max-height: 33rem }`, was `26rem` | 26rem showed nine of the twelve months of "Aylara göre net ciro", and the rest needed a scroll inside the box. 33rem is the header and twelve rows, which is also what the design brief asks for ("at most about 12 rows tall") |
| `.chips button:disabled` | The look of the examples while a question runs |

**Checked by breaking the code.** With the lock replaced by `if True:`, `test_questions_run_one_at_a_time` fails. With one `Assistant` shared by all request threads, both questions come back `failed` after six model calls, which is the trap in the verified facts; `test_each_request_opens_its_own_database_connection` catches it.

**The design check.** The hook reported nothing on `index.html`, `app.js` or `style.css` in this session. The reference page carried an ignore comment for `cramped-padding` on `div.rows`; I did not carry it over and added no ignore configuration. If the check reports it later, it is a false positive: the box is the table's scroll container, and the cells inset the text by 8 px and 16 px.

**For the packages that build on this**

- **WP-08:** `gemini-helium` answered 429 on 2026-12-26 at the first call of the browser checks. Whatever the evaluation plans for today may run on the fallback model.
- **WP-10:** `result.sql` shows the model's SQL as written. An address that the model itself types into a query appears there, in the page's SQL block and in `results.json`. It is the model's text and not a value from the database, and the rows and the answer are still masked.
- **WP-10:** the README can say: `python web.py --db ecommerce_dev.db`, then open `http://127.0.0.1:8000`. A second tab waits for the first question.

**Known gaps**

- On a 375 px screen the first question stops about 48 px below the top of the window instead of 16: the 300 px in the `.reply:last-child` rule fits the dock of a wide screen, and the dock is shorter when the examples are one line.
- A body over 1 MB is refused, but on Windows the client may see a network error instead of the 413, because the rest of the body is not read.
- A client that announces a body and never sends it keeps one thread waiting. The page stays reachable and the lock is not held.
- argparse's own words stay English, as in `ask.py`.
- The browser asks for `/favicon.ico` and gets the JSON 404. There are no image files by decision.
- The clarification is lost on reload, and a new question typed while the notice shows is sent as the reply, unless "Vazgeç" is pressed first. Both follow from the decisions above.

**Proof**

```
python -m pytest tests/test_web.py -q     # 72 passed
python -m pytest -q                       # 765 passed, 1 skipped
git diff main --stat -- ask.py nl2sql/pipeline.py eval requirements.txt    # empty
```
