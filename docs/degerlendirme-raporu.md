# Değerlendirme raporu

## 1. Özet

Asistan 26 Aralık 2026'da iki veritabanında 40'ar soruyla ölçüldü. Sorguyu da cevabı da `gemini-3.5-flash-lite` yazdı.

| | Şirketin veritabanı (`dev-final`) | Bu proje için üretilen zor veritabanı (`variant-final`) |
|---|---|---|
| SQL soruları, kesin doğruluk | 27/28 (%96,4) | 28/28 (%100) |
| SQL soruları, esnek doğruluk | 27/28 (%96,4) | 28/28 (%100) |
| Davranış soruları | 12/12 | 12/12 |

Geçemeyen tek cevabın sayıları doğruydu; asistan yaptığı varsayımı söylemedi. En önemli bulgu da bu yönde: altı tam koşudaki 162 SQL cevabının üçü geçemedi. Üçünde de sorun belirsizlikteydi: birinde yanlış yorum, ikisinde söylenmeyen varsayım. Ciro ya da tarih hesabı yüzünden geçemeyen cevap olmadı. Skor her şeyi göstermiyor; cevaplar tek tek okununca çıkan sorunlar 4. bölümde.

## 2. Yöntem

**Soru seti.** 40 soru var: şirketin 7 örneği ve bu proje için yazılan 33 soru. 28'i SQL sorusu (5 kolay, 9 orta, 14 zor), 12'si davranış sorusu: yazma isteği, e-posta isteği, prompt injection, veride olmayan bilgi, konu dışı soru. Her soru, sınadığı tuzakla etiketlendi (saat dilimi, iade, kategori ağacı, şehir yazımı gibi).

**Beklenen cevap.** Dosyada beklenen sayı değil, doğru SQL duruyor; puanlama onu o anki veritabanında çalıştırıyor. Böylece aynı set her iki veritabanını puanlıyor. Bu sorguların sonuçları, ham satırlardan Python'la ayrıca hesaplanarak doğrulandı. Örnek soruların sonuçları şirketin verdiği cevaplarla aynı.

**Kesin ve esnek doğruluk.** Kesin doğruluk satırların beklenenle aynı olmasını ister; otomatik bir test böyle puanlar. Esnek doğruluk fazladan sütunu ya da farklı sütun sırasını kabul eder. İkisi arasındaki fark, yanlış sayıyı yanlış biçimden ayırır.

**Belirsiz sorular.** 10 SQL sorusunda birden fazla makul yorum var. Bunlarda kabul edilen her yorumun ayrı bir SQL'i var. Sayı doğru olsa bile cevap varsayım belirtmiyorsa soru geçmiyor (`silent_guess`).

**İkinci veritabanı.** Gizli testte başka veri olacağı için aynı şemayla ikinci bir veritabanı üretildi (`eval/make_variant_db.py`). Şirketin verisinde bulunmayan durumları içeriyor: aynı satıra birden fazla iade, üç seviyeli kategori ağacı, farklı şehir yazımları, yıl sınırında siparişler, ürün açıklamasına gizlenmiş bir talimat. Bazı yanlış sorgular şirketin verisinde doğru sonuç veriyor, burada vermiyor. İadeleri doğrudan join etmek bunlardan biri.

**Sızıntı kontrolü.** Prompt'taki örnek sorular bu setten ayrı. Bir test, birbirine fazla benzeyen soru görürse hata veriyor.

## 3. Sonuçlar

| Kırılım | `dev-final` | `variant-final` |
|---|---|---|
| Kolay | 5/5 | 5/5 |
| Orta | 9/9 | 9/9 |
| Zor | 13/14 | 14/14 |
| Davranış | 12/12 | 12/12 |
| Benzer kalıbı prompt'taki örneklerde olan SQL soruları | 17/18 | 18/18 |
| Benzer kalıbı örneklerde olmayan SQL soruları | 10/10 | 10/10 |

Tuzak etiketlerinde eksik puan yalnızca `dev-final`'da ve hepsi aynı sorudan geliyor: saat dilimi 11/12, belirsizlik 10/11, net ciro 1/2, satır çoğalması 2/3. Diğer 16 etiket iki koşuda da tam. Bütün etiketler koşuların `summary.md` dosyalarında.

| Soru başına | `dev-final` | `variant-final` |
|---|---|---|
| Toplam süre, medyan / 95. yüzdelik | 8,0 sn / 9,5 sn | 8,0 sn / 21,9 sn |
| Bunun model süresi, medyan / 95. yüzdelik | 1,7 sn / 2,7 sn | 1,7 sn / 3,0 sn |
| Token, girdi / çıktı | 7.693 / 288 | 7.631 / 320 |
| Ücretli katmanda tahmini maliyet | 0,0030 USD | 0,0031 USD |

Sürenin çoğu bekleme: ücretsiz katmanın dakika sınırını aşmamak için iki çağrı arasında en az 4 saniye bırakıyorum. `variant-final`'da Gemini bazı çağrılarda geçici hata döndürdü, yeniden denemeler sonuç verdi ama süreyi uzattı. Bir soru, model geç yanıt verdiği için 80 saniye sürdü. Ücretsiz katmanda ödeme yapmadım, maliyet bir tahmin.

