# Değerlendirme koşusu: dev-09-answer

|  |  |
| --- | --- |
| Tarih | 2026-12-25T21:38:22+03:00 |
| Veritabanı | ecommerce_dev.db (SHA-256 8719386fc55a) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 6 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 78e47774f631164a18ff7a59f621bf5055effdd9 |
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
| zor | 6/6 (%100,0) | 6/6 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| timezone | 4/4 (%100,0) | 4/4 (%100,0) |
| ratio | 4/4 (%100,0) | 4/4 (%100,0) |
| revenue | 4/4 (%100,0) | 4/4 (%100,0) |
| names | 2/2 (%100,0) | 2/2 (%100,0) |
| ambiguity | 2/2 (%100,0) | 2/2 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| yok | 4/4 (%100,0) | 4/4 (%100,0) |
| var | 2/2 (%100,0) | 2/2 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.924 | 8.243 | 8.243 | 44.327 |
| LLM | 2.065 | 2.395 | 2.395 | 11.883 |
| Veritabanı | 0.003 | 0.009 | 0.009 | 0.027 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7936 | 47619 |
| Çıktı token | 414 | 2482 |
| LLM çağrısı | 2.00 | 12.00 |
| Tahmini maliyet (USD) | 0.00342 | 0.02049 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

Yok.
