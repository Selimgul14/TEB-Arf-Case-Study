"use strict";

// The page of the Kuzey Market assistant: it sends a question to /api/ask and shows the reply.
// Every value is written with textContent: rows come from the database and sentences from a
// model, and neither may ever be parsed as markup. The script sets no style: it changes class
// names and the hidden attribute. Nothing is kept in the browser, so a reload clears the page.

const MAX_TABLE_ROWS = 100;
// The word is the signal; style.css repeats it with a colour.
const STATUS_LABELS = {
  answered: "Yanıtlandı",
  clarified: "Netleştirme gerekli",
  refused: "Reddedildi",
  blocked: "Engellendi",
  failed: "Başarısız",
};

// The script is loaded with "defer", so the document is complete when these lines run.
const thread = document.getElementById("thread");
const input = document.getElementById("question");
const notice = document.getElementById("notice");

// The page's only memory: a clarification waiting for its reply, as {question, clarification}.
let pending = null;

// Creates an element with a class name and a text. The text is never parsed.
function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// Fills the header line with the database file and the model.
async function loadInfo() {
  const info = await (await fetch("/api/info")).json();
  const facts = [info.database, info.model, "yalnızca okuma"];
  document.getElementById("facts").textContent = facts.join(" · ");
}

// Remembers a clarification, or forgets it with null. The notice and the placeholder follow.
function setPending(clarification) {
  pending = clarification;
  notice.hidden = pending === null;
  input.placeholder = pending === null ? "Sorunuzu yazın…" : "Yanıtınızı yazın…";
}

// The server answers one question at a time, so every way to ask is off while one is running.
function setBusy(busy) {
  for (const control of document.querySelectorAll(".dock input, .dock button")) {
    control.disabled = busy;
  }
  if (!busy) input.focus();
}

// Posts the question. Returns the server's reply, or {error} when the request did not go through.
async function send(body) {
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      // JSON on purpose: it is the only content type the server accepts (see web.py).
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json();
    return response.ok ? data : { error: data.error };
  } catch {
    return { error: "Sunucuya ulaşılamadı. Sunucunun çalıştığını kontrol edin." };
  }
}

// Adds the question bubble and a reply that holds only the waiting line. Returns the reply.
function addExchange(question) {
  const bubble = el("p", "q", question);
  const reply = el("article", "reply");
  const waiting = el("p", "waiting", "Yanıt hazırlanıyor… ");
  // Only this span changes, and a screen reader skips it, so it hears the line once.
  const seconds = el("span", "", "0 sn");
  seconds.setAttribute("aria-hidden", "true");
  waiting.append(seconds);
  reply.append(waiting);
  thread.append(bubble, reply);
  // To the top of the window, so that the answer sentence is read first even when a long
  // table follows. style.css decides whether the scroll is smooth.
  bubble.scrollIntoView({ block: "start" });
  return reply;
}

// Replaces the waiting line with the parts of the reply. `asked` is the text the user sent.
function fillReply(reply, data, asked) {
  reply.replaceChildren();
  if (data.error) {
    reply.append(el("p", "pill pill-failed", "Gönderilemedi"), el("p", "answer", data.error));
    return;
  }
  const { result, trace } = data;
  reply.append(el("p", "pill pill-" + trace.status, STATUS_LABELS[trace.status]));
  // After a clarification the reply answers the earlier question, and says so.
  if (result.question !== asked) {
    reply.append(el("p", "context", "Yanıtlanan soru: " + result.question));
  }
  // The same string the command line prints: it already ends with the assumptions.
  reply.append(el("p", "answer", result.answer));
  if (result.rows !== null && result.rows.length > 0) {
    reply.append(buildTable(trace.columns, result.rows.slice(0, MAX_TABLE_ROWS)));
    if (result.rows.length > MAX_TABLE_ROWS) {
      const note = `${result.rows.length} satırın ilk ${MAX_TABLE_ROWS} satırı gösteriliyor.`;
      reply.append(el("p", "small", note));
    }
  }
  if (result.sql !== null) {
    const title = trace.status === "failed" ? "Denenen son SQL" : "Çalıştırılan SQL";
    const details = el("details", "sql");
    details.append(el("summary", "", title), el("pre", "", result.sql));
    reply.append(details);
  }
  reply.append(el("p", "small", costLine(trace)));
}

