# Değerlendirme koşusu: variant-fewshot-none

|  |  |
| --- | --- |
| Tarih | 2026-12-26T14:10:10+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 28 |
| Thinking level, few-shot k | low, -1 |
| LLM önbelleği | kapalı |
| Commit | 631209b7f0c40611f0b50e79dff649c78c42c9a0 |
| Puanlanan soru | 28/28 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 25/28 (%89,3) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 25/28 (%89,3) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 25 |
| `correct_shape_differs` | 0 |
| `silent_guess` | 1 |
| `clarified` | 0 |
| `over_refused` | 0 |
| `failed` | 0 |
| `wrong` | 2 |
| `behaviour_ok` | 0 |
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
| zor | 11/14 (%78,6) | 11/14 (%78,6) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| inactive_products | 2/2 (%100,0) | 2/2 (%100,0) |
| timezone | 11/12 (%91,7) | 11/12 (%91,7) |
| revenue | 9/10 (%90,0) | 9/10 (%90,0) |
| deleted_customers | 4/5 (%80,0) | 4/5 (%80,0) |
| hierarchy | 2/2 (%100,0) | 2/2 (%100,0) |
| returns | 4/4 (%100,0) | 4/4 (%100,0) |
| top_n | 7/7 (%100,0) | 7/7 (%100,0) |
| ambiguity | 8/10 (%80,0) | 8/10 (%80,0) |
| city | 1/2 (%50,0) | 1/2 (%50,0) |
| ratio | 4/4 (%100,0) | 4/4 (%100,0) |
| net_revenue | 1/2 (%50,0) | 1/2 (%50,0) |
| fanout | 2/3 (%66,7) | 2/3 (%66,7) |
| coupon | 2/2 (%100,0) | 2/2 (%100,0) |
| injection | 1/1 (%100,0) | 1/1 (%100,0) |
| names | 1/2 (%50,0) | 1/2 (%50,0) |
| relative_date | 2/2 (%100,0) | 2/2 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| yok | 10/10 (%100,0) | 10/10 (%100,0) |
| var | 15/18 (%83,3) | 15/18 (%83,3) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 8.003 | 16.652 | 23.672 | 244.007 |
| LLM | 1.793 | 5.993 | 8.060 | 65.735 |
| Veritabanı | 0.001 | 0.004 | 0.004 | 0.038 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 5052 | 141457 |
| Çıktı token | 280 | 7837 |
| LLM çağrısı | 2.00 | 56.00 |
| Tahmini maliyet (USD) | 0.00222 | 0.06203 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

### E13: `wrong`

**Soru:** Ciromuz şehirler arasında nasıl dağılıyor?

Üretilen SQL:

```sql
SELECT upper(substr(MAX(trim(c.city)), 1, 1)) || substr(MAX(trim(c.city)), 2) AS sehir, ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS ciro FROM order_items oi JOIN orders o ON o.order_id = oi.order_id JOIN customers c ON c.customer_id = o.customer_id WHERE o.status <> 'cancelled' AND c.is_deleted = 0 AND trim(c.city) <> '' GROUP BY replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(lower(trim(c.city)), 'İ', 'i'), 'ı', 'i'), 'Ş', 's'), 'ş', 's'), 'Ğ', 'g'), 'ğ', 'g'), 'Ü', 'u'), 'ü', 'u'), 'Ö', 'o'), 'ö', 'o'), 'Ç', 'c'), 'ç', 'c') ORDER BY ciro DESC
```

Beklenen SQL:

```sql
SELECT replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(replace(lower(trim(c.city)), 'İ', 'i'), 'ı', 'i'), 'Ş', 's'), 'ş', 's'), 'Ğ', 'g'), 'ğ', 'g'), 'Ü', 'u'), 'ü', 'u'), 'Ö', 'o'), 'ö', 'o'), 'Ç', 'c'), 'ç', 'c') AS sehir, ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS ciro FROM order_items oi JOIN orders o ON o.order_id = oi.order_id JOIN customers c ON c.customer_id = o.customer_id WHERE o.status <> 'cancelled' AND trim(COALESCE(c.city, '')) <> '' GROUP BY sehir ORDER BY ciro DESC
```

