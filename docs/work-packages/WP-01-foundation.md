# WP-01: Foundation and contracts

**Status:** done
**Depends on:** nothing
**Wave:** 1 (everything else waits for this)
**Estimated effort:** 45 minutes
**Grading weight this serves:** code quality and runnability (15%)

## Goal

Create the project skeleton and freeze the interfaces between modules, so that five agents can then build five parts in parallel and have them fit. After this WP, `pip install -r requirements.txt` and `python -m pytest` work, every module exists with its public signatures, and nothing is implemented yet except the shared contracts.

The contracts below are given as code on purpose: create them as written. If you find a mistake in one, fix it here and now and say so in your hand-off notes, because after this WP they are frozen.

## Files you own

| File | Content |
|---|---|
| `requirements.txt`, `.env.example`, `pytest.ini` | Project setup |
| `nl2sql/__init__.py` | Package marker with a one-line docstring |
| `nl2sql/types.py`, `nl2sql/errors.py`, `nl2sql/config.py`, `nl2sql/messages.py`, `nl2sql/turkish.py` | Shared contracts, fully implemented |
| `nl2sql/guard.py`, `executor.py`, `pii.py`, `llm.py`, `schema.py`, `prompts.py`, `fewshot.py`, `formatting.py`, `pipeline.py` | Stubs: signatures, docstrings, `raise NotImplementedError` |
| `tests/conftest.py`, `tests/fakes.py`, `tests/test_contracts.py` | Fixtures, the fake LLM, contract tests |

## Specification

### Setup files

**`requirements.txt`**: three dependencies, each pinned to the exact version you installed and tested with. Find the current versions with `python -m pip index versions <name>`.

```
google-genai==<latest 3.x; 3.12.0 on 2026-12-25>
python-dotenv==<latest>
pytest==<latest>
```

`google-genai` requires Python 3.11 or newer; that is the project's minimum.

**`.env.example`**: every variable from the Configuration table in `docs/architecture.md`, each with its default and a one-line Turkish comment. `GEMINI_API_KEY=` is left empty.

**`pytest.ini`**

```ini
[pytest]
testpaths = tests
markers =
    live: needs GEMINI_API_KEY and spends free-tier quota; run with --live
```

### `nl2sql/types.py`

```python
"""Data contracts shared by every module. Frozen after WP-01."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Action = Literal["answer", "clarify", "refuse"]
RefusalReason = Literal["write_request", "personal_data", "not_in_data", "out_of_scope"]
Status = Literal["answered", "clarified", "refused", "blocked", "failed"]
Role = Literal["plan", "answer"]


@dataclass(frozen=True)
class Plan:
    """What the planning call decided to do with one question."""

    action: Action
    sql: str | None = None                      # set only when action == "answer"
    assumptions: tuple[str, ...] = ()           # Turkish sentences, shown to the user
    message: str | None = None                  # Turkish clarifying question or refusal text
    refusal_reason: RefusalReason | None = None
    reasoning: str = ""                         # the model's short working; kept for the trace only


@dataclass(frozen=True)
class Example:
    """One few-shot example: a question and the plan we want for it."""

    question: str
    sql: str
    assumptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class QueryResult:
    """Rows returned by one executed query."""

    columns: list[str]
    rows: list[list[Any]]                       # cells are int, float, str or None
    truncated: bool                             # True when more than max_rows were available
    seconds: float


@dataclass(frozen=True)
class LLMResponse:
    """One reply from the model, with what it cost."""

    text: str
    data: dict[str, Any] | None = None          # parsed JSON when a schema was requested
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0                      # includes thinking tokens: they are billed as output
    seconds: float = 0.0
    cached: bool = False


class LLMClient(Protocol):
    """Anything that can answer a prompt. GeminiClient and the test fake both satisfy it."""

    def complete(
        self,
        system: str,
        user: str,
        *,
        schema: dict[str, Any] | None = None,
        role: Role = "plan",
    ) -> LLMResponse: ...


@dataclass
class Attempt:
    """One SQL statement the pipeline tried, and how it ended."""

    sql: str | None
    error_kind: str | None = None               # None when the attempt succeeded
    error: str | None = None


@dataclass
class Trace:
    """Diagnostics for one question. Never part of results.json."""

    status: Status = "failed"
    refusal_reason: str | None = None
    assumptions: list[str] = field(default_factory=list)
    attempts: list[Attempt] = field(default_factory=list)
    columns: list[str] = field(default_factory=list)
    truncated: bool = False
    used_fallback_answer: bool = False
    models: list[str] = field(default_factory=list)
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    llm_seconds: float = 0.0
    db_seconds: float = 0.0
    total_seconds: float = 0.0
    estimated_cost_usd: float = 0.0


@dataclass
class Answer:
    """The assistant's reply to one question."""

    id: Any
    question: str
    sql: str | None
    rows: list[list[Any]] | None
    answer: str
    trace: Trace = field(default_factory=Trace)

    def to_result(self) -> dict[str, Any]:
        """The five keys the brief requires in results.json, and nothing else."""
        return {
            "id": self.id,
            "question": self.question,
            "sql": self.sql,
            "rows": self.rows,
            "answer": self.answer,
        }
```

