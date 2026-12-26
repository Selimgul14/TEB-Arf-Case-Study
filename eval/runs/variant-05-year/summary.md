# Değerlendirme koşusu: variant-05-year

|  |  |
| --- | --- |
| Tarih | 2026-12-25T20:41:43+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
| Planlama / cevap / yedek model | gemini-3.5-flash-lite / gemini-3.5-flash-lite / gemini-3.5-flash-lite |
| Kullanılan modeller (soru sayısı) | gemini-3.5-flash-lite: 2 |
| Thinking level, few-shot k | low, 0 |
| LLM önbelleği | kapalı |
| Commit | dacca4a9c656a30d563ddfc41aa9112bf97ed6df |
| Puanlanan soru | 2/2 |

## Sonuç

| Ölçü | Değer |
| --- | --- |
| Kesin doğruluk (`correct`) | 2/2 (%100,0) |
| Esnek doğruluk (`correct` + `correct_shape_differs`) | 2/2 (%100,0) |
| Davranış soruları (`behaviour_ok`) | 0/0 |

| Karar | Soru |
| --- | --- |
| `correct` | 2 |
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
| orta | 2/2 (%100,0) | 2/2 (%100,0) |

| Etiket | Kesin | Esnek |
| --- | --- | --- |
| timezone | 2/2 (%100,0) | 2/2 (%100,0) |
| ambiguity | 2/2 (%100,0) | 2/2 (%100,0) |

| Örnek bankasında benzer kalıp (yalnızca SQL soruları) | Kesin | Esnek |
| --- | --- | --- |
| var | 2/2 (%100,0) | 2/2 (%100,0) |

## Gecikme

Toplam süre, ücretsiz kota için çağrılar arasında beklenen süreyi de içerir.

| Soru başına saniye | Medyan | 95. yüzdelik | En yüksek | Koşu toplamı |
| --- | --- | --- | --- | --- |
| Toplam | 18.791 | 22.186 | 22.186 | 37.581 |
| LLM | 3.864 | 4.753 | 4.753 | 7.727 |
| Veritabanı | 0.001 | 0.001 | 0.001 | 0.002 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7527 | 15054 |
| Çıktı token | 202 | 403 |
| LLM çağrısı | 2.00 | 4.00 |
| Tahmini maliyet (USD) | 0.00276 | 0.00552 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 0.

## Geçemeyen sorular

Yok.
