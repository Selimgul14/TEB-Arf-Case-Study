# Değerlendirme koşusu: dev-04-example

|  |  |
| --- | --- |
| Tarih | 2026-12-25T20:40:24+03:00 |
| Veritabanı | ecommerce_dev.db (SHA-256 8719386fc55a) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 3 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 8d8814d24c5204dd4eec0511ee62835d45835ba3 |
| Puanlanan soru | 3/3 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 3/3 (%100,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 3/3 (%100,0) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 3 |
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
| zor | 3/3 (%100,0) | 3/3 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| names | 3/3 (%100,0) | 3/3 (%100,0) |
| ambiguity | 3/3 (%100,0) | 3/3 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| var | 3/3 (%100,0) | 3/3 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 6.678 | 9.319 | 9.319 | 21.960 |
| LLM | 3.156 | 4.464 | 4.464 | 9.701 |
| Veritabanı | 0.003 | 0.003 | 0.003 | 0.007 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7616 | 22848 |
| Çıktı token | 404 | 1213 |
| LLM çağrısı | 2.00 | 6.00 |
| Tahmini maliyet (USD) | 0.00330 | 0.00989 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

Yok.