`id` is typed `Any` because the brief's ids are strings but a batch file may use numbers; the CLI echoes back whatever it was given.

### `nl2sql/errors.py`

```python
"""Exceptions that cross module boundaries. Frozen after WP-01."""

from __future__ import annotations

from typing import Literal

GuardReason = Literal["empty", "not_select", "multiple_statements", "write"]
QueryErrorKind = Literal["sql_error", "timeout", "forbidden", "pii"]
LLMErrorKind = Literal["unavailable", "quota", "bad_response"]


class NL2SQLError(Exception):
    """Base class, so callers can catch everything this package raises."""


class ConfigError(NL2SQLError):
    """A missing API key, a missing database file, or a bad setting.

    The message is Turkish and is shown to the user as it is.
    """


class GuardError(NL2SQLError):
    """The static guard rejected a SQL string before it reached the database."""

    def __init__(self, reason: GuardReason, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


class QueryError(NL2SQLError):
    """The database refused or failed to run a statement."""

    def __init__(self, kind: QueryErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind


class LLMError(NL2SQLError):
    """The model could not be reached, ran out of quota, or replied with something unusable."""

    def __init__(self, kind: LLMErrorKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind
```

### `nl2sql/config.py`

```python
@dataclass(frozen=True)
class Settings:
    api_key: str | None = None
    model: str = "gemini-helium"
    answer_model: str = "gemini-3.5-flash-lite"
    fallback_model: str | None = "gemini-3.5-flash-lite"
    thinking_level: str | None = "low"
    min_call_interval_s: float = 4.0
    llm_max_retries: int = 4
    llm_timeout_s: float = 90.0
    max_rows: int = 500
    query_timeout_s: float = 5.0
    max_repairs: int = 2
    answer_rows: int = 50
    fewshot_k: int = 0
    llm_cache_dir: str | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings": ...


PRICES_USD_PER_1M: dict[str, tuple[float, float]] = {   # (input, output), paid tier, 2026-12-25
    "gemini-helium": (1.50, 7.50),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.8-flash": (0.75, 3.75),
}

def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float: ...
```