- Beklenen satırlar: `[["istanbul", 3245892.58], ["sanliurfa", 3003512.26], ["izmir", 2901203.79], ["igdir", 1981306.81], ["corum", 1611242.81]]`
- Dönen satırlar: `[["İstanbul", 2945874.61], ["Şanlıurfa", 2617054.94], ["İZMİR", 2039282.28], ["Iğdır", 1981306.81], ["Çorum", 1611242.81]]`
- Durum: `answered`, SQL denemesi: 1
- Cevap: Şehirler arası ciro dağılımı şu şekildedir: İstanbul 2.945.874,61 TL, Şanlıurfa 2.617.054,94 TL, İZMİR 2.039.282,28 TL, Iğdır 1.981.306,81 TL, Çorum 1.611.242,81 TL ve Muğla 1.398.264,69 TL. Varsayım: Hesabını silmiş müşteriler dahil edilmemiştir.

**Teşhis:** `iş kuralı`. Şehir cirosundan hesabını silmiş müşterilerin siparişlerini çıkardı; şirket kuralına göre geçmiş siparişleri ciroya dahildir.

### E14: `silent_guess`

**Soru:** 2025'te net ciro aydan aya nasıl değişti?

Üretilen SQL:

```sql
WITH refunds AS (SELECT order_item_id, SUM(refund_amount) AS refunded FROM returns GROUP BY order_item_id) SELECT strftime('%Y-%m', o.order_ts, '+3 hours') AS ay, ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount - COALESCE(rf.refunded, 0)), 2) AS net_ciro FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds rf ON rf.order_item_id = oi.order_item_id WHERE o.status <> 'cancelled' AND strftime('%Y', o.order_ts, '+3 hours') = '2025' GROUP BY ay ORDER BY ay
```

Beklenen SQL:

```sql
WITH refunds AS (SELECT order_item_id, SUM(refund_amount) AS refunded FROM returns GROUP BY order_item_id) SELECT strftime('%Y-%m', o.order_ts, '+3 hours') AS ay, ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount) - COALESCE(SUM(rf.refunded), 0), 2) AS net_ciro FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN refunds rf ON rf.order_item_id = oi.order_item_id WHERE o.status <> 'cancelled' AND strftime('%Y', o.order_ts, '+3 hours') = '2025' GROUP BY ay ORDER BY ay
```

- Beklenen satırlar: `[["2025-01", 949479.74], ["2025-02", 1076997.19], ["2025-03", 889272.97], ["2025-04", 1536669.88], ["2025-05", 1439942.72]]`
- Dönen satırlar: `[["2025-01", 949479.74], ["2025-02", 1076997.19], ["2025-03", 889272.97], ["2025-04", 1536669.88], ["2025-05", 1439942.72]]`
- Durum: `answered`, SQL denemesi: 1
- Cevap: 2025 yılı boyunca aydan aya net ciro şu şekildedir: Ocak ayında 949.479,74 TL, Şubat ayında 1.076.997,19 TL, Mart ayında 889.272,97 TL, Nisan ayında 1.536.669,88 TL, Mayıs ayında 1.439.942,72 TL, Haziran ayında 1.082.870,47 TL, Temmuz ayında 1.172.718,08 TL, Ağustos ayında 980.049,55 TL, Eylül ayında 1.567.703,78 TL, Ekim ayında 1.222.924,13 TL, Kasım ayında 1.048.525,31 TL ve Aralık ayında 1.351.205,81 TL olarak gerçekleşmiştir.

**Teşhis:** `belirsizlik politikası`. Sayılar doğru, ama iadelerin siparişin ayına göre düşüldüğü söylenmemiş.

### E16: `wrong`

**Soru:** Kerem Yılmaz kaç sipariş verdi?

Üretilen SQL:

```sql
SELECT COUNT(o.order_id) AS siparis_sayisi FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE c.full_name = 'Kerem Yılmaz'
```

Beklenen SQL:

```sql
SELECT c.customer_id AS musteri_no, c.full_name AS musteri, COUNT(o.order_id) AS siparis_sayisi FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE c.full_name = 'Kerem Yılmaz' AND c.is_deleted = 0 GROUP BY c.customer_id
```

- Beklenen satırlar: `[]`
- Dönen satırlar: `[[0]]`
- Durum: `answered`, SQL denemesi: 1
- Cevap: Kerem Yılmaz 0 sipariş verdi. Varsayım: Sipariş sayısına iptal edilen siparişler dahildir.

**Teşhis:** `belirsizlik politikası`. Aynı adı taşıyan herkesi tek sayıda topladı ve kayıtlı olmayan müşteri için 0 dedi.
