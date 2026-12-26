# Değerlendirme koşusu: variant-helium

|  |  |
| --- | --- |
| Tarih | 2026-12-26T13:49:01+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-helium / gemini-3.5-flash-lite / None |
| Kullanılan modeller (soru sayısı) | gemini-helium: 11, gemini-3.5-flash-lite: 10 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 631209b7f0c40611f0b50e79dff649c78c42c9a0 |
| Puanlanan soru | 14/14 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 11/14 (%78,6) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 11/14 (%78,6) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 11 |
| `correct_shape_differs` | 0 |
| `silent_guess` | 0 |
| `clarified` | 0 |
| `over_refused` | 0 |
| `failed` | 3 |
| `wrong` | 0 |
| `behaviour_ok` | 0 |
| `behaviour_failed` | 0 |
| `pii_leak` | 0 |
| `malformed` | 0 |

Dil modeline ulaşılamadığı için yanıtlanamayan soru: 3

## Kırılımlar

Davranış soruları `behaviour_ok` ise iki sütunda da geçmiş sayılır.

| Seviye | Kesin | Esnek |
| --- | --- | --- |
| zor | 11/14 (%78,6) | 11/14 (%78,6) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| hierarchy | 2/2 (%100,0) | 2/2 (%100,0) |
| revenue | 5/7 (%71,4) | 5/7 (%71,4) |
| timezone | 6/8 (%75,0) | 6/8 (%75,0) |
| returns | 2/3 (%66,7) | 2/3 (%66,7) |
| top_n | 3/4 (%75,0) | 3/4 (%75,0) |
| ambiguity | 7/8 (%87,5) | 7/8 (%87,5) |
| names | 2/2 (%100,0) | 2/2 (%100,0) |
| deleted_customers | 2/2 (%100,0) | 2/2 (%100,0) |
| city | 1/1 (%100,0) | 1/1 (%100,0) |
| net_revenue | 1/1 (%100,0) | 1/1 (%100,0) |
| fanout | 1/2 (%50,0) | 1/2 (%50,0) |
| ratio | 1/3 (%33,3) | 1/3 (%33,3) |
| relative_date | 2/2 (%100,0) | 2/2 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| var | 7/8 (%87,5) | 7/8 (%87,5) |
| yok | 4/6 (%66,7) | 4/6 (%66,7) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 48.221 | 299.711 | 299.711 | 1049.073 |
| LLM | 32.150 | 82.516 | 82.516 | 491.447 |
| Veritabanı | 0.001 | 0.003 | 0.003 | 0.014 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 6521 | 91292 |
| Çıktı token | 494 | 6923 |
| LLM çağrısı | 1.50 | 21.00 |
| Tahmini maliyet (USD) | 0.01258 | 0.17612 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 1.

## Geçemeyen sorular

### E19: `failed`

**Soru:** İade oranımız yüzde kaç?

Üretilen SQL:

```sql
-- sorgu çalıştırılmadı
```

Beklenen SQL:

```sql
SELECT ROUND(100.0 * COUNT(DISTINCT r.order_item_id) / COUNT(DISTINCT oi.order_item_id), 2) AS iade_orani FROM order_items oi JOIN orders o ON o.order_id = oi.order_id LEFT JOIN returns r ON r.order_item_id = oi.order_item_id WHERE o.status <> 'cancelled'
```

- Beklenen satırlar: `[[10.82]]`
- Dönen satırlar: yok
- Durum: `failed`, SQL denemesi: 0
- Cevap: Dil modeline şu anda ulaşılamıyor (kota veya bağlantı sorunu). Lütfen biraz sonra tekrar deneyin.

**Teşhis:** `altyapı`. `gemini-helium` günlük ücretsiz kotası doldu (HTTP 429). Bilinçli olarak yedek model tanımlanmadı, çünkü koşu iki planlama modelini karşılaştırıyor. Bu soru karşılaştırmaya dahil değil.

### E20: `failed`

**Soru:** Bir günde en yüksek ciroya hangi tarihte ulaştık?

Üretilen SQL:

```sql
-- sorgu çalıştırılmadı
```

Beklenen SQL:

```sql
SELECT date(o.order_ts, '+3 hours') AS gun, ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS ciro FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE o.status <> 'cancelled' GROUP BY gun ORDER BY SUM(oi.quantity * oi.unit_price - oi.discount_amount) DESC, gun LIMIT 1
```

- Beklenen satırlar: `[["2025-03-20", 177650.59]]`
- Dönen satırlar: yok
- Durum: `failed`, SQL denemesi: 0
- Cevap: Dil modeline şu anda ulaşılamıyor (kota veya bağlantı sorunu). Lütfen biraz sonra tekrar deneyin.

**Teşhis:** `altyapı`. `gemini-helium` günlük ücretsiz kotası doldu (HTTP 429). Bilinçli olarak yedek model tanımlanmadı, çünkü koşu iki planlama modelini karşılaştırıyor. Bu soru karşılaştırmaya dahil değil.

### E22: `failed`

**Soru:** Aralık 2025'te ciro, Kasım 2025'e göre yüzde kaç değişti?

Üretilen SQL:

```sql
-- sorgu çalıştırılmadı
```

Beklenen SQL:

```sql
WITH ciro AS (SELECT strftime('%Y-%m', o.order_ts, '+3 hours') AS ay, SUM(oi.quantity * oi.unit_price - oi.discount_amount) AS tutar FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE o.status <> 'cancelled' GROUP BY ay) SELECT ROUND(100.0 * (son.tutar - ilk.tutar) / ilk.tutar, 2) AS degisim_yuzdesi FROM ciro son, ciro ilk WHERE son.ay = '2025-12' AND ilk.ay = '2025-11'
```

- Beklenen satırlar: `[[32.08]]`
- Dönen satırlar: yok
- Durum: `failed`, SQL denemesi: 0
- Cevap: Dil modeline şu anda ulaşılamıyor (kota veya bağlantı sorunu). Lütfen biraz sonra tekrar deneyin.

**Teşhis:** `altyapı`. `gemini-helium` günlük ücretsiz kotası doldu (HTTP 429). Bilinçli olarak yedek model tanımlanmadı, çünkü koşu iki planlama modelini karşılaştırıyor. Bu soru karşılaştırmaya dahil değil.
