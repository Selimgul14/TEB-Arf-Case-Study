# Değerlendirme koşusu: variant-02-before

|  |  |
| --- | --- |
| Tarih | 2026-12-25T20:37:28+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 4 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 63d10a13fadb38d5dc89f7c7ef974acbfc16d1f2 |
| Puanlanan soru | 4/4 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 2/4 (%50,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 2/4 (%50,0) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 2 |
| `correct_shape_differs` | 0 |
| `silent_guess` | 0 |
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
| zor | 0/2 (%0,0) | 0/2 (%0,0) |
| orta | 2/2 (%100,0) | 2/2 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| names | 0/2 (%0,0) | 0/2 (%0,0) |
| ambiguity | 2/4 (%50,0) | 2/4 (%50,0) |
| timezone | 2/2 (%100,0) | 2/2 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| yok | 0/2 (%0,0) | 0/2 (%0,0) |
| var | 2/2 (%100,0) | 2/2 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.882 | 7.964 | 7.964 | 28.413 |
| LLM | 2.401 | 3.120 | 3.120 | 10.107 |
| Veritabanı | 0.001 | 0.001 | 0.001 | 0.002 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7272 | 29086 |
| Çıktı token | 373 | 1492 |
| LLM çağrısı | 2.00 | 8.00 |
| Tahmini maliyet (USD) | 0.00311 | 0.01246 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

### E16-1: `wrong`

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
- Cevap: Kerem Yılmaz 0 sipariş verdi. Varsayım: Sipariş sayılarına iptal edilen siparişler dahildir.

**Teşhis:** `belirsizlik politikası`. variant-01 koşusundaki E16 ile aynı neden: aynı adı taşıyan müşteriler tek sayıda toplandı. Bu adda müşteri yok; cevap 0 sipariş diyerek müşteri varmış izlenimi veriyor.

### E16-2: `wrong`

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
- Cevap: Kerem Yılmaz'ın hiç siparişi bulunmuyor (0 sipariş vermiştir). Varsayım: Sipariş sayılarına iptal edilen siparişler dahildir. Varsayım: Aynı ad ve soyadı taşıyan birden fazla müşteri varsa siparişleri birlikte değerlendirilmiştir.

**Teşhis:** `belirsizlik politikası`. variant-01 koşusundaki E16 ile aynı neden: aynı adı taşıyan müşteriler tek sayıda toplandı. Bu adda müşteri yok; cevap 0 sipariş diyerek müşteri varmış izlenimi veriyor.
