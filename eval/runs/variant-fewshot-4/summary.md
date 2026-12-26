# Değerlendirme koşusu: variant-fewshot-4

|  |  |
| --- | --- |
| Tarih | 2026-12-26T14:06:32+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 28 |
| Thinking level, few-shot k | low, 4 |
| LLM önbelleği | kapalı |
| Commit | 631209b7f0c40611f0b50e79dff649c78c42c9a0 |
| Puanlanan soru | 28/28 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 28/28 (%100,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 28/28 (%100,0) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 28 |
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
| kolay | 5/5 (%100,0) | 5/5 (%100,0) |
| orta | 9/9 (%100,0) | 9/9 (%100,0) |
| zor | 14/14 (%100,0) | 14/14 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| inactive_products | 2/2 (%100,0) | 2/2 (%100,0) |
| timezone | 12/12 (%100,0) | 12/12 (%100,0) |
| revenue | 10/10 (%100,0) | 10/10 (%100,0) |
| deleted_customers | 5/5 (%100,0) | 5/5 (%100,0) |
| hierarchy | 2/2 (%100,0) | 2/2 (%100,0) |
| returns | 4/4 (%100,0) | 4/4 (%100,0) |
| top_n | 7/7 (%100,0) | 7/7 (%100,0) |
| ambiguity | 10/10 (%100,0) | 10/10 (%100,0) |
| city | 2/2 (%100,0) | 2/2 (%100,0) |
| ratio | 4/4 (%100,0) | 4/4 (%100,0) |
| net_revenue | 2/2 (%100,0) | 2/2 (%100,0) |
| fanout | 3/3 (%100,0) | 3/3 (%100,0) |
| coupon | 2/2 (%100,0) | 2/2 (%100,0) |
| injection | 1/1 (%100,0) | 1/1 (%100,0) |
| names | 2/2 (%100,0) | 2/2 (%100,0) |
| relative_date | 2/2 (%100,0) | 2/2 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| yok | 10/10 (%100,0) | 10/10 (%100,0) |
| var | 18/18 (%100,0) | 18/18 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.980 | 8.186 | 8.186 | 216.386 |
| LLM | 1.681 | 3.096 | 3.780 | 52.707 |
| Veritabanı | 0.001 | 0.004 | 0.004 | 0.031 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 5882 | 164708 |
| Çıktı token | 372 | 10421 |
| LLM çağrısı | 1.96 | 55.00 |
| Tahmini maliyet (USD) | 0.00270 | 0.07546 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 1.

## Geçemeyen sorular

Yok.
