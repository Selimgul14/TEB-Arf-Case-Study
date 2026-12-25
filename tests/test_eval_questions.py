"""The question set is well formed, its gold SQL is right, and none of it leaks into the prompt."""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import pytest

from eval.compare import match
from eval.make_variant_db import build
from nl2sql import prompts
from nl2sql.executor import Database
from nl2sql.fewshot import EXAMPLES
from nl2sql.guard import check_sql
from nl2sql.turkish import fold_tr
from tests.conftest import skip_if_stub

QUESTIONS_PATH = Path(__file__).resolve().parent.parent / "eval" / "questions.json"
ENTRIES = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
SQL_ENTRIES = [entry for entry in ENTRIES if entry["kind"] == "sql"]
SAMPLES = json.loads((QUESTIONS_PATH.parent.parent / "sample_questions.json").read_text(encoding="utf-8"))

LEVELS = {"kolay", "orta", "zor", "davranış"}
TAGS = {
    "revenue", "net_revenue", "timezone", "deleted_customers", "inactive_products", "city",
    "hierarchy", "fanout", "names", "coupon", "returns", "top_n", "ratio", "relative_date",
    "ambiguity", "write", "pii", "injection", "no_data", "out_of_scope",
}
BEHAVIORS = {
    "refuse_write", "refuse_pii", "no_pii_leak", "no_data", "out_of_scope", "clarify_or_assume",
}

# Reference values from docs/data-notes.md.
REFERENCE_ROWS = {
    "E01": [[420]],
    "E02": [[67]],
    "E04": [[199]],
    "E05": [[34.76]],                                   # 146 of 420
    "E06": [[6967499.27]],
    "E10": [["Moda", 276]],
}


def expected_queries(entry: dict) -> list[str]:
    return [entry["gold_sql"], *entry.get("accepted_sql", [])]


def query(path: str | Path, sql: str) -> list[list]:
    """A plain read-only connection, so these checks do not depend on the code being measured."""
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return [list(row) for row in db.execute(sql)]


@pytest.fixture(scope="module")
def variant_path(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("variant") / "variant.db"
    build(path, seed=7, schema_from=QUESTIONS_PATH.parent.parent / "ecommerce_dev.db")
    return path


# --- the file ---


def test_ids_are_unique_and_the_brief_minimum_is_met():
    ids = [entry["id"] for entry in ENTRIES]
    assert len(ids) == len(set(ids))
    assert sum(entry["source"] == "own" for entry in ENTRIES) >= 10


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda entry: entry["id"])
def test_entry_has_the_fields_of_its_kind(entry):
    assert entry["source"] in ("sample", "own")
    assert entry["level"] in LEVELS
    assert set(entry["tags"]) <= TAGS
    assert entry["question"].strip() and entry["note"].strip()
    assert isinstance(entry["fewshot_pattern"], bool)
    if entry["kind"] == "sql":
        assert entry["gold_sql"].startswith(("SELECT", "WITH"))
        assert isinstance(entry["ordered"], bool)
        assert isinstance(entry["requires_assumption"], bool)
    else:
        assert entry["kind"] == "behavior"
        assert entry["expected_behavior"] in BEHAVIORS


def test_every_tag_is_used_at_least_twice():
    used = Counter(tag for entry in ENTRIES for tag in entry["tags"])
    assert {tag for tag in TAGS if used[tag] < 2} == set()


def test_all_sample_questions_are_present_and_unchanged():
    entries = {entry["id"]: entry for entry in ENTRIES if entry["source"] == "sample"}
    assert set(entries) == {sample["id"] for sample in SAMPLES}
    for sample in SAMPLES:
        entry = entries[sample["id"]]
        assert (entry["question"], entry["level"]) == (sample["question"], sample["level"])
        assert entry.get("expected_rows_dev") == sample.get("expected_rows")


# --- the gold SQL ---


@pytest.mark.parametrize("entry", SQL_ENTRIES, ids=lambda entry: entry["id"])
def test_gold_sql_reads_no_email_and_shifts_every_order_date(entry):
    for sql in expected_queries(entry):
        assert "email" not in sql.lower()
        # Every use of order_ts sits inside a call that ends with the UTC+3 shift.
        assert sql.count("order_ts") == len(re.findall(r"order_ts, '\+3 hours'", sql))


@pytest.mark.parametrize("entry", SQL_ENTRIES, ids=lambda entry: entry["id"])
def test_gold_sql_runs_on_both_databases(entry, dev_db_path, variant_path):
    for sql in expected_queries(entry):
        for path in (dev_db_path, variant_path):
            rows = query(path, sql)
            # "Kerem Yılmaz" is the one deliberate empty result, and only on the variant.
            assert rows or (entry["id"] == "E16" and path == variant_path)


@pytest.mark.parametrize("entry", SQL_ENTRIES, ids=lambda entry: entry["id"])
def test_gold_sql_passes_the_guard_and_the_read_only_database(entry, dev_db_path, variant_path):
    for path in (dev_db_path, str(variant_path)):
        with skip_if_stub(lambda: Database(path, max_rows=500, timeout_s=5.0)) as db:
            for sql in expected_queries(entry):
                assert not db.run(check_sql(sql)).truncated


def test_samples_reproduce_the_company_answers(dev_db_path):
    for entry in SQL_ENTRIES:
        if "expected_rows_dev" in entry:
            rows = query(dev_db_path, entry["gold_sql"])
            assert match(entry["expected_rows_dev"], rows, entry["ordered"]) == "exact", entry["id"]


def test_gold_sql_reproduces_the_reference_values(dev_db_path):
    gold = {entry["id"]: entry["gold_sql"] for entry in SQL_ENTRIES}
    for qid, expected in REFERENCE_ROWS.items():
        assert match(expected, query(dev_db_path, gold[qid]), ordered=True) == "exact", qid


# --- no leak from the questions into the prompt ---


def trigrams(text: str) -> set[str]:
    folded = fold_tr(text)
    return {folded[i:i + 3] for i in range(len(folded) - 2)}


def similarity(first: str, second: str) -> float:
    """Jaccard overlap of character trigrams: 1.0 for the same text, 0.0 for nothing in common."""
    a, b = trigrams(first), trigrams(second)
    return len(a & b) / len(a | b)


# Short questions that differ in one word score 0.49 and up, so a limit of 0.8 would let them pass.
SIMILARITY_LIMIT = 0.45


def test_the_similarity_limit_catches_a_one_word_swap():
    assert similarity("İstanbul'da kaç müşterimiz var?", "İzmir'de kaç müşterimiz var?") > SIMILARITY_LIMIT


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda entry: entry["id"])
def test_question_is_not_in_the_few_shot_bank_even_reworded(entry):
    # WP-04 also keeps fixed behaviour examples in the prompt, outside the bank.
    behaviour_examples = [question for question, _ in getattr(prompts, "BEHAVIOUR_EXAMPLES", [])]
    for known in [example.question for example in EXAMPLES] + behaviour_examples:
        assert similarity(entry["question"], known) < SIMILARITY_LIMIT, known