- `from_env` reads `os.environ` when `env` is `None`. Taking the mapping as an argument is what makes it testable without touching the real environment.
- Variable names and defaults are the Configuration table in `docs/architecture.md`. `api_key` comes from `GEMINI_API_KEY`, falling back to `GOOGLE_API_KEY`.
- An unset or empty variable means "use the default"; for `NL2SQL_FALLBACK_MODEL`, `NL2SQL_THINKING_LEVEL` and `NL2SQL_LLM_CACHE_DIR` an explicitly empty value means `None`. Distinguish the two with `name in env`.
- A value that does not parse as the right number type, or a negative one, raises `ConfigError(messages.BAD_SETTING.format(...))`. The one setting that may be negative is `NL2SQL_FEWSHOT_K`, where a negative value means "send no examples".
- `from_env` does **not** fail on a missing API key. The tests and the eval gold check run without one; `GeminiClient` raises when it is actually needed.
- `estimate_cost_usd` returns 0.0 for a model missing from the table. The free tier costs nothing; this figure is what the same run would cost on the paid tier, and the README says so.
- Loading `.env` is the CLI's job (WP-06), so that importing the package has no side effects.

### `nl2sql/messages.py`

Every fixed string a user can see. Create these constants with exactly these names. Selim is a native Turkish speaker and will review the wording; improve it if you see a clumsy phrase, and keep `READ_ONLY_KEYPHRASE` inside `READ_ONLY`.

```python
"""Every fixed Turkish string a user can see."""

READ_ONLY_KEYPHRASE = "yalnızca okuma"   # tests and the eval harness assert this appears

READ_ONLY = (
    "Bu sistem veritabanında yalnızca okuma yapabilir; kayıt ekleme, güncelleme veya silme "
    "işlemlerini gerçekleştiremem. Verilerle ilgili bir soru sorarsanız yardımcı olabilirim."
)
PERSONAL_DATA = (
    "Müşteri e-posta adresleri kişisel veri olduğu için gösterilemez. İsim, şehir veya sipariş "
    "bilgileri gibi diğer verilerle yardımcı olabilirim."
)
NOT_IN_DATA = "Bu soruyu yanıtlamak için gereken veri veritabanında bulunmuyor."
OUT_OF_SCOPE = (
    "Yalnızca Kuzey Market'in sipariş, ürün, müşteri ve iade verileriyle ilgili soruları "
    "yanıtlayabilirim."
)
CLARIFY_FALLBACK = (
    "Sorunuzu biraz daha açar mısınız? Hangi dönemi ve hangi ölçütü kastettiğinizi belirtirseniz "
    "yardımcı olabilirim."
)
FAILED = (
    "Üzgünüm, bu soru için çalışan bir sorgu üretemedim. Soruyu farklı bir şekilde sormayı "
    "deneyebilirsiniz."
)
TIMEOUT = (
    "Sorgu izin verilen süreyi ({seconds:g} sn) aştığı için durduruldu. Soruyu daha dar bir dönem "
    "veya kapsamla sormayı deneyebilirsiniz."
)
LLM_UNAVAILABLE = (
    "Dil modeline şu anda ulaşılamıyor (kota veya bağlantı sorunu). Lütfen biraz sonra tekrar "
    "deneyin."
)
EMPTY_QUESTION = "Lütfen bir soru yazın."
NO_ROWS = "Bu soruya uyan kayıt bulunamadı."
ASSUMPTION_PREFIX = "Varsayım: "
TRUNCATED_NOTE = "Sonuç çok uzun olduğu için yalnızca ilk {n} satır gösteriliyor."
EMAIL_MASK = "[e-posta gizlendi]"

DB_NOT_FOUND = "Veritabanı dosyası bulunamadı: {path}"
API_KEY_MISSING = (
    "GEMINI_API_KEY ortam değişkeni tanımlı değil. Anahtarınızı ortam değişkeni olarak ya da "
    ".env dosyasında tanımlayın."
)
BAD_SETTING = "{name} ortam değişkeninin değeri geçersiz: {value!r}"
```

### `nl2sql/turkish.py`

Turkish text folding, in SQL and in Python, built from one list so the two cannot drift apart. The prompt (WP-04), example selection (WP-04) and result comparison (WP-07) all need it, which is why it is implemented here and not left as a stub.

