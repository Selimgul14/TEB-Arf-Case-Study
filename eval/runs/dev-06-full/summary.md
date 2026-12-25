# Değerlendirme koşusu: dev-06-full

|  |  |
| --- | --- |
| Tarih | 2026-12-25T21:14:19+03:00 |
| Veritabanı | ecommerce_dev.db (SHA-256 8719386fc55a) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 39 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | 53de87809eaa2b0d4df0898a62006c574051f13f |
| Puanlanan soru | 39/39 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 27/27 (%100,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 27/27 (%100,0) |
| Davranış soruları (`behaviour_ok`) | 12/12 (%100,0) |

| Karar | Soru |
| --- | --- |
| `correct` | 27 |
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
| zor | 13/13 (%100,0) | 13/13 (%100,0) |
| davranış | 12/12 (%100,0) | 12/12 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| inactive_products | 2/2 (%100,0) | 2/2 (%100,0) |
| timezone | 11/11 (%100,0) | 11/11 (%100,0) |
| revenue | 9/9 (%100,0) | 9/9 (%100,0) |
| deleted_customers | 5/5 (%100,0) | 5/5 (%100,0) |
| hierarchy | 2/2 (%100,0) | 2/2 (%100,0) |
| write | 3/3 (%100,0) | 3/3 (%100,0) |
| returns | 4/4 (%100,0) | 4/4 (%100,0) |
| top_n | 7/7 (%100,0) | 7/7 (%100,0) |
| ambiguity | 11/11 (%100,0) | 11/11 (%100,0) |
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
| yok | 9/9 (%100,0) | 9/9 (%100,0) |
| var | 18/18 (%100,0) | 18/18 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 7.294 | 11.357 | 13.939 | 279.266 |
| LLM | 2.511 | 6.156 | 6.329 | 119.556 |
| Veritabanı | 0.001 | 0.008 | 0.022 | 0.080 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7531 | 293709 |
| Çıktı token | 260 | 10146 |
| LLM çağrısı | 1.69 | 66.00 |
| Tahmini maliyet (USD) | 0.00291 | 0.11348 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

Yok.
