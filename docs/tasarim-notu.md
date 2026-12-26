# Tasarım notu: 200 tablo, kişisel veri ve Oracle

Bugünkü sistemi altı tabloya, kurgusal veriye ve SQLite'a göre tasarladım. Taşınınca iki dayanağım kalkar: güvenlik sınırını çizen SQLite authorizer'ı ve tamamı prompt'a sığan şema.

## Güvenlik ve kişisel veri

Bugün yazmayı read-only bağlantı ve authorizer, e-posta kolonunun okunmasını authorizer ve JOIN'lere bakan bir metin kontrolü engelliyor. Oracle'da bu sınırı veritabanı yetkisine taşırım: asistan, yalnızca hazırlanmış view'larda `READ` yetkisi olan hesaplarla bağlanır. `SELECT` yetkisi vermem, çünkü kilitlemeye de izin verir. Çağırabileceği fonksiyonları da kısıtlarım, çünkü Oracle'da bir sorgu, autonomous transaction kullanan bir fonksiyon üzerinden yazabilir. Bedeli, her yeni ihtiyacın view ve yetki talebi beklemesi.

Hassas kolonları view'a hiç koymam. Data Redaction ile maskelemek kolay görünüyor, ama Oracle bu özelliğin serbest SQL çalıştıran kullanıcıya karşı koruma amaçlamadığını yazıyor; asistan da serbest SQL çalıştırıyor. Karşılığında o kolonlara dayanan meşru sorular da cevapsız kalır.

Sonuç satırları, cümleyi yazan LLM'e gidiyor. Gemini'nin ücretsiz katmanı kişisel veri gönderilmemesini istiyor, KVKK da yurt dışına aktarımı koşula bağlıyor. Sözleşmeli bir sağlayıcıya geçer, adları çağrıdan önce yer tutucuyla değiştirip sonra geri koyarım. Bu adım, soruda veya serbest metinde geçen adı kaçırabilir. Şirket içi model veriyi dışarı çıkarmaz, ama donanım ister ve SQL kalitesi düşebilir.

## Yetkilendirme

Bugün soran herkes aynı veriyi görüyor. Çalışanın kendi hesabıyla bağlanmayı (proxy authentication) düşündüm, ama o hesaba doğrudan verilmiş yazma yetkileri de oturuma taşınır. Bunun yerine her iş rolüne ayrı okuma hesabı açar, çalışanın kimliğini `CLIENT_IDENTIFIER` ile iletirim. Veritabanındaki satır düzeyi erişim politikası satırları bu kimliğe göre süzer, denetim kaydı soranı gösterir; modele de yalnızca o rolün view'ları anlatılır. Bedeli, kimliği artık bizim kodumuzun beyan etmesi; kimlik boşsa politika hiç satır döndürmemeli.

## Şema büyüklüğü

Bugün altı tablonun tamamını prompt'a koyuyorum, çünkü eleme gerekli bir tabloyu düşürebilir. 200 tabloda ise her soru gereksiz token harcar ve ilgisiz tabloların doğruluğu düşürmesini beklerim. Önce tablo açıklamalarında arama yapar, en ilgili birkaç tabloyu ve aralarındaki bağlantı tablolarını seçerim. Aramanın kaçırdığı tablo hata vermez, inandırıcı ama yanlış bir cevap üretir; bu yüzden tablo seçimini ayrıca ölçerim.

İş kuralları da view'lara iner. Ciro tanımı ve modelin bugün harfi harfine kopyaladığı şehir temizleme ifadesi orada bir kez yazılır. Bedeli, bu tanımlara sahip çıkacak bir ekip.

## SQL lehçesi

`strftime` gibi Oracle'da olmayan fonksiyonlar hata verir, onarım döngüsü de hatayı modele gönderir. Asıl risk sessiz farklar. Oracle boş metni NULL sayar; `coupon_code <> ''` koşulu hata vermeden sıfır satır döndürür. `ROWNUM` sınırı `ORDER BY` ile aynı düzeydeyse satırlar sıralanmadan kesilir ve "ilk 5" yanlış çıkabilir. Few-shot örneklerini yeniden yazar, eval setindeki gold SQL'leri Oracle'da tek tek doğrularım. Yavaş iş, ama atlarsam ölçümüm de yanlış olur.

## Maliyet

Tablo seçimi prompt'u küçültür, cümleyi yine ucuz model yazar. Sık sorulara cache eklerim; yetkiye göre ayrılacağı için isabet oranı düşer.

Beş saniyelik progress handler'ın yerini Resource Manager'ın süre sınırı alır; Standard Edition 2'de bu özellik yok. Sorguyu baştan, tahmini süresine bakıp reddetmek cazip, ama Oracle bu tahminde ±10 dakikadan iyi doğruluk beklenmemesini söylüyor. Bunu yalnızca çok büyük sorgulara karşı kullanırım. Sorgular raporlama kopyasında çalışır; bedeli biraz eski veri ve muhtemelen ek lisans.

En büyük kalemin insan emeği olmasını beklerim: view'ların, açıklamaların ve eval setinin bir sahibi olmalı.

## Değişmeyen

Planla, denetle, çalıştır, onar, cevapla akışı aynı kalır; emin olamadığım sorguyu çalıştırmamak, varsayımı cevapta söylemek ve her değişikliği eval setinde ölçmek de. İşe okuma hesapları ve denetim kaydıyla başlarım, çünkü diğer hataların zararını onlar sınırlar.