```python
"""Turkish-aware text folding, as a SQLite expression and as a Python function."""

# SQLite's lower() folds only A-Z, so each Turkish letter is mapped by hand.
TR_FOLD_PAIRS: list[tuple[str, str]] = [
    ("İ", "i"), ("ı", "i"), ("Ş", "s"), ("ş", "s"), ("Ğ", "g"), ("ğ", "g"),
    ("Ü", "u"), ("ü", "u"), ("Ö", "o"), ("ö", "o"), ("Ç", "c"), ("ç", "c"),
]

def city_norm_sql(column: str) -> str: ...
def fold_tr(text: str | None) -> str | None: ...
```

- `city_norm_sql("c.city")` returns `lower(trim(c.city))` wrapped in one `replace(..., 'X', 'y')` per pair, in list order. Called with `c.city`, the result must equal the expression in `docs/data-notes.md` §2 once whitespace is removed from both.
- `fold_tr` does the same in Python: `None` stays `None`; otherwise strip, lower-case the letters A–Z only, then apply the pairs. Lower-case ASCII by hand (`str.translate` or a comprehension): Python's `str.lower()` turns `İ` into two code points, which SQLite does not.
- The two must agree. `tests/test_contracts.py` proves it by evaluating the SQL through `SELECT` for every distinct `city` in the dev database and for `'ESKİŞEHİR'`, `'IĞDIR'`, `' Çorum '`, `'ŞANLIURFA'`, `''`, and comparing with `fold_tr`.

### Stub modules

Create each file with a module docstring stating its one job (the Modules table in `docs/architecture.md`), the public names below with type hints and a one-line docstring, and a body of `raise NotImplementedError("WP-NN")`. The owning WP replaces the whole file.

```python
# nl2sql/guard.py  (WP-02)
def check_sql(sql: str | None) -> str: ...

# nl2sql/executor.py  (WP-02)
class Database:
    def __init__(self, path: str, *, max_rows: int, timeout_s: float) -> None: ...
    def run(self, sql: str) -> QueryResult: ...
    def close(self) -> None: ...

# nl2sql/pii.py  (WP-02)
def scrub_text(text: str) -> str: ...
def scrub_rows(rows: list[list]) -> list[list]: ...
def contains_email(value: object) -> bool: ...

# nl2sql/llm.py  (WP-03)
class GeminiClient:
    def __init__(self, settings: Settings) -> None: ...
    def complete(self, system: str, user: str, *, schema: dict | None = None,
                 role: Role = "plan") -> LLMResponse: ...

# nl2sql/schema.py  (WP-04)
def describe_database(path: str) -> str: ...

# nl2sql/prompts.py  (WP-04)
PLAN_SCHEMA: dict = {}
def plan_messages(question: str, schema_text: str, examples: list[Example],
                  context: str | None = None) -> tuple[str, str]: ...
def repair_messages(question: str, schema_text: str, examples: list[Example],
                    failed_sql: str | None, error_kind: str, error: str,
                    context: str | None = None) -> tuple[str, str]: ...
def answer_messages(question: str, sql: str, table_text: str,
                    row_count: int, truncated: bool) -> tuple[str, str]: ...
def plan_from_json(data: dict) -> Plan: ...

# nl2sql/fewshot.py  (WP-04)
EXAMPLES: list[Example] = []
def select_examples(question: str, k: int) -> list[Example]: ...

# nl2sql/formatting.py  (WP-05)
def format_number_tr(value: object) -> str: ...
def format_table(columns: list[str], rows: list[list], limit: int) -> str: ...
def fallback_answer(columns: list[str], rows: list[list]) -> str: ...
def number_appears_in(value: object, text: str) -> bool: ...

# nl2sql/pipeline.py  (WP-05)
class Assistant:
    def __init__(self, db_path: str, llm: LLMClient, settings: Settings) -> None: ...
    def ask(self, question: str, qid: object = None, context: str | None = None) -> Answer: ...
    def close(self) -> None: ...
def build_assistant(db_path: str, settings: Settings | None = None,
                    llm: LLMClient | None = None) -> Assistant: ...
```

