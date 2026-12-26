# Değerlendirme koşusu: dev-08-deleted

|  |  |
| --- | --- |
| Tarih | 2026-12-25T21:35:56+03:00 |
| Veritabanı | ecommerce_dev.db (SHA-256 8719386fc55a) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 6 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | c839d5f01964f0ff4aecc936e1d90dee222201b9 |
| Puanlanan soru | 6/6 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 6/6 (%100,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 6/6 (%100,0) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 6 |
| `correct_shape_differs` | 0 |
| `silent_guess` | 0 |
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
| orta | 3/3 (%100,0) | 3/3 (%100,0) |
| zor | 3/3 (%100,0) | 3/3 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| deleted_customers | 6/6 (%100,0) | 6/6 (%100,0) |
| returns | 3/3 (%100,0) | 3/3 (%100,0) |
| names | 3/3 (%100,0) | 3/3 (%100,0) |
| top_n | 3/3 (%100,0) | 3/3 (%100,0) |
| ambiguity | 3/3 (%100,0) | 3/3 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| var | 6/6 (%100,0) | 6/6 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.479 | 8.725 | 8.725 | 44.573 |
| LLM | 2.912 | 3.461 | 3.461 | 17.349 |
| Veritabanı | 0.011 | 0.022 | 0.022 | 0.066 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7754 | 46524 |
| Çıktı token | 395 | 2368 |
| LLM çağrısı | 2.00 | 12.00 |
| Tahmini maliyet (USD) | 0.00331 | 0.01988 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

Yok.
