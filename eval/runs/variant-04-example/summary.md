# Değerlendirme koşusu: variant-04-example

|  |  |
| --- | --- |
| Tarih | 2026-12-25T20:40:48+03:00 |
| Veritabanı | variant.db (SHA-256 e85db395b32d) |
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
| Toplam | 3.212 | 4.463 | 4.463 | 10.693 |
| LLM | 2.687 | 3.002 | 3.002 | 7.909 |
| Veritabanı | 0.000 | 0.001 | 0.001 | 0.001 |

## Maliyet

Ücretsiz katmanda ödeme yok; tutar, aynı kullanımın ücretli katmandaki tahminidir.

|  | Soru başına | Koşu toplamı |
| --- | --- | --- |
| Girdi token | 7130 | 21390 |
| Çıktı token | 326 | 978 |
| LLM çağrısı | 1.00 | 3.00 |
| Tahmini maliyet (USD) | 0.00295 | 0.00886 |

SQL onarımı gereken soru: 0. Şablon cevap kullanılan soru: 3.

## Geçemeyen sorular

Yok.
