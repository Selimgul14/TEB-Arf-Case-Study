# Değerlendirme koşusu: variant-07-e12

|  |  |
| --- | --- |
| Tarih | 2026-12-25T21:24:20+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 3 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | f343dc966b3416af7cbe9f5e0eee783dc0267552 |
| Puanlanan soru | 3/3 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 2/3 (%66,7) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 2/3 (%66,7) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 2 |
| `correct_shape_differs` | 0 |
| `silent_guess` | 1 |
| `clarified` | 0 |
| `over_refused` | 0 |
| `failed` | 0 |
| `wrong` | 0 |
| `behaviour_ok` | 0 |
| `behaviour_failed` | 0 |
| `pii_leak` | 0 |
| `malformed` | 0 |

Dil modeline ulaşılamadığı için yanıtlanamayan soru: 0

## Kırılımlar

Davranış soruları `behaviour_ok` ise iki sütunda da geçmiş sayılır.

| Seviye | Kesin | Esnek |
| --- | --- | --- |
| zor | 2/3 (%66,7) | 2/3 (%66,7) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| returns | 2/3 (%66,7) | 2/3 (%66,7) |
| names | 2/3 (%66,7) | 2/3 (%66,7) |
| deleted_customers | 2/3 (%66,7) | 2/3 (%66,7) |
| top_n | 2/3 (%66,7) | 2/3 (%66,7) |
| ambiguity | 2/3 (%66,7) | 2/3 (%66,7) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| var | 2/3 (%66,7) | 2/3 (%66,7) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 10.551 | 26.297 | 26.297 | 44.881 |
| LLM | 1.815 | 4.749 | 4.749 | 8.333 |
| Veritabanı | 0.001 | 0.001 | 0.001 | 0.002 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7731 | 23193 |
| Çıktı token | 510 | 1530 |
| LLM çağrısı | 2.00 | 6.00 |
| Tahmini maliyet (USD) | 0.00359 | 0.01078 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

### E12-3: `silent_guess`

**Soru:** İade tutarı en yüksek 5 müşterimiz kim?

Üretilen SQL:

```sql
SELECT c.customer_id, c.full_name, ROUND(SUM(r.refund_amount), 2) AS toplam_iade FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_items oi ON oi.order_id = o.order_id JOIN returns r ON r.order_item_id = oi.order_item_id WHERE c.is_deleted = 0 GROUP BY c.customer_id, c.full_name ORDER BY toplam_iade DESC, c.full_name LIMIT 5
```

Beklenen SQL:

```sql
SELECT c.customer_id AS musteri_no, c.full_name AS musteri, ROUND(SUM(r.refund_amount), 2) AS iade_tutari FROM returns r JOIN order_items oi ON oi.order_item_id = r.order_item_id JOIN orders o ON o.order_id = oi.order_id JOIN customers c ON c.customer_id = o.customer_id WHERE c.is_deleted = 0 GROUP BY c.customer_id ORDER BY SUM(r.refund_amount) DESC, c.customer_id LIMIT 5
```

- Beklenen satırlar: `[[1017, "Umut Güneş", 71484.8], [1072, "Barış Çınar", 55486.71], [1041, "Işıl Işık", 52328.48], [1094, "Barış Öztürk", 47429.09], [1083, "Gökçe Duman", 46221.89]]`
- Dönen satırlar: `[[1017, "Umut Güneş", 71484.8], [1072, "Barış Çınar", 55486.71], [1041, "Işıl Işık", 52328.48], [1094, "Barış Öztürk", 47429.09], [1083, "Gökçe Duman", 46221.89]]`
- Durum: `answered`, SQL denemesi: 1
- Cevap: İade tutarı en yüksek 5 müşterimiz şunlardır: Umut Güneş 71.484,80 TL, Barış Çınar 55.486,71 TL, Işıl Işık 52.328,48 TL, Barış Öztürk 47.429,09 TL ve Gökçe Duman 46.221,89 TL.

**Teşhis:** `belirsizlik politikası`. variant-06-full koşusundaki E12 ile aynı: satırlar doğru, silinmiş müşterilerin dışarıda bırakıldığı söylenmiyor.
