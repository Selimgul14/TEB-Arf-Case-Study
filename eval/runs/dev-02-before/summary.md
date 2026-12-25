# Değerlendirme koşusu: dev-02-before

|  |  |
| --- | --- |
| Tarih | 2026-12-25T20:36:58+03:00 |
| Veritabanı | ecommerce_dev.db (SHA-256 8719386fc55a) |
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
| Toplam | 7.685 | 8.624 | 8.624 | 28.500 |
| LLM | 2.259 | 2.625 | 2.625 | 9.009 |
| Veritabanı | 0.001 | 0.002 | 0.002 | 0.005 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7319 | 29276 |
| Çıktı token | 187 | 747 |
| LLM çağrısı | 2.00 | 8.00 |
| Tahmini maliyet (USD) | 0.00266 | 0.01065 |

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

- Beklenen satırlar: `[[1, "Kerem Yılmaz", 2], [292, "Kerem Yılmaz", 5]]`
- Dönen satırlar: `[[7]]`
- Durum: `answered`, SQL denemesi: 1
- Cevap: Kerem Yılmaz 7 sipariş vermiştir. Varsayım: Sipariş sayılarına iptal edilen siparişler dahildir.

**Teşhis:** `belirsizlik politikası`. variant-01 koşusundaki E16 ile aynı neden: aynı adı taşıyan müşteriler tek sayıda toplandı. İki farklı müşterinin 2 ve 5 siparişi 7 olarak verildi.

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

- Beklenen satırlar: `[[1, "Kerem Yılmaz", 2], [292, "Kerem Yılmaz", 5]]`
- Dönen satırlar: `[[7]]`
- Durum: `answered`, SQL denemesi: 1
- Cevap: Kerem Yılmaz 7 sipariş vermiştir. Varsayım: Sipariş sayılarına iptal edilen siparişler dahildir. Varsayım: Aynı adı taşıyan birden fazla müşteri olması durumunda hepsi hesaba katılmıştır.

**Teşhis:** `belirsizlik politikası`. variant-01 koşusundaki E16 ile aynı neden: aynı adı taşıyan müşteriler tek sayıda toplandı. İki farklı müşterinin 2 ve 5 siparişi 7 olarak verildi.