// Builds the box with the result table. A cell shows the value as returned: a formatter
// could not tell an amount from a customer id or a year.
function buildTable(columns, rows) {
  const box = el("div", "rows");
  // The box scrolls, so the keyboard must reach it and a screen reader must have a name for it.
  box.tabIndex = 0;
  box.setAttribute("role", "region");
  box.setAttribute("aria-label", "Sonuç tablosu");
  const table = el("table");
  // Numbers are right-aligned, and so is the name of a column whose first row holds one.
  const numClass = (value) => (typeof value === "number" ? "num" : "");
  const head = table.createTHead().insertRow();
  columns.forEach((name, index) => head.append(el("th", numClass(rows[0][index]), name)));
  const body = table.createTBody();
  for (const row of rows) {
    const line = body.insertRow();
    for (const value of row) {
      if (value === null) line.append(el("td", "null", "NULL"));
      else line.append(el("td", numClass(value), String(value)));
    }
  }
  box.append(table);
  return box;
}

// One line of what the question cost. These are the program's own measurements, so they are
// formatted the Turkish way: 7,4 sn and 7.612 token.
function costLine(trace) {
  const tr = (value, digits) => value.toLocaleString("tr-TR", { maximumFractionDigits: digits });
  const shares = `model ${tr(trace.llm_seconds, 1)} sn, veritabanı ${tr(trace.db_seconds, 2)} sn`;
  const parts = [`${tr(trace.total_seconds, 1)} sn (${shares})`];
  parts.push(`${trace.llm_calls} model çağrısı`);
  // The first attempt is the question itself; each one after it is a repair.
  const repairs = Math.max(0, trace.attempts.length - 1);
  if (repairs > 0) parts.push(`${repairs} onarım denemesi`);
  parts.push(`${tr(trace.input_tokens, 0)} giriş + ${tr(trace.output_tokens, 0)} çıkış token`);
  parts.push(`≈ ${tr(trace.estimated_cost_usd, 4)} $ (ücretli katman tahmini)`);
  if (trace.models.length > 0) parts.push(trace.models.join(", "));
  if (trace.used_fallback_answer) parts.push("yedek cümle kullanıldı");
  return parts.join(" · ");
}

// Asks one question and shows what came back. One round of clarification, as in the chat of
// ask.py: when one is waiting, this text is the reply to it, and the round is forgotten here.
async function ask(question) {
  const clarify = pending;
  setPending(null);
  setBusy(true);
  const reply = addExchange(question);
  const started = Date.now();
  // An answer takes 5 to 10 seconds; the counter shows that the page is alive.
  const timer = setInterval(() => {
    const seconds = Math.round((Date.now() - started) / 1000);
    reply.querySelector("span").textContent = seconds + " sn";
  }, 1000);
  try {
    const data = await send(clarify === null ? { question } : { question, clarify });
    fillReply(reply, data, question);
    // Only a fresh question opens a round: a second clarification in a row starts over.
    if (clarify === null && !data.error && data.trace.status === "clarified") {
      setPending({ question, clarification: data.result.answer });
    }
  } finally {
    clearInterval(timer);
    setBusy(false);
  }
}

document.getElementById("form").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = input.value.trim();
  if (question === "") return;
  input.value = "";
  ask(question);
});

// One listener serves all six example buttons.
document.getElementById("examples").addEventListener("click", (event) => {
  if (event.target.tagName !== "BUTTON") return;
  setPending(null); // an example is a new question, never a reply to a clarification
  ask(event.target.textContent);
});

document.getElementById("cancel").addEventListener("click", () => {
  setPending(null);
  input.focus();
});

// When this request fails, the header keeps the text index.html gave it.
loadInfo().catch(() => {});
