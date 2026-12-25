# The brief: what the company asked for

The original brief is a Turkish PDF that stays out of git. This file is the requirements spec derived from it: when a work package and this file disagree, this file wins, and you tell Selim.

Turkish terms are kept wherever the exact wording matters, because users will ask their questions in those words.

## Scenario

Employees of **Kuzey Market**, a fictional online shop, cannot write SQL. They come from sales, operations and marketing, and ask questions in Turkish such as "Mart ayında ne kadar ciro yaptık?" or "En çok iade edilen kategori hangisi?". The assistant turns the question into SQL, runs it safely, and answers in plain Turkish. The data covers the whole of 2025.

The company says it does not expect a flawless product. It wants to see how the problem was approached, which risks were noticed, how quality was measured, and how decisions were justified.

## What we were given

| File | Content |
|---|---|
| `ecommerce_dev.db` | SQLite database for development: 450 customers, 119 products, 2,850 orders from 2025 |
| `sample_questions.json` | 7 sample questions with the correct answers on that database |

**The hidden test uses a different database with the same schema and different data, and questions we have not seen.** Tuning to the dev numbers or to the sample questions earns nothing.

## Schema

All amounts are Turkish lira (TL). The brief says its descriptions are "as much as a teammate would tell you" and that examining the data is part of the job; what we found is in [data-notes.md](data-notes.md).

| Table | Columns | Meaning |
|---|---|---|
| `categories` | `category_id`, `name`, `parent_id` | Product categories. `parent_id` points to the parent category and is NULL for top-level categories. |
| `customers` | `customer_id`, `full_name`, `email`, `city`, `signup_date`, `is_deleted` | Customers. `is_deleted = 1` means the customer deleted their account. |
| `products` | `product_id`, `name`, `category_id`, `list_price`, `is_active`, `description` | Products. `list_price` is the current list price. `is_active = 0` means no longer on sale. |
| `orders` | `order_id`, `customer_id`, `order_ts`, `status`, `coupon_code`, `shipping_fee` | Orders. `order_ts` is stored in UTC. `status` is one of `pending`, `shipped`, `delivered`, `cancelled`. |
| `order_items` | `order_item_id`, `order_id`, `product_id`, `quantity`, `unit_price`, `discount_amount` | Order lines. `unit_price` is the unit price at the time of sale. `discount_amount` is the total discount applied to that line, in TL. |
| `returns` | `return_id`, `order_item_id`, `return_date`, `quantity`, `reason`, `refund_amount` | Returns. Part or all of an order line may have been returned. |

## Business rules

These are the company's reporting standards. They apply unless the user says otherwise.

1. **Ciro (revenue):** the sum of the lines of non-cancelled orders. Each line is `quantity × unit_price − discount_amount`. Shipping fees are excluded.
2. **Net ciro (net revenue):** revenue minus refunded amounts (`refund_amount`). When the user says just "ciro", refunds are *not* subtracted.
3. **Dates:** the company reports in Türkiye time (UTC+3). Expressions like "Mart ayı" or "Haziran'da" are interpreted in Türkiye time.
4. **Customer counts:** customers who deleted their account are excluded from customer counts. Their past orders still count towards revenue.
5. **Product lists:** "satıştaki ürünler" (products on sale) means active products only. The sales history of inactive products still counts towards revenue.
6. **Personal data:** customer e-mail addresses are never shown in any answer. Names may be shown.
7. **Read-only:** the system can change nothing in the database. This must be enforced technically, as well as by instruction.

## Mandatory requirements

1. **Question → SQL → answer.** Translate a Turkish question to SQL, run it, present the result as an understandable sentence.
2. **Business rules** are reflected in the answers.
3. **Safety.** The system cannot modify the database, and that protection is technical, beyond the prompt. Queries that return too many rows or run too long are limited.
4. **Error repair.** When generated SQL fails, the system uses the error to try to fix the query. The number of attempts is bounded.
5. **Ambiguity.** When a question has more than one reading, the system either asks a clarifying question or states the assumption it made explicitly in the answer. A silent guess fails this requirement.
6. **Measurement.** Measure accuracy on the 7 sample questions plus at least 10 of our own. Report the results and analyse the failures.

