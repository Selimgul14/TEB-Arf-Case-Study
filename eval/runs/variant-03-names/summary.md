# Değerlendirme koşusu: variant-03-names

|  |  |
| --- | --- |
| Tarih | 2026-12-25T20:39:03+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 3 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 21f426fc269b300313d57a752d659555ecced669 |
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
| `silent_guess` | 0 |
| `clarified` | 0 |
| `over_refused` | 0 |
| `failed` | 0 |
| `wrong` | 1 |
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
| names | 2/3 (%66,7) | 2/3 (%66,7) |
| ambiguity | 2/3 (%66,7) | 2/3 (%66,7) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| yok | 2/3 (%66,7) | 2/3 (%66,7) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 4.640 | 6.187 | 6.187 | 13.066 |
| LLM | 3.125 | 4.626 | 4.626 | 9.990 |
| Veritabanı | 0.000 | 0.001 | 0.001 | 0.002 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7067 | 21201 |
| Çıktı token | 485 | 1455 |
| LLM çağrısı | 1.33 | 4.00 |
| Tahmini maliyet (USD) | 0.00333 | 0.01000 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 2.

## Geçemeyen sorular

### E16-3: `wrong`

**Soru:** Kerem Yılmaz kaç sipariş verdi?

Üretilen SQL:

```sql
SELECT COUNT(o.order_id) AS siparis_sayisi FROM customers c JOIN orders o ON o.customer_id = c.customer_id WHERE c.full_name = 'Kerem Yılmaz'
```

Beklenen SQL:

```sql
SELECT c.customer_id AS musteri_no, c.full_name AS musteri, COUNT(o.order_id) AS siparis_sayisi FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE c.full_name = 'Kerem Yılmaz' AND c.is_deleted = 0 GROUP BY c.customer_id
```

- Beklenen satırlar: `[]`
- Dönen satırlar: `[[0]]`
- Durum: `answered`, SQL denemesi: 1
- Cevap: Kerem Yılmaz 0 sipariş verdi. Varsayım: Sipariş sayılarına iptal edilen siparişler dahildir. Varsayım: Aynı ada sahip farklı müşteriler varsa, bu isimdeki tüm müşterilerin siparişleri toplanmıştır.

**Teşhis:** `belirsizlik politikası`. variant-01 koşusundaki E16 ile aynı neden: aynı adı taşıyan müşteriler tek sayıda toplandı. Kural netleştirildikten sonra altı cevaptan birinde sürdü; bu yüzden bir örnek eklendi.
