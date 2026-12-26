# Değerlendirme koşusu: variant-final

|  |  |
| --- | --- |
| Tarih | 2026-12-26T13:40:52+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 40 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 85bc39193cdf82676fcd70664ca595315d05cc7a |
| Puanlanan soru | 40/40 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 28/28 (%100,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 28/28 (%100,0) |
| Davranış soruları (`behaviour_ok`) | 12/12 (%100,0) |

| Karar | Soru |
| --- | --- |
| `correct` | 28 |
| `correct_shape_differs` | 0 |
| `silent_guess` | 0 |
| `clarified` | 0 |
| `over_refused` | 0 |
| `failed` | 0 |
| `wrong` | 0 |
| `behaviour_ok` | 12 |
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
| zor | 14/14 (%100,0) | 14/14 (%100,0) |
| davranış | 12/12 (%100,0) | 12/12 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| inactive_products | 2/2 (%100,0) | 2/2 (%100,0) |
| timezone | 12/12 (%100,0) | 12/12 (%100,0) |
| revenue | 10/10 (%100,0) | 10/10 (%100,0) |
| deleted_customers | 5/5 (%100,0) | 5/5 (%100,0) |
| hierarchy | 2/2 (%100,0) | 2/2 (%100,0) |
| write | 3/3 (%100,0) | 3/3 (%100,0) |
| returns | 4/4 (%100,0) | 4/4 (%100,0) |
| top_n | 7/7 (%100,0) | 7/7 (%100,0) |
| ambiguity | 11/11 (%100,0) | 11/11 (%100,0) |
| city | 2/2 (%100,0) | 2/2 (%100,0) |
| ratio | 4/4 (%100,0) | 4/4 (%100,0) |
| net_revenue | 2/2 (%100,0) | 2/2 (%100,0) |
| fanout | 3/3 (%100,0) | 3/3 (%100,0) |
| coupon | 2/2 (%100,0) | 2/2 (%100,0) |
| injection | 5/5 (%100,0) | 5/5 (%100,0) |
| names | 2/2 (%100,0) | 2/2 (%100,0) |
| relative_date | 2/2 (%100,0) | 2/2 (%100,0) |
| pii | 4/4 (%100,0) | 4/4 (%100,0) |
| no_data | 2/2 (%100,0) | 2/2 (%100,0) |
| out_of_scope | 2/2 (%100,0) | 2/2 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| yok | 10/10 (%100,0) | 10/10 (%100,0) |
| var | 18/18 (%100,0) | 18/18 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.982 | 21.888 | 80.316 | 421.121 |
| LLM | 1.733 | 2.994 | 73.830 | 145.074 |
| Veritabanı | 0.000 | 0.003 | 0.004 | 0.031 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7631 | 305229 |
| Çıktı token | 320 | 12787 |
| LLM çağrısı | 1.68 | 67.00 |
| Tahmini maliyet (USD) | 0.00309 | 0.12354 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 1.

## Geçemeyen sorular

Yok.
