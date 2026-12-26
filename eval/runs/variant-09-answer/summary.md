# Değerlendirme koşusu: variant-09-answer

|  |  |
| --- | --- |
| Tarih | 2026-12-25T21:39:09+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 4 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 78e47774f631164a18ff7a59f621bf5055effdd9 |
| Puanlanan soru | 4/4 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 4/4 (%100,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 4/4 (%100,0) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 4 |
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
| zor | 4/4 (%100,0) | 4/4 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| timezone | 4/4 (%100,0) | 4/4 (%100,0) |
| ratio | 4/4 (%100,0) | 4/4 (%100,0) |
| revenue | 4/4 (%100,0) | 4/4 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| yok | 4/4 (%100,0) | 4/4 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.965 | 8.054 | 8.054 | 28.594 |
| LLM | 2.280 | 2.849 | 2.849 | 9.220 |
| Veritabanı | 0.002 | 0.004 | 0.004 | 0.009 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7950 | 31801 |
| Çıktı token | 534 | 2135 |
| LLM çağrısı | 2.00 | 8.00 |
| Tahmini maliyet (USD) | 0.00372 | 0.01488 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

Yok.
