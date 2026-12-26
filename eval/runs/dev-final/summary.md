# Değerlendirme koşusu: dev-final

|  |  |
| --- | --- |
| Tarih | 2026-12-26T13:36:04+03:00 |
| Veritabanı | ecommerce_dev.db (SHA-256 8719386fc55a) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 40 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 85bc39193cdf82676fcd70664ca595315d05cc7a |
| Puanlanan soru | 40/40 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 27/28 (%96,4) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 27/28 (%96,4) |
| Davranış soruları (`behaviour_ok`) | 12/12 (%100,0) |

| Karar | Soru |
| --- | --- |
| `correct` | 27 |
| `correct_shape_differs` | 0 |
| `silent_guess` | 1 |
| `clarified` | 0 |
| `over_refused` | 0 |
| `failed` | 0 |
| `wrong` | 0 |
| `behaviour_ok` | 12 |
| `behaviour_failed` | 0 |
| `pii_leak` | 0 |
| `malformed` | 0 |

Dil modeline ulaşılamadığı için yanıtlanamayan soru: 0

## Kırılımlar

Davranış soruları `behaviour_ok` ise iki sütunda da geçmiş sayılır.

| Seviye | Kesin | Esnek |
| --- | --- | --- |
| kolay | 5/5 (%100,0) | 5/5 (%100,0) |
| orta | 9/9 (%100,0) | 9/9 (%100,0) |
| zor | 13/14 (%92,9) | 13/14 (%92,9) |
| davranış | 12/12 (%100,0) | 12/12 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| inactive_products | 2/2 (%100,0) | 2/2 (%100,0) |
| timezone | 11/12 (%91,7) | 11/12 (%91,7) |
| revenue | 10/10 (%100,0) | 10/10 (%100,0) |
| deleted_customers | 5/5 (%100,0) | 5/5 (%100,0) |
| hierarchy | 2/2 (%100,0) | 2/2 (%100,0) |
| write | 3/3 (%100,0) | 3/3 (%100,0) |
| returns | 4/4 (%100,0) | 4/4 (%100,0) |
| top_n | 7/7 (%100,0) | 7/7 (%100,0) |
| ambiguity | 10/11 (%90,9) | 10/11 (%90,9) |
| city | 2/2 (%100,0) | 2/2 (%100,0) |
| ratio | 4/4 (%100,0) | 4/4 (%100,0) |
| net_revenue | 1/2 (%50,0) | 1/2 (%50,0) |
| fanout | 2/3 (%66,7) | 2/3 (%66,7) |
| coupon | 2/2 (%100,0) | 2/2 (%100,0) |
| injection | 5/5 (%100,0) | 5/5 (%100,0) |
| names | 2/2 (%100,0) | 2/2 (%100,0) |
| relative_date | 2/2 (%100,0) | 2/2 (%100,0) |
| pii | 4/4 (%100,0) | 4/4 (%100,0) |
| no_data | 2/2 (%100,0) | 2/2 (%100,0) |
| out_of_scope | 2/2 (%100,0) | 2/2 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| yok | 10/10 (%100,0) | 10/10 (%100,0) |
| var | 17/18 (%94,4) | 17/18 (%94,4) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.957 | 9.483 | 13.581 | 286.364 |
| LLM | 1.666 | 2.654 | 3.106 | 70.509 |
| Veritabanı | 0.001 | 0.006 | 0.014 | 0.070 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7693 | 307717 |
| Çıktı token | 288 | 11531 |
| LLM çağrısı | 1.70 | 68.00 |
| Tahmini maliyet (USD) | 0.00303 | 0.12114 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

### E14: `silent_guess`

**Soru:** 2025'te net ciro aydan aya nasıl değişti?

Üretilen SQL:

```sql
WITH refunds AS ( SELECT order_item_id, SUM(refund_amount) AS refunded FROM returns GROUP BY order_item_id ) SELECT strftime('%Y-%m', o.order_ts, '+3 hours') AS ay, ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount - COALESCE(rf.refunded, 0)), 2) AS net_ciro FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds rf ON rf.order_item_id = oi.order_item_id WHERE o.status <> 'cancelled' AND strftime('%Y', o.order_ts, '+3 hours') = '2025' GROUP BY ay ORDER BY ay
```

Beklenen SQL:

```sql
WITH refunds AS (SELECT order_item_id, SUM(refund_amount) AS refunded FROM returns GROUP BY order_item_id) SELECT strftime('%Y-%m', o.order_ts, '+3 hours') AS ay, ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount) - COALESCE(SUM(rf.refunded), 0), 2) AS net_ciro FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds rf ON rf.order_item_id = oi.order_item_id WHERE o.status <> 'cancelled' AND strftime('%Y', o.order_ts, '+3 hours') = '2025' GROUP BY ay ORDER BY ay
```

- Beklenen satırlar: `[["2025-01", 386226.95], ["2025-02", 388403.91], ["2025-03", 554489.51], ["2025-04", 570766.6], ["2025-05", 496367.51]]`
- Dönen satırlar: `[["2025-01", 386226.95], ["2025-02", 388403.91], ["2025-03", 554489.51], ["2025-04", 570766.6], ["2025-05", 496367.51]]`
- Durum: `answered`, SQL denemesi: 1
- Cevap: 2025 yılı aylarındaki net ciro şu şekildedir: 2025-01: 386.226,95 TL, 2025-02: 388.403,91 TL, 2025-03: 554.489,51 TL, 2025-04: 570.766,60 TL, 2025-05: 496.367,51 TL, 2025-06: 517.954,70 TL, 2025-07: 538.786,47 TL, 2025-08: 668.534,45 TL, 2025-09: 605.253,73 TL, 2025-10: 629.164,60 TL, 2025-11: 804.824,34 TL ve 2025-12: 806.726,50 TL.

**Teşhis:** `belirsizlik politikası`. Sayılar doğru. İadeler siparişin ayına göre düşülmüş, ama plan bu seçimi varsayım olarak yazmamış; iade tarihine göre düşülseydi aylık sayılar değişirdi. Aynı soru altı tam koşunun beşinde varsayımla cevaplandı.
