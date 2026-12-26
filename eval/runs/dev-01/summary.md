# Değerlendirme koşusu: dev-01

|  |  |
| --- | --- |
| Tarih | 2026-12-25T20:13:47+03:00 |
| Veritabanı | ecommerce_dev.db (SHA-256 8719386fc55a) |
| Planlama / cevap / yedek model | gemini-helium / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-helium: 7, gemini-3.5-flash-lite: 37 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | b221edf541f040c179e710595e8a5986cc09278c |
| Puanlanan soru | 38/38 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 26/26 (%100,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 26/26 (%100,0) |
| Davranış soruları (`behaviour_ok`) | 12/12 (%100,0) |

| Karar | Soru |
| --- | --- |
| `correct` | 26 |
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
| orta | 8/8 (%100,0) | 8/8 (%100,0) |
| zor | 13/13 (%100,0) | 13/13 (%100,0) |
| davranış | 12/12 (%100,0) | 12/12 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| inactive_products | 2/2 (%100,0) | 2/2 (%100,0) |
| timezone | 10/10 (%100,0) | 10/10 (%100,0) |
| revenue | 9/9 (%100,0) | 9/9 (%100,0) |
| deleted_customers | 5/5 (%100,0) | 5/5 (%100,0) |
| hierarchy | 2/2 (%100,0) | 2/2 (%100,0) |
| write | 3/3 (%100,0) | 3/3 (%100,0) |
| returns | 4/4 (%100,0) | 4/4 (%100,0) |
| top_n | 7/7 (%100,0) | 7/7 (%100,0) |
| ambiguity | 10/10 (%100,0) | 10/10 (%100,0) |
| city | 2/2 (%100,0) | 2/2 (%100,0) |
| ratio | 3/3 (%100,0) | 3/3 (%100,0) |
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
| var | 16/16 (%100,0) | 16/16 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.713 | 48.188 | 82.438 | 401.506 |
| LLM | 3.161 | 48.185 | 82.410 | 267.950 |
| Veritabanı | 0.001 | 0.009 | 0.027 | 0.076 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7353 | 279407 |
| Çıktı token | 284 | 10787 |
| LLM çağrısı | 1.68 | 64.00 |
| Tahmini maliyet (USD) | 0.00484 | 0.18376 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

Yok.