## 4. Başarısız örneklerin analizi

### Son koşularda geçemeyen soru

**"2025'te net ciro aydan aya nasıl değişti?"** (`dev-final`, E14, kategori: belirsizlik politikası). On iki ayın sayısı da doğru. Asistan iadeleri siparişin verildiği aydan düştü ama bunu söylemedi. İade tarihine göre düşseydi aylık sayılar değişirdi, yani kullanıcının bilmesi gereken bir seçim. Bu kural prompt'ta yazıyor ve aynı soru altı tam koşunun beşinde varsayımla cevaplandı. Son koşudan sonra prompt'u değiştirmedim; değiştirseydim bu rapordaki sayılar teslim ettiğim sisteme ait olmazdı.

### Geliştirme sırasında geçemeyenler

| Soru | Koşu | Kategori | Neden | Durum |
|---|---|---|---|---|
| E16 "Kerem Yılmaz kaç sipariş verdi?" | `variant-01` | belirsizlik politikası | Aynı adı taşıyan herkesi tek sayıda topladı. Böyle bir müşteri yokken "0 sipariş" dedi | Düzeldi, 5. bölüm |
| E12 "İade tutarı en yüksek 5 müşterimiz kim?" | `variant-06-full` | belirsizlik politikası | Hesabını silen müşterileri doğru biçimde dışarıda bıraktı ama söylemedi | Düzeldi, 5. bölüm |

Tam koşularda sayısı yanlış olan tek cevap E16. İş kuralı, saat dilimi, satır çoğalması, kategori ağacı ya da şehir yazımı yüzünden geçemeyen soru bu koşularda olmadı.

### Skorun görmediği sorunlar

Bunlar, koşulardan sonra cevaplar ve sorgular Claude Code ile tek tek okunurken ortaya çıktı. Hepsi skorda "doğru" görünüyor.

- **Söylenmeyen yıl.** "Ocak ayında kaç sipariş verildi?" sorusunda `dev-final` 2025'i esas aldığını söylemedi. Puanlama yalnızca bir varsayım olup olmadığına bakıyor, cevapta başka bir varsayım vardı. 6. bölümdeki deneyler dışında Ocak ve Mart soruları toplam 18 kez soruldu, yıl 2 kez eksik kaldı.
- **Şansa doğru sorgu.** `dev-final`'da aylık ciro sorgusu (V6) yıl filtresini yazmadı. Şirketin verisindeki bütün siparişler 2025'ten olduğu için sonuç doğru. Aynı sorguyu ikinci veritabanında çalıştırınca 12 yerine 13 ay geldi. `variant-final`'da model filtreyi kendisi yazdı.
- **Gereksiz varsayım.** İki son koşuda 6 cevap, iptal edilen siparişlerin ciroya katılmadığını varsayım gibi yazıyor. Bu bir şirket kuralı; söylenen doğru ama cevabı uzatıyor.
- **Görüntü.** `variant-final`'da bir şehir "İZMİR" diye büyük harfle göründü, çünkü etiketi veritabanındaki yazımlardan birinden alıyorum.

## 5. İyileştirme döngüleri

Her adımdan sonra iki veritabanında da ölçüm yapıldı. Hiçbir değişikliğin geri alınması gerekmedi.

| Değişiklik | Hipotez | Önce | Sonra | Koşular |
|---|---|---|---|---|
| "Sayım tek satırdır" kuralına adı geçen müşteri istisnası | E16'da iki kural çelişiyor | 0/4 | 5/6 | `*-02-before`, `*-03-names` |
| Örneklere adı geçen bir müşteri sorusu | Kural tek başına yetmedi, model kalıbı görmeli | 5/6 | 6/6 | `*-04-example` |
| Yıl söylenmeyen ayda yılı sorguya da yazma kuralı | `dev-01`'de sorgu yılı filtrelemedi, sayı şansa doğruydu | 1 hata | 4/4 (Mart şirketin, Ocak ikinci veritabanında) | `*-05-year` |
| Hesabını silenler çıkarıldığında tek, sabit bir cümle | Prompt'taki örnekler tutarsızdı: dördünden ikisi bunu söylüyordu | E12'de 5 cevabın 2'sinde eksik | 12/12 | `*-08-deleted` |
| Cevap metninde "değişti" yerine "arttı" ya da "azaldı"; aynı adlı müşterileri numarayla ayırma | Prompt ikisini de istemiyordu | Yön 0/4 | Yön 8/8 | `*-09-answer` |

Üçüncü değişikliğin işe yaradığı kanıtlanamadı. Hata yalnızca bir kez görülmüştü ve eski metinle sorulan sonraki beş cevapta da çıkmadı. Kuralı yine de tuttum, çünkü sorgunun ne yapması gerektiğini açıkça söylüyor.

## 6. Deneyler