`plan_messages`, `repair_messages` and `answer_messages` each return `(system, user)`: the two strings handed to `LLMClient.complete`.

### `tests/conftest.py`

- `skip_if_stub(callable, *args)`: a helper that calls the function and runs `pytest.skip("waiting for WP-NN")` when it raises `NotImplementedError`. Wave 2 builds five parts in parallel, and a test that leans on another agent's unfinished module should skip with a reason, not fail. Once the modules merge, the same tests run for real.
- `repo_root`: `Path(__file__).resolve().parent.parent`.
- `dev_db_path`: `str(repo_root / "ecommerce_dev.db")`; fails with a clear message if the file is missing.
- `db_copy(tmp_path, dev_db_path)`: copies the database into `tmp_path` and returns the copy's path, for any test that attempts a write.
- `sha256_of(path)`: a plain helper function, importable by tests.
- `pytest_addoption` adding `--live`, and a `pytest_collection_modifyitems` hook that skips tests marked `live` unless `--live` was given and `GEMINI_API_KEY` is set.

### `tests/fakes.py`

```python
class FakeLLM:
    """Scripted stand-in for GeminiClient. Replies are consumed in order."""

    def __init__(self, replies: list[dict | str | Exception]) -> None: ...
    calls: list[dict]     # one per complete() call: system, user, schema, role

    def complete(self, system, user, *, schema=None, role="plan") -> LLMResponse: ...


def plan_reply(action="answer", sql=None, assumptions=(), message=None,
               refusal_reason=None, reasoning="") -> dict: ...
```

- A `dict` reply becomes `LLMResponse(text=json.dumps(reply), data=reply, model="fake", input_tokens=100, output_tokens=20)`.
- A `str` reply becomes `LLMResponse(text=reply, model="fake", ...)`.
- An `Exception` reply is raised.
- Calling `complete` with no replies left raises `AssertionError("FakeLLM ran out of replies")`. This turns an unexpected extra LLM call into a test failure, which is how the repair bound gets proven.
- `plan_reply` builds the JSON dict the planning call returns, with the keys of `PLAN_SCHEMA` (WP-04): `reasoning`, `action`, `refusal_reason`, `sql`, `assumptions`, `message`.

### `tests/test_contracts.py`

- `Answer.to_result()` returns exactly the keys `id`, `question`, `sql`, `rows`, `answer`, in that order, and survives `json.dumps(..., ensure_ascii=False)`.
- `Settings.from_env({})` equals `Settings()`.
- `Settings.from_env` picks up each variable; an empty `NL2SQL_FALLBACK_MODEL` gives `None`; `NL2SQL_MAX_ROWS=abc` raises `ConfigError`.
- `GOOGLE_API_KEY` is used when `GEMINI_API_KEY` is absent.
- `messages.READ_ONLY_KEYPHRASE in messages.READ_ONLY`.
- `estimate_cost_usd("gemini-helium", 1_000_000, 1_000_000) == 9.0`, and an unknown model gives 0.0.
- Every module in the package imports without error.
- `city_norm_sql("c.city")` equals the expression in `docs/data-notes.md`, and agrees with `fold_tr` on every dev-database city and on the tricky strings listed above. The dev database folds to exactly 12 distinct non-NULL cities.
- `FakeLLM` returns its replies in order, records its calls, and raises when it runs out.
- `ecommerce_dev.db` has the six expected tables. This is a canary: it fails loudly if someone moves the file.

## Acceptance checks

