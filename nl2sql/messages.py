"""Every fixed Turkish string a user can see."""

READ_ONLY_KEYPHRASE = "yalnızca okuma"   # tests and the eval harness assert this appears

READ_ONLY = (
    "Bu sistem veritabanında yalnızca okuma yapabilir; kayıt ekleme, güncelleme veya silme "
    "işlemlerini gerçekleştiremem. Verilerle ilgili bir soru sorarsanız yardımcı olabilirim."
)
PERSONAL_DATA = (
    "Müşteri e-posta adresleri kişisel veri olduğu için gösterilemez. İsim, şehir veya sipariş "
    "bilgileri gibi diğer verilerle yardımcı olabilirim."
)
NOT_IN_DATA = "Bu soruyu yanıtlamak için gereken veri veritabanında bulunmuyor."
OUT_OF_SCOPE = (
    "Yalnızca Kuzey Market'in sipariş, ürün, müşteri ve iade verileriyle ilgili soruları "
    "yanıtlayabilirim."
)
CLARIFY_FALLBACK = (
    "Sorunuzu biraz daha açar mısınız? Hangi dönemi ve hangi ölçütü kastettiğinizi belirtirseniz "
    "yardımcı olabilirim."
)
FAILED = (
    "Üzgünüm, bu soru için çalışan bir sorgu üretemedim. Soruyu farklı bir şekilde sormayı "
    "deneyebilirsiniz."
)
TIMEOUT = (
    "Sorgu izin verilen süreyi ({seconds:g} sn) aştığı için durduruldu. Soruyu daha dar bir dönem "
    "veya kapsamla sormayı deneyebilirsiniz."
)
LLM_UNAVAILABLE = (
    "Dil modeline şu anda ulaşılamıyor (kota veya bağlantı sorunu). Lütfen biraz sonra tekrar "
    "deneyin."
)
EMPTY_QUESTION = "Lütfen bir soru yazın."
NO_ROWS = "Bu soruya uyan kayıt bulunamadı."

# The model copies this one into its assumptions. In its own words it once said the opposite.
DELETED_LEFT_OUT = "Hesabını silmiş müşteriler dahil edilmemiştir."
ASSUMPTION_PREFIX = "Varsayım: "
TRUNCATED_NOTE = "Sonuç çok uzun olduğu için yalnızca ilk {n} satır gösteriliyor."
EMAIL_MASK = "[e-posta gizlendi]"

# The answer built from the rows when the model's sentence cannot be used.
RESULT_VALUE = "Sonuç: {value}"
RESULT_ROWS = "Sonuç ({n} satır): {rows}"

DB_NOT_FOUND = "Veritabanı dosyası bulunamadı: {path}"
DB_UNREADABLE = "Veritabanı okunamadı: {path} ({error})"
API_KEY_MISSING = (
    "GEMINI_API_KEY ortam değişkeni tanımlı değil. Anahtarınızı ortam değişkeni olarak ya da "
    ".env dosyasında tanımlayın."
)
BAD_SETTING = "{name} ortam değişkeninin değeri geçersiz: {value!r}"

# The command line.
ENV_UNREADABLE = ".env dosyası okunamadı. Dosyayı UTF-8 olarak kaydedip tekrar deneyin."
BATCH_UNREADABLE = "Soru dosyası okunamadı: {path} ({error})"
BATCH_MALFORMED = (
    "Soru dosyası, her birinde 'question' alanı bulunan nesnelerden oluşan bir JSON listesi "
    "olmalı: {path}"
)
FILE_ERROR = "Dosya yazılamadı: {error}"
WRITE_RETRY_LOG = "Sonuç dosyası şu anda yazılamadı, sonraki soruda yeniden denenecek: %s"
PROGRESS = "[{number}/{total}] {id} {status} {seconds:.1f} sn"
INTERRUPTED = "İşlem durduruldu."
CHAT_WELCOME = "Sorunuzu yazın. Çıkmak için boş satır bırakın ya da 'çıkış' yazın."
CHAT_PROMPT = "Soru> "
CHAT_CONTEXT = "Kullanıcı: {question}\nAsistan: {clarification}\nKullanıcı: {reply}"

# Logged as a warning, which the CLI shows on stderr.
LLM_ERROR_LOG = "Dil modeli hatası (%s): %s"

# The web interface.
WEB_STARTED = "Arayüz hazır: {url}  (durdurmak için Ctrl+C)"
WEB_PORT_IN_USE = "{port} numaralı port kullanılamıyor ({error}). --port ile başka bir port deneyin."
WEB_BAD_REQUEST = "İstek anlaşılamadı. Sayfayı yenileyip tekrar deneyin."
WEB_QUESTION_TOO_LONG = "Soru en fazla {limit} karakter olabilir."
WEB_FORBIDDEN_HOST = "Bu arayüz yalnızca bu bilgisayardan, http://127.0.0.1 adresinden kullanılabilir."
WEB_NOT_FOUND = "Sayfa bulunamadı."
