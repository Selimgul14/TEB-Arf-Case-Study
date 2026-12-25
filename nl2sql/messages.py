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

# Logged as a warning, which the CLI shows on stderr.
LLM_ERROR_LOG = "Dil modeli hatası (%s): %s"