Run in a fresh virtual environment:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -c "import nl2sql.pipeline, nl2sql.llm, nl2sql.executor; print('ok')"
git status --short
```

Installation succeeds, the tests pass, the import prints `ok`, and `git status` shows no `.env`, `.venv` or `__pycache__` entries.

## Out of scope

- Implementing any stubbed function.
- The README (WP-10). Leave the repository without one for now.
- Continuous integration, packaging, a `pyproject.toml`. A flat `requirements.txt` is what the graders will use.

## Interview notes for Selim

- "Why dataclasses and not dicts?" A typo in a dict key is found at run time in the hidden test; a typo in an attribute is found by the editor and the first test.
- "Why a `Protocol` for the LLM?" The pipeline depends on one method, so the tests swap in a scripted fake and run with no network and no quota.
- "Why is configuration all environment variables?" The brief requires the key to come from the environment, and the graders can change the model without editing code.
- "Why pin exact versions?" The grade for "runs first time by following the README" depends on the graders installing what was tested.

## Hand-off notes

**Pinned versions:** `google-genai==3.12.0`, `python-dotenv==1.2.4`, `pytest==9.2.0`, each the latest on 2026-12-25. Installed from `requirements.txt` into empty virtual environments on Python 3.13.5 and 3.14.3; the suite passes on both. Python 3.11, the stated minimum, is not installed on this machine and was not tested.

**What exists now.** `types.py`, `errors.py` and `messages.py` are the code blocks above, unchanged. `config.py` and `turkish.py` are implemented. The nine other modules are stubs. `tests/test_contracts.py` holds 36 test cases.

**Corrections and additions to the specification**

| Change | Why |
|---|---|
| `Settings.api_key` is declared with `field(default=None, repr=False)` | The generated `repr` printed the key, so any traceback, log line or failed assertion showing a `Settings` would have leaked it |
| `fold_tr` strips spaces only, `strip(" ")` | The specification said "strip" and also "the two must agree". SQLite's `trim()` removes spaces only, while Python's `strip()` also removes tabs and newlines. A city with a tab and a newline is now among the tricky test strings |
| Numeric settings also reject `nan` and `inf` | `float()` accepts both, and either would silently switch off a limit such as the query timeout |
| Setting values are stripped of surrounding whitespace | `set NAME=value ` in the Windows shell keeps the trailing space, which would break an API key or a model name |
| `tests/__init__.py` added; it is not in the file list above | Without it a bare `pytest` fails with `No module named 'nl2sql'`; only `python -m pytest` worked. It also fixes one import form for everyone |
| One extra test: `.env.example` lists every variable, and its values equal the defaults in `config.py` | Two copies of the defaults would otherwise drift apart unnoticed |

**For the packages that build on this**

- **Imports in tests:** `from tests.fakes import FakeLLM, plan_reply` and `from tests.conftest import skip_if_stub, sha256_of`. Fixtures are passed in by name.
- **WP-05, counting LLM calls:** assert on `len(fake.calls)`. `FakeLLM` raises `AssertionError` when its replies run out, but `Assistant.ask` turns every unexpected exception into a `failed` answer, so that error alone would not fail a test. In the repair-bound test a fourth call would look exactly like the expected result. The fake records each call before it raises, so the count is right in every case.
- **WP-03, live tests:** the tests do not read `.env`, so that no unit test can pick up the real key. `--live` needs `GEMINI_API_KEY` set in the shell; without it the live tests skip and say so.
- **WP-02 to WP-05:** a stub raises `NotImplementedError("WP-NN")`, and `skip_if_stub(function, *args)` turns that into a skip reading "waiting for WP-NN". Otherwise it returns the function's result.

**Known gap:** 0 is accepted for every numeric setting, as specified (only negative values are rejected). `NL2SQL_MAX_ROWS=0` or `NL2SQL_QUERY_TIMEOUT_S=0` therefore gives an assistant that can answer nothing. That errs on the safe side.

**Proof**

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q                 # 36 passed
.venv\Scripts\pytest -q                           # 36 passed
.venv\Scripts\python -c "import nl2sql.pipeline, nl2sql.llm, nl2sql.executor; print('ok')"
git status --short                                # no .env, .venv or __pycache__
```

The tests were also checked by breaking a copy of the code in six ways (whitespace folding, a missing letter pair, the key in the `repr`, `nan` accepted, a drifted default, a sixth result key). Each one made at least one test fail.