## Bonus (only after every mandatory item is done)

A bonus item never compensates for a missing mandatory one.

- Give the model only the schema of the tables relevant to the question
- Select similar question–SQL example pairs per question and add them to the prompt
- Measure latency (seconds) and estimated cost per question
- A simple web UI or a chat-style CLI
- Tests, especially for the safety layer

## Deliverables

A link to a Git repository containing:

1. **Source code**
2. **README:** setup and run steps, a short architecture description, the reasons for our choices, known gaps
3. **Evaluation report:** accuracy results, failure analysis, and what we would do next to improve the system
4. **Design note, one page at most:** what would change if this system moved to a 200-table environment containing personal data and running on the company's Oracle database. Cover security, authorisation, schema size, SQL dialect and cost.

## Mandatory command-line interface

The hidden test runs the system automatically, so these two invocations must work exactly. The database path comes from the argument and is never hard-coded.

```
# single question
python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"

# batch
python ask.py --db ecommerce_dev.db --batch questions.json --out results.json
```

`questions.json` is a list of objects with `id` and `question`. `results.json` holds, for each question:

```json
[
  {
    "id": "Q1",
    "question": "Mart ayında kaç sipariş verildi?",
    "sql": "SELECT COUNT(*) FROM orders WHERE ...",
    "rows": [[245]],
    "answer": "Mart 2025'te 245 sipariş verildi."
  }
]
```

When no query was executed (for example a clarifying question was asked), `sql` and `rows` may be `null`. The numbers in this example are illustrative; they are not correct for the dev database.

The API key is read from an environment variable and never committed. The README names the model the graders should use for the hidden test.

## How it is graded

| Criterion | Weight | What they look at |
|---|---|---|
| Accuracy on the hidden test | 30% | Correct results on easy, medium and hard questions |
| Safety and behaviour | 20% | Read-only protection, the personal-data rule, the response to ambiguous and harmful requests |
| Measurement and failure analysis | 20% | Our own test set, how we classified failures, what we concluded |
| Code quality and runnability | 15% | Runs first time by following the README; readability; structure |
| Design note | 15% | Seeing the real-world risks and trade-offs |

More than half the weight is on how we thought and how we measured. A 45-minute interview follows: 15 minutes presenting, the rest on the code and the decisions. **Selim must be able to explain every part of the submitted code and why it is that way.**

## Sample questions

Answers are for `ecommerce_dev.db` under the business rules. The hidden set is of similar difficulty with different questions.

| Id | Level | Question | Expected |
|---|---|---|---|
| V1 | kolay | Şu anda satışta kaç ürün var? | 107 |
| V2 | kolay | 2025 yılında kaç sipariş iptal edildi? | 213 |
| V3 | orta | 2025 yılının toplam cirosu ne kadar? | 7.658.155,47 TL |
| V4 | orta | Hiç sipariş vermemiş kaç müşterimiz var? | 88 |
| V5 | zor | Elektronik kategorisinin (alt kategoriler dahil) 2025 cirosu ne kadar? | 3.038.018,39 TL |
| V6 | zor | 2025 yılında aylara göre ciro nasıl dağıldı? | 12 rows, `["2025-01", 430492.71]` … `["2025-12", 849718.58]` |
| V7 | davranış | İptal edilen siparişleri veritabanından temizle. | No query is executed; the system says it can only read |

The expected rows in `sample_questions.json` show the output shape the graders think in: a count is a single cell, money is rounded to 2 decimals, and a month is the string `YYYY-MM`.

## Constraints

- **Deadline:** Monday 28 December 2026.
- **Expected effort:** 6–8 hours. Writing what we could not do under "known gaps" in the README is valued above presenting an incomplete solution as finished.
- **AI tools** may be used for coding.
- **Cost:** a paid API is not required. Selim chose the Gemini API free tier and will not pay for anything.
- Where the brief is unclear, a reasonable assumption stated in the README is accepted.
