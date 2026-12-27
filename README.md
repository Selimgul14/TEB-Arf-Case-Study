# Kuzey Market Veri Asistanı

SQL bilmeyen çalışanların Türkçe sorularını SQLite sorgusuna çeviren, sorguyu yalnızca okuma yetkisiyle çalıştıran ve sonucu Türkçe cümleyle anlatan bir asistan. Soru birden fazla anlama geliyorsa hangi yorumu seçtiğini cevapta söyler.

`dev-final` koşusundan gerçek bir çıktı:

```json
{
  "id": "E04",
  "question": "Mart ayında kaç sipariş verildi?",
  "sql": "SELECT COUNT(*) AS siparis_sayisi FROM orders o WHERE strftime('%Y-%m', o.order_ts, '+3 hours') = '2025-03'",
  "rows": [[199]],
  "answer": "Mart ayında 199 sipariş verildi. Varsayım: Sipariş sayılarına iptal edilen siparişler dahildir. Varsayım: Mart ayı olarak 2025 yılı esas alınmıştır."
}
```

Diğer belgeler: [değerlendirme raporu](docs/degerlendirme-raporu.md), [tasarım notu](docs/tasarim-notu.md), [mimari ve kararların tamamı](docs/architecture.md) (İngilizce).

## Kurulum

Python 3.11 veya üstü gerekir. 3.12, 3.13 ve 3.14 ile denendi.

1. Repoyu indirin.

   ```
   git clone https://github.com/Selimgul14/TEB-Arf-Case-Study.git
   cd TEB-Arf-Case-Study
   ```

2. Sanal ortam oluşturup etkinleştirin.

   Windows PowerShell:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   PowerShell betik çalıştırmaya izin vermiyorsa önce `Set-ExecutionPolicy -Scope Process RemoteSigned` yazın; yalnızca o pencereyi etkiler.

   macOS / Linux:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Bağımlılıkları kurun.

   ```
   python -m pip install -r requirements.txt
   ```