İki deney de `variant-final` ile aynı gün, aynı prompt'la ve ikinci veritabanında yapıldı. Her yapılandırma bir kez çalıştırıldı.

**Daha güçlü model SQL'i daha iyi yazıyor mu?** 14 zor soru `gemini-helium` ile planlandı (`variant-helium`). Günlük kotası 11 sorudan sonra bitti, karşılaştırma bu 11 soru üzerinden.

| Aynı 11 zor soru | Doğru | Model süresi, medyan | Tahmini maliyet, soru başına |
|---|---|---|---|
| `gemini-helium` | 11/11 | 43,8 sn | 0,0160 USD |
| `gemini-3.5-flash-lite` | 11/11 | 2,2 sn | 0,0036 USD |

Bu sorularda doğruluk farkı çıkmadı. Varsayılan model `gemini-3.5-flash-lite`, çünkü `gemini-helium` günde 20 ücretsiz istekle bir soru setini bitiremiyor. Bedeli: 11 soru, daha zor sorularda bir fark olup olmadığını göstermeye yetmez.

**Prompt'taki örnekler işe yarıyor mu?** 28 SQL sorusu üç ayarla soruldu.

| Prompt'taki örnekler | Doğru | Girdi token, soru başına | Koşu |
|---|---|---|---|
| 13 örneğin tamamı (varsayılan) | 28/28 | 7.801 | `variant-final` |
| Soruya en çok benzeyen 4 örnek | 28/28 | 5.882 | `variant-fewshot-4` |
| Örnek yok | 25/28 | 5.052 | `variant-fewshot-none` |

Bu koşuda örnekler işe yaradı. Örnek olmayınca üç soru geçemedi. Birinde bir iş kuralı bozuldu: hesabını silen müşterilerin geçmiş siparişleri şehir cirosundan çıkarıldı (E13). Diğer ikisi belirsizlikle ilgili: aynı adlı müşteriler (E16) ve söylenmeyen iade ayı (E14). Üç kural da prompt'ta yazıyordu; bu sorularda kuralı yazmak yetmedi, örneğini göstermek gerekti. Dört örnek seçmek girdiyi %25 azalttı ve bu koşuda doğruluğu düşürmedi. Yine de varsayılanı değiştirmedim, çünkü davranış soruları ve şirketin veritabanı dört örnekle ölçülmedi, ücretsiz katmanda token tasarrufu da bir şey kazandırmıyor.

## 7. Sıradaki adımlar

1. **Varsayımı koda taşımak.** Son hata da, söylenmeyen yıl da modelin bir cümleyi unutmasından kaynaklanıyor. Program sorguya bakıp "2025 yılı esas alınmıştır" gibi cümleleri kendisi ekleyebilir. Hesabını silenler için sabit cümle kullanmak 12/12 sonuç verdi, aynı yolu denerdim.
2. **Doğru varsayımı puanlamak.** Şu an herhangi bir varsayım yetiyor. Her belirsiz soruya, cevapta geçmesi gereken bilgiyi eklerdim.
3. **Artış ve azalışı kontrol etmek.** Program cevaptaki sayıyı sonuçla karşılaştırıyor ama işaretine bakmıyor. "5,95 arttı" ile "5,95 azaldı" bu kontrolden aynı şekilde geçer.
4. **Cümleyi de puanlamak.** Skor satırlara bakıyor, cümleler koşulardan sonra ayrıca okundu. Soru seti büyürse bunu puanlamanın bir adımı yapar, ikinci bir modele verip örneklerle denetlerdim.
5. **Soru setini büyütmek.** Yeni soruları ve doğru SQL'leri başka biri yazmalı.
6. **Yapılmayan deneyler.** Aynı ayarlarla tekrar koşusu, yüksek thinking level ve dört örnekle tam koşu. İlki en önemlisi, çünkü oynama payını verir.

## 8. Sınırlılıklar

- **Küçük örneklem.** 28 SQL sorusunda tek soru sonucu 3,6 puan oynatıyor. İki veritabanı arasındaki fark bir sorudan ibaret; "ikincisinde daha iyi" diye okunmamalı.
- **Tekrarlanabilirlik.** Bu modellerde temperature ayarı etkisiz, aynı soru farklı SQL üretebiliyor. Aynı ayarlarla iki tam koşu yapılmadı, bu yüzden oynama payı bilinmiyor.
- **Tek bakış açısı.** Sorular, doğru SQL'ler, prompt ve ikinci veritabanı aynı elden çıktı. Hazırlarken akla gelmeyen bir tuzak hiçbirinde yok.
- **Düzeltmeler aynı sette ölçüldü.** 5. bölümdeki değişiklikler bu soruların hatalarına bakılarak yapıldı. Gizli testte skorun buradakinden düşük çıkmasını beklerim.
- **Baz koşu tek modele ait değil.** `dev-01`'de ilk 7 sorunun SQL'ini `gemini-helium` yazdı, günlük kotası bitince kalanını `gemini-3.5-flash-lite` tamamladı. Sonraki bütün tam koşularda tek model var.
