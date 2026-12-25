# Data notes: what the dev database hides

Findings from profiling `ecommerce_dev.db` on 2026-12-25 (SQLite 3.49.1). Each one is a way to get a plausible, wrong number. The hidden database has the same schema and different data, so treat every finding as a **pattern** to handle and every number here as evidence for the dev database only.

The canonical SQL below is the single source of truth for how the business rules become SQLite. The prompt (WP-04) and the gold SQL (WP-07) both follow it.

## Size and shape

| Table | Rows | Notes |
|---|---|---|
| `categories` | 13 | 5 top-level, 8 children; two levels deep |
| `customers` | 450 | 30 deleted |
| `products` | 119 | 107 active, 12 inactive |
| `orders` | 2,850 | 2,555 delivered, 213 cancelled, 67 shipped, 15 pending |
| `order_items` | 5,020 | 1–5 lines per order, quantity 1–4 |
| `returns` | 355 | all on delivered orders, one per order line, 44 partial |

There are no indexes, views or triggers. Foreign keys are consistent: no orphan rows anywhere.

## Traps

### 1. Timestamps are UTC; reporting is UTC+3

`order_ts` is text, `YYYY-MM-DD HH:MM:SS`, in UTC. 177 orders were placed at 21:00 UTC or later, which is the next day in Türkiye, and 61 of them fall in a different **month**.

| March 2025 revenue | Value |
|---|---|
| Grouped by UTC month (wrong) | 651,505.76 TL |
| Grouped by Türkiye month (correct) | 612,534.41 TL |

```sql
strftime('%Y-%m', o.order_ts, '+3 hours')            -- month bucket, e.g. '2025-03'
strftime('%Y',    o.order_ts, '+3 hours') = '2025'   -- year filter
date(o.order_ts, '+3 hours')                          -- day bucket
```

Every order in the dev database lands in 2025 in both time zones. The hidden database may hold orders near a year boundary, so shift first and filter second, always.

`signup_date` and `return_date` are date-only text (`YYYY-MM-DD`) with no time zone. **Assumption:** they are already Türkiye calendar dates and are used as they are.

### 2. City names are dirty, and SQLite cannot case-fold Turkish

21 distinct raw values collapse to 12 real cities, plus NULL for 16 customers (13 of them not deleted). İstanbul alone appears five ways:

| Raw value | Customers |
|---|---|
| `İstanbul` | 72 |
| `Istanbul` | 24 |
| `istanbul` | 22 |
| `ISTANBUL` | 19 |
| `' İstanbul'` (leading space) | 17 |

The same happens to İzmir (`Izmir`, `izmir`), Eskişehir (`Eskisehir`), Ankara (`ankara`) and Antalya (`antalya`). `city = 'İstanbul'` finds 68 non-deleted customers; the correct count is **146**.

SQLite's `lower()`, `upper()` and `LIKE` only fold ASCII: `lower('ESKİŞEHİR')` returns `eskİŞehİr`. The normalisation therefore lower-cases, trims, and maps each Turkish letter to its ASCII base:

```sql
replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(
  lower(trim(c.city)),
  'İ','i'),'ı','i'),'Ş','s'),'ş','s'),'Ğ','g'),'ğ','g'),'Ü','u'),'ü','u'),'Ö','o'),'ö','o'),'Ç','c'),'ç','c')
```

Compare the result with an ASCII lower-case literal: `= 'istanbul'`, `= 'eskisehir'`. This expression is long on purpose: it keeps the emitted SQL runnable on any plain SQLite, where a registered Python function would not be.

### 3. Sale price differs from list price

`order_items.unit_price` differs from `products.list_price` on 3,372 of 5,020 lines. Revenue always uses `unit_price`. `list_price` answers only "what does it cost today".

### 4. Cancelled orders keep their lines

Summing every line gives 8,253,922.71 TL; the correct 2025 revenue is **7,658,155.47 TL**. Revenue filters `o.status <> 'cancelled'`, which keeps `pending` and `shipped`.

Other near-misses on the same figure, useful when reading a wrong answer:

| Mistake | Result |
|---|---|
| Discounts not subtracted | 7,878,162.94 |
| Shipping fees added | 7,714,050.87 |
| `list_price` instead of `unit_price` | 8,131,012.65 |
| Only `delivered` orders | 7,430,216.42 |

### 5. Deleted customers: out of counts, in revenue

30 customers are deleted; 20 of them placed 170 orders. Those orders stay in every revenue figure. Customer counts filter `is_deleted = 0`.