4. [Google AI Studio](https://aistudio.google.com/apikey)'dan ücretsiz bir Gemini API anahtarı alın ve ortam değişkeni olarak tanımlayın.

   ```powershell
   $env:GEMINI_API_KEY = "anahtarınız"
   ```

   ```bash
   export GEMINI_API_KEY="anahtarınız"
   ```

   Kalıcı olması için `.env.example` dosyasını `.env` adıyla kopyalayıp anahtarı içine yazabilirsiniz. `.env` git'e girmez.

5. Anahtarın çalıştığını deneyin.

   ```
   python -m nl2sql.llm "Merhaba"
   ```

## Çalıştırma

```
# tek soru
python ask.py --db ecommerce_dev.db --question "Mart ayında kaç sipariş verildi?"

# toplu
python ask.py --db ecommerce_dev.db --batch questions.json --out results.json
```

`questions.json`, içinde `id` ve `question` olan nesnelerin listesidir. Elinizde yoksa repodaki `sample_questions.json` ile deneyebilirsiniz. `results.json` her soru için `id`, `question`, `sql`, `rows` ve `answer` içerir. Sorgu çalışmadıysa `rows` `null` olur. Asistan soruyu reddettiyse ya da netleştirici soru sorduysa `sql` de `null` olur. Dosya her sorudan sonra yazılır, yani yarıda kesilen bir koşunun cevapları kaybolmaz.

**Web arayüzü**

```
python web.py --db ecommerce_dev.db
```

Tarayıcıda `http://127.0.0.1:8000` adresini açın, durdurmak için Ctrl+C'ye basın. Sayfa yalnızca bu bilgisayardan açılır.

![Web arayüzü](docs/web-arayuzu.png)

**Diğer seçenekler**

| Komut | Ne yapar |
|---|---|
| `python ask.py --db ecommerce_dev.db --chat` | Terminalde soru-cevap |
| `--question "..." --json` | Tek sorunun sonucunu JSON olarak yazdırır |
| `--trace iz.jsonl` | Süre, token, maliyet ve deneme bilgisini ayrı bir dosyaya yazar |
| `python -m pytest` | Testler. API anahtarı istemez, kota harcamaz |

**Değerlendirmeyi tekrarlamak**

```
python -m eval.make_variant_db --out eval/variant.db --seed 7
python -m eval.run_eval --db eval/variant.db --check-gold
python -m eval.run_eval --db eval/variant.db --name deneme
```

İlk ikisi ücretsizdir. Üçüncüsü 40 soruyu modele sorar, yaklaşık 70 çağrı harcar ve sonucu `eval/runs/deneme/` altına yazar.

## Gizli test için model

**`gemini-3.5-flash-lite`** kullanın. SQL'i de cevabı da bu model yazar ve varsayılan ayar budur; API anahtarından başka bir şey tanımlamanız gerekmez. Açıkça yazmak isterseniz:

```
NL2SQL_MODEL=gemini-3.5-flash-lite
NL2SQL_ANSWER_MODEL=gemini-3.5-flash-lite
```

- **Süre.** Soru başına yaklaşık 8 saniye (`dev-final`, medyan). Çoğu bekleme: ücretsiz katmanın dakika sınırını aşmamak için iki çağrı arasında en az 4 saniye bırakıyorum. Gemini geçici hata verdiğinde program bekleyip yeniden dener; `variant-final`'da bir soru bu yüzden 80 saniye sürdü.
- **Kota.** Bir soru yaklaşık 2 çağrı harcar. Google ücretsiz günlük sınırı yayımlamıyor. 25 Aralık'taki koşularda bu modele 340'a yakın çağrı yapıldı ve sınıra ulaşılmadı. Güncel sınırınız [AI Studio](https://aistudio.google.com/rate-limit)'da görünür.
- **Kota biterse.** Program çökmez. Kalan sorular "Dil modeline şu anda ulaşılamıyor" cevabını alır, yazılmış cevaplar durur.
- **Tekrarlanabilirlik.** Bu modeller temperature ayarını dikkate almıyor. Aynı soru iki koşuda farklı SQL ya da farklı cümle üretebilir.
- **Ücretli anahtarla** beklemeyi kapatabilirsiniz: `NL2SQL_MIN_CALL_INTERVAL_S=0`.

Bütün ayarlar açıklamalarıyla `.env.example` dosyasında.

## Mimari

```mermaid
flowchart TD
    Q[Türkçe soru] --> P["1. Planla (LLM)"]
    P -->|belirsiz| C[Netleştirici soru]
    P -->|ret| R[Türkçe ret cevabı]
    P -->|SQL| G[2. Statik kontrol]
    G -->|yazma isteği| R
    G -->|uygun| X["3. Çalıştır (read-only)"]
    X -->|motor yazmayı engelledi| R
    X -->|SQL hatası| F["4. Onar (LLM, en fazla 2 kez)"]
    F --> G
    X -->|satırlar| S[5. E-postaları gizle, sayıları biçimlendir]
    S --> A["6. Cevapla (LLM), sayıyı denetle"]
    A --> O[Cümle ve varsayımlar]
```

1. **Planla.** Model şemayı, iş kurallarını ve örnekleri görür; JSON olarak bir eylem (`answer`, `clarify`, `refuse`), SQL ve varsayımlar döndürür.
2. **Kontrol et.** Tek bir `SELECT` dışındaki her şey elenir.
3. **Çalıştır.** Bağlantı yazamaz, e-posta kolonunu okuyamaz, 5 saniyede durur, en fazla 500 satır döndürür.
4. **Onar.** Sorgu hata verirse hata mesajıyla modele geri gider, en fazla iki kez.
5. **Temizle.** Sonuçta kalan e-posta adresleri gizlenir, sayılar Türkçe yazıma çevrilir.
6. **Cevapla.** Model cümleyi yazar. Varsayımları cümleye program ekler. Sonuç tek bir sayıysa program o sayının cümlede geçtiğini denetler, geçmiyorsa hazır bir kalıp kullanır.

| Dosya | Görevi |
|---|---|
| `ask.py`, `web.py` | Komut satırı ve web arayüzü. İkisi de aynı `Assistant` sınıfını kullanır |
| `nl2sql/pipeline.py` | Yukarıdaki adımlar, sırasıyla. Koda buradan başlayın |
| `nl2sql/guard.py`, `executor.py`, `pii.py` | Statik kontrol, güvenli çalıştırma, e-posta gizleme |
| `nl2sql/schema.py` | Şemayı ve değerleri (durumlar, kuponlar, kategoriler, şehir yazımları, tarih aralığı) çalışma anında veritabanından okur |
| `nl2sql/prompts.py`, `fewshot.py` | Prompt'lar ve örnek soru-SQL çiftleri |
| `nl2sql/llm.py` | Gemini istemcisi: bekleme, yeniden deneme, token sayımı |
| `eval/` | Soru seti, puanlama, ikinci veritabanını üreten kod, koşu çıktıları |

## Güvenlik

Salt okuma ve e-posta kuralları prompt'a emanet değil. Modelin yazdığı SQL'e güvenilmez girdi gibi davranıyorum.

| Katman | Neyi durdurur |
|---|---|
| Prompt | İsteklerin çoğunu, daha SQL yazılmadan. Tek başına güvence saymıyorum |
| Statik kontrol | `SELECT` olmayan metni, kullanıcıya anlaşılır bir nedenle |
| `mode=ro` ve `query_only` | Veritabanı dosyasına yazmayı |
| SQLite authorizer | Okuma dışındaki her işlemi ve `customers.email` kolonunun okunmasını |
| JOIN kontrolü | Authorizer'ın görmediği bir yolu: e-posta kolonunu adıyla eşleştiren JOIN'ler (`USING (email)`, `NATURAL JOIN`) |
| Süre, satır ve hücre sınırı | Uzun sorguları ve çok büyük sonuçları |
| E-posta deseni | Ürün açıklaması gibi serbest metinde kalmış adresleri |

Asıl sınır authorizer, çünkü kararı SQLite'ın kendi ayrıştırıcısı veriyor. Metne bakan bir filtre, bir ifadenin ne anlama geldiği konusunda veritabanıyla ters düşebilir. JOIN açığı testler sırasında ortaya çıktı: `customers a FULL JOIN customers b USING (email)` sorgusu authorizer'a rağmen gerçek adres döndürüyordu.

Web sayfası yalnızca `127.0.0.1` üzerinde çalışır, soru kabul eder ama SQL kabul etmez. Veritabanından gelen metin sayfaya HTML olarak girmez ve başka sitelerden gelen istekler reddedilir.

```
python -m pytest tests/test_guard.py tests/test_executor.py tests/test_pii.py -q
```

## Tasarım kararları

| Karar | Neden | Bedeli |
|---|---|---|
| Soru başına iki LLM çağrısı | SQL, iki çağrının arasında denetlenip çalıştırılıyor; cümle gerçek satırlara bakarak yazılıyor | İki kat kota |
| Üç eylemli JSON plan | Netleştirme ve ret, programın test edebildiği ayrı yollar oluyor | Modelin şemaya uyması gerek; uymayan yanıt hata sayılır |
| Belirsizlikte önce varsayım, son çare soru | Toplu testte cevap verecek kimse yok; netleştirici soru cevabı kaybettirir | Kullanıcının kastetmediği bir yorum seçilebilir, bu yüzden varsayım cevapta yazıyor |
| Standart SQLite sorgusu, özel fonksiyon yok | `results.json`'daki her sorgu herhangi bir SQLite'ta çalışır | Şehir adlarını temizleyen ifade 12 iç içe `replace` |
| Değerler çalışma anında okunuyor | Gizli veritabanında kategori, şehir ve kuponlar farklı | Açılışta birkaç ek sorgu |
| Tek model, `gemini-3.5-flash-lite` | Daha güçlü `gemini-helium` günde 20 ücretsiz istek veriyor, bir soru setine yetmiyor | Daha zor sorularda fark olabilir; 11 zor soruluk deneyde fark çıkmadı |
| Şemanın tamamı her prompt'ta | Altı tablo prompt'un küçük bir bölümü; eleme gerekli bir tabloyu düşürebilir | 200 tabloda işe yaramaz, çözümü tasarım notunda |
| Framework yok, web sayfasında da | Akışın her adımı okunabilir Python; kurulum üç paket | Yeniden deneme ve JSON işleri hazır gelmiyor, kodu bu repoda |

## Varsayımlar

Brief'in açık bıraktığı yerlerde bunları seçtim. Sonucu etkileyenleri asistan cevapta da söyler.

| Konu | Varsayım |
|---|---|
| "Kaç sipariş verildi" | İptal edilenler dahil bütün siparişler |
| Yılı söylenmeyen ay | Verinin kapsadığı yıl. Birden fazla yıl varsa en çok siparişin olduğu yıl |
| "Geçen ay", "son 30 gün" | Bugüne göre değil, veritabanındaki son sipariş tarihine göre |
| "En çok satan" | Satılan adede göre |
| "En iyi müşteri" | Ciroya göre |
| "Kategori" | Ana kategori, alt kategoriler dahil. "Alt kategori" denirse ürünün kendi kategorisi |
| Bir dönemin net cirosu | İadeler, ait oldukları siparişin tarihine göre düşülür |
| Müşteri listeleri ve sıralamaları | Hesabını silenler hariç. Geçmiş siparişleri ciroda kalır |
| "İade oranı" | İade edilen sipariş satırları / iptal edilmeyen siparişlerin satırları |
| Aynı adı taşıyan müşteriler | Birleştirilmez, müşteri numarasıyla ayrı ayrı gösterilir |
| `signup_date`, `return_date` | Saat içermediği için Türkiye tarihi kabul edilir; UTC kayması yalnızca `order_ts`'e uygulanır |
| Sınırlar | En fazla 500 satır, sorgu başına 5 saniye |

## Değerlendirme özeti

40 soru iki veritabanında soruldu: şirketin verdiği ve gizli testi taklit etmek için üretilen, bilerek zorlaştırılmış ikinci bir veritabanı.

| | `dev-final` | `variant-final` |
|---|---|---|
| SQL soruları | 27/28 (%96,4) | 28/28 (%100) |
| Davranış soruları | 12/12 | 12/12 |
| Süre, medyan | 8,0 sn | 8,0 sn |
| Ücretli katmanda tahmini maliyet, soru başına | 0,0030 USD | 0,0031 USD |

En öğretici hata "Kerem Yılmaz kaç sipariş verdi?" sorusuydu. İlk koşularda şirketin verisinde doğru cevap geldi, ikinci veritabanında ise asistan bu adı taşıyan herkesi tek sayıda topladı. Kuralı yazmak yetmedi, prompt'a benzer bir örnek ekleyince düzeldi.

Yöntem, hata analizi ve deneyler [değerlendirme raporunda](docs/degerlendirme-raporu.md).

## Bonus maddeler

| Madde | Durum | Kanıt |
|---|---|---|
| Yalnızca ilgili tabloların şeması | Yapılmadı | Altı tabloda kazancı küçük, gerekli tabloyu düşürme riski var. 200 tablo için nasıl yapacağım tasarım notunda |
| Soruya benzer örnek seçimi | Yapıldı, varsayılan olarak kapalı | `NL2SQL_FEWSHOT_K=4`. İkinci veritabanında dört örnekle 28/28, bütün örneklerle 28/28, örneksiz 25/28 (raporun deneyler bölümü) |
| Soru başına süre ve maliyet | Yapıldı | `--trace`, web sayfasında her cevabın altı, koşuların `summary.md` dosyaları |
| Web arayüzü ya da sohbet | İkisi de yapıldı | `web.py`, `ask.py --chat` |
| Testler, özellikle güvenlik | Yapıldı | 781 test; 151'i güvenlik katmanı için |

## Bilinen eksikler

**Cevaplar**

- Asistan bazen yaptığı varsayımı söylemeyi unutuyor. Son koşularda 56 SQL cevabından birinde iade tarihini, birinde de yılı söylemedi.
- Program yalnızca tek sayılık sonuçlarda cümledeki sayıyı denetliyor. Listedeki yanlış bir sayıyı ya da "arttı" yerine "azaldı" denmesini fark etmez.
- Şehir adlarında büyük-küçük harf, Türkçe karakter ve boşluk farkları gideriliyor, yazım hatası giderilmiyor: "Istanbull" eşleşmez. Müşteri ve ürün adları veritabanındaki gibi yazılmalı.
- Önceki sorular hatırlanmıyor. Yalnızca netleştirici bir sorunun yanıtı önceki soruyla birlikte değerlendirilir, o da bir tur.
- Cevap bir listeyse "Varsayım: ..." cümlesi yeni satıra geçmiyor, listenin son satırına ekleniyor.

**Güvenlik ve gizlilik**

- Ücretsiz katmanda Google prompt'ları inceleyebilir. E-posta adresleri modele gitmez ama sonuç satırlarındaki müşteri adları gider. Buradaki veri kurgusal; gerçek veride bunu yapmazdım.
- SQLite'ın hazır fonksiyonlarından yalnızca `load_extension` yasak, izin listesi yok.
- Süre sınırı sorgunun adımları arasında kontrol ediliyor. Çok büyük metin üzerinde çalışan tek bir fonksiyon sınırı aşabilir.
- Web sayfası tek kişi ve tek bilgisayar için: giriş, HTTPS ve eşzamanlı soru yok.

**Ölçüm**

- Soru seti küçük; sorular, doğru SQL'ler ve prompt aynı elden çıktı. Aynı ayarlarla iki tam koşu yapılmadı, bu yüzden oynama payı bilinmiyor.
- Python 3.11 ile macOS ve Linux kurulum adımları denenmedi. Web sayfası yalnızca Chromium tabanlı bir tarayıcıda denendi; JavaScript'i için otomatik tarayıcı testi yok.

## Yapay zekâ araçlarının kullanımı

Bu projede Claude Code kullandım. İşi iş paketlerine bölerek ilerledim; kodu, testleri ve belgeleri benim yönlendirmemle Claude Code yazdı, koşuları da o çalıştırdı. Paketler, notlar ve kararların gerekçeleri `docs/work-packages/` ve `docs/architecture.md` içinde duruyor.

## Repo yapısı

```
ask.py                  komut satırı
web.py, web_static/     web arayüzü
nl2sql/                 asistanın kendisi
eval/                   soru seti, puanlama, koşu çıktıları (eval/runs/)
tests/                  testler
docs/                   rapor, tasarım notu, mimari, iş paketleri
ecommerce_dev.db        şirketin verdiği veritabanı
sample_questions.json   şirketin verdiği 7 örnek soru
```
