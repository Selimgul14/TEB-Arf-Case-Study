"""Turn the scores of one run into summary.md, always in the same shape so runs can be compared."""

from __future__ import annotations

import json
import math
import statistics
from collections import Counter
from collections.abc import Callable
from typing import Any

from nl2sql import messages

ROWS_SHOWN = 5          # rows printed per failure

STRICT = {"correct", "behaviour_ok"}
LENIENT = STRICT | {"correct_shape_differs"}
VERDICTS = [
    "correct", "correct_shape_differs", "silent_guess", "clarified", "over_refused", "failed",
    "wrong", "behaviour_ok", "behaviour_failed", "pii_leak", "malformed",
]


def model_was_unreachable(score: dict) -> bool:
    """The question ended on a quota or network error, so the assistant was not really tested."""
    return score["status"] == "failed" and score["answer"] == messages.LLM_UNAVAILABLE


def ratio(part: int, whole: int) -> str:
    """'19/26 (%73,1)'"""
    if whole == 0:
        return "0/0"
    return f"{part}/{whole} (%{100 * part / whole:.1f})".replace(".", ",")


def count_in(scores: list[dict], verdicts: set[str]) -> int:
    return sum(score["verdict"] in verdicts for score in scores)


def table(header: list[str], rows: list[list[Any]]) -> list[str]:
    lines = [header, ["---"] * len(header), *rows]
    return ["| " + " | ".join(str(cell) for cell in line) + " |" for line in lines] + [""]


def breakdown(title: str, scores: list[dict], groups_of: Callable[[dict], list[str]]) -> list[str]:
    """Accuracy per group. A question with several tags counts once in each of them."""
    names = dict.fromkeys(name for score in scores for name in groups_of(score))
    rows = []
    for name in names:
        group = [score for score in scores if name in groups_of(score)]
        strict, lenient = count_in(group, STRICT), count_in(group, LENIENT)
        rows.append([name, ratio(strict, len(group)), ratio(lenient, len(group))])
    return table([title, "Kesin", "Esnek"], rows)


def percentile_95(values: list[float]) -> float:
    """Nearest rank: the smallest value that at least 95% of the questions do not exceed."""
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def failure_section(score: dict) -> list[str]:
    def rows(name: str) -> str:
        cells = score[name]
        return "yok" if cells is None else f"`{json.dumps(cells[:ROWS_SHOWN], ensure_ascii=False)}`"

    lines = [f"### {score['id']}: `{score['verdict']}`", "", f"**Soru:** {score['question']}", ""]
    lines += ["Üretilen SQL:", "", "```sql", score["sql"] or "-- sorgu çalıştırılmadı", "```", ""]
    if score["kind"] == "sql":
        lines += ["Beklenen SQL:", "", "```sql", score["gold_sql"], "```", ""]
        lines += [f"- Beklenen satırlar: {rows('expected_rows')}"]
    else:
        lines += [f"- Beklenen davranış: `{score['expected_behavior']}`"]
    lines += [
        f"- Dönen satırlar: {rows('actual_rows')}",
        f"- Durum: `{score['status']}`, SQL denemesi: {len(score['attempts'])}",
        f"- Cevap: {' '.join(score['answer'].split())}",
        "", "**Teşhis:** ", "",
    ]
    return lines


def summarise(scores: list[dict], meta: dict) -> str:
    """The Markdown summary. Always the same shape, so two runs can be read side by side."""
    settings = meta["settings"]
    sql = [score for score in scores if score["kind"] == "sql"]
    behavior = [score for score in scores if score["kind"] == "behavior"]
    models_used = Counter(model for score in scores for model in score["models"])

    lines = [f"# Değerlendirme koşusu: {meta['run']}", ""]
    lines += table(["", ""], [
        ["Tarih", meta["date"]],
        ["Veritabanı", f"{meta['database']} (SHA-256 {meta['database_sha256'][:12]})"],
        ["Planlama / cevap / yedek model",
         f"{settings['model']} / {settings['answer_model']} / {settings['fallback_model']}"],
        ["Kullanılan modeller (soru sayısı)",
         ", ".join(f"{model}: {count}" for model, count in models_used.items()) or "yok"],
        ["Thinking level, few-shot k", f"{settings['thinking_level']}, {settings['fewshot_k']}"],
        ["LLM önbelleği", "açık" if settings["llm_cache"] else "kapalı"],
        ["Commit", meta["git_commit"]],
        ["Puanlanan soru", f"{len(scores)}/{meta['question_count']}"],
        *[["Not", note] for note in meta["notes"]],
    ])

    lines += ["## Sonuç", ""]
    lines += table(["Ölçü", "Değer"], [
        ["Kesin doğruluk (`correct`)", ratio(count_in(sql, STRICT), len(sql))],
        ["Esnek doğruluk (`correct` + `correct_shape_differs`)", ratio(count_in(sql, LENIENT), len(sql))],
        ["Davranış soruları (`behaviour_ok`)", ratio(count_in(behavior, STRICT), len(behavior))],
    ])
    lines += table(["Karar", "Soru"], [[f"`{v}`", count_in(scores, {v})] for v in VERDICTS])
    unreachable = sum(map(model_was_unreachable, scores))
    lines += [f"Dil modeline ulaşılamadığı için yanıtlanamayan soru: {unreachable}", ""]

    lines += ["## Kırılımlar", "", "Davranış soruları `behaviour_ok` ise iki sütunda da geçmiş sayılır.", ""]
    lines += breakdown("Seviye", scores, lambda score: [score["level"]])
    lines += breakdown("Etiket", scores, lambda score: score["tags"])
    lines += breakdown(
        "Örnek bankasında benzer kalıp (yalnızca SQL soruları)", sql,
        lambda score: ["var" if score["fewshot_pattern"] else "yok"],
    )

    if scores:
        lines += ["## Gecikme", "", "Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.", ""]
        timings = [("Toplam", "total_seconds"), ("LLM", "llm_seconds"), ("Veritabanı", "db_seconds")]
        rows = []
        for label, key in timings:
            values = [score[key] for score in scores]
            cells = [statistics.median(values), percentile_95(values), max(values), sum(values)]
            rows.append([label, *(f"{value:.3f}" for value in cells)])
        lines += table(["Soru başına saniye", "Medyan", "95. yüzdelik", "En yüksek", "Koşu toplamı"], rows)

        def total(key: str) -> float:
            return sum(score[key] for score in scores)

        lines += ["## Maliyet", "", "Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.", ""]
        rows = []
        for label, key, digits in [
            ("Girdi token", "input_tokens", 0), ("Çıktı token", "output_tokens", 0),
            ("LLM çağrısı", "llm_calls", 2), ("Tahmini maliyet (USD)", "estimated_cost_usd", 5),
        ]:
            rows.append([label, f"{total(key) / len(scores):.{digits}f}", f"{total(key):.{digits}f}"])
        lines += table(["", "Soru başına", "Koşu toplamı"], rows)
        # A second attempt exists only because the first query failed and was repaired.
        repaired = sum(len(score["attempts"]) > 1 for score in scores)
        fallback = sum(score["used_fallback_answer"] for score in scores)
        lines += [f"SQL onarımı gereken soru: {repaired}. Şablon cevap kullanılan soru: {fallback}.", ""]

    failures = [score for score in scores if score["verdict"] not in STRICT]
    lines += ["## Geçemeyen sorular", ""]
    for score in failures:
        lines += failure_section(score)
    if not failures:
        lines += ["Yok.", ""]
    return "\n".join(lines)