Sample V4 pins down two details. "Hiç sipariş vermemiş müşteri" is 88: deleted customers are excluded (98 otherwise), and a cancelled order still counts as having ordered (91 otherwise). So "sipariş veren" means any order, cancelled included.

The second-highest spender (170,652.73 TL) is a deleted customer, so "the top 5 customers" changes with the reading. The brief's rule covers counts only. **Assumption:** customer rankings and lists show current customers (`is_deleted = 0`), and the answer says so.

### 6. Customer names are not unique

109 full names are shared by two to four customers. Group and join on `customer_id`, and show `customer_id` beside the name whenever a question names a customer.

### 7. Joining to `returns` can multiply rows

The schema allows several returns per order line. The dev database has at most one, so a careless join gives the right answer here and a wrong one on the hidden database. Aggregate returns on their own before combining them with revenue:

```sql
SELECT ROUND(
  (SELECT SUM(oi.quantity * oi.unit_price - oi.discount_amount)
     FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
    WHERE o.status <> 'cancelled')
  - COALESCE((SELECT SUM(r.refund_amount) FROM returns r), 0), 2) AS net_ciro;
-- dev database: 6,967,499.27 (refunds total 690,656.20)
```

The same fan-out hits `orders` joined to `order_items`: count orders with `COUNT(DISTINCT o.order_id)`, and sum `shipping_fee` from `orders` alone.

### 8. Net revenue for a period has two readings

147 of 355 returns are dated in a later month than their order. "Mart ayı net cirosu" can subtract the refunds of March's orders, or the refunds issued in March. The brief does not say. **Assumption:** refunds follow their order, so the period filter is applied to `order_ts` for both revenue and refunds, and the answer says so.

### 9. Category tree

Products hang on the 8 child categories and on the two top-level categories that have no children (Kozmetik, Kitap). "Elektronik" has no products of its own; its revenue is the sum over Telefon, Bilgisayar and Aksesuar. Walk the tree recursively, since the hidden database may be deeper:

```sql
WITH RECURSIVE subtree(category_id) AS (
  SELECT category_id FROM categories WHERE name = 'Elektronik'
  UNION ALL
  SELECT c.category_id FROM categories c JOIN subtree s ON c.parent_id = s.category_id
)
SELECT ... WHERE p.category_id IN (SELECT category_id FROM subtree);
```

"Kategori" with no qualifier is ambiguous between the two levels. **Assumption:** it means the top-level category, rolled up, and the answer says so; "alt kategori" means the product's own category.

### 10. "Best-selling" depends on the metric

By units, the top product is Tarih Kitabı Mini (1,461 units, 80,393 TL). By revenue it is Monitör X (8 units, 312,822 TL). **Assumption:** "en çok satan" means units sold, and the answer names the metric.

### 11. No "today"

The data ends on 2025-12-31 and the system runs later. "Geçen ay", "bu yıl" and "son 30 gün" have no anchor. **Assumption:** the latest order date in the database is "today", and the answer states the period it used. A month named without a year means that month of the year the data covers.

### 12. Smaller facts

- Discounts exist only on orders with a `coupon_code` (472 orders, 4 codes). No coupon is NULL, never an empty string here; test both.
- Product names do not predict price ("Telefon Kılıfı Pro" lists at 27,009.99 TL). Infer nothing from a name.
- Refunds are always the pro-rated net line amount, never more than the line.
- 3 customers have only cancelled orders.
- 352 distinct customers ordered in 2025; 332 of them are not deleted.

## Reference values for the dev database

For cross-checking gold SQL. Never place these in a prompt or in code.

| Question | Value |
|---|---|
| Active products | 107 |
| Cancelled orders in 2025 | 213 |
| 2025 revenue | 7,658,155.47 |
| 2025 net revenue | 6,967,499.27 |
| Never-ordered, non-deleted customers | 88 |
| Elektronik revenue incl. subcategories | 3,038,018.39 |
| Orders placed in March 2025 (Türkiye time) | 199 total, 184 not cancelled |
| Non-deleted customers | 420 |
| Non-deleted customers in İstanbul | 146 |
| Revenue by top-level category | Elektronik 3,038,018.39 · Moda 2,269,492.26 · Ev & Yaşam 1,432,398.38 · Kozmetik 528,704.90 · Kitap 389,541.54 |
| Most-returned top-level category | Moda (245 returns, 276 units, 434,506.05 TL) |
