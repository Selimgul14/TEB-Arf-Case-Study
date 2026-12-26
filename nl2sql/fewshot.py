"""Example question-SQL pairs for the plan prompt, and their selection.

Each example teaches one pattern from docs/data-notes.md. The categories, cities and years in
them come from the dev database: they show the form of a good plan, and the prompt tells the
model to take the actual values from the database description.

No example repeats a question of the evaluation set, not even with another month or city.
Otherwise the evaluation would measure copying.
"""

from __future__ import annotations

from nl2sql import messages
from nl2sql.turkish import city_norm_sql, fold_tr
from nl2sql.types import Example

_CITY_KEY = city_norm_sql("c.city")


def _one_line(sql: str) -> str:
    """Collapse the layout: inside a JSON string every line break would be a noisy \\n."""
    return " ".join(sql.split())


EXAMPLES: list[Example] = [
    # A month without a year, in Türkiye time. Shipping fees summed from orders alone.
    Example(
        question="Haziran ayında teslim edilen siparişlerden ne kadar kargo ücreti aldık?",
        sql=_one_line("""
            SELECT ROUND(SUM(o.shipping_fee), 2) AS kargo_ucreti
            FROM orders o
            WHERE o.status = 'delivered'
              AND strftime('%Y-%m', o.order_ts, '+3 hours') = '2025-06'
        """),
        assumptions=(
            "Teslim tarihi kayıtlı olmadığı için Haziran 2025'te verilen siparişler esas "
            "alınmıştır.",
        ),
    ),
    # Net revenue: refunds summed per order line before the join, dated by their order.
    Example(
        question="Ağustos 2025'te net cirosu en yüksek alt kategori hangisi?",
        sql=_one_line("""
            WITH refunds AS (
              SELECT order_item_id, SUM(refund_amount) AS refunded
              FROM returns GROUP BY order_item_id
            )
            SELECT k.name AS alt_kategori,
              ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount
                - COALESCE(rf.refunded, 0)), 2) AS net_ciro
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id
            JOIN categories k ON k.category_id = p.category_id
            LEFT JOIN refunds rf ON rf.order_item_id = oi.order_item_id
            WHERE o.status <> 'cancelled'
              AND strftime('%Y-%m', o.order_ts, '+3 hours') = '2025-08'
            GROUP BY k.category_id, k.name
            ORDER BY net_ciro DESC, alt_kategori
            LIMIT 1
        """),
        assumptions=("İadeler, ait oldukları siparişin tarihine göre düşülmüştür.",),
    ),
    # City normalisation. signup_date is already a local date, so it is not shifted.
    Example(
        question="2025'te İzmir'den kaç yeni müşteri üye oldu?",
        sql=_one_line(f"""
            SELECT COUNT(*) AS yeni_musteri_sayisi
            FROM customers c
            WHERE c.is_deleted = 0
              AND strftime('%Y', c.signup_date) = '2025'
              AND {_CITY_KEY} = 'izmir'
        """),
        assumptions=(messages.DELETED_LEFT_OUT,),
    ),
    # Grouping by the normalised city, with one readable label per group and unknown cities out.
    Example(
        question="En çok müşterimiz olan 3 şehir hangisi?",
        sql=_one_line(f"""
            SELECT upper(substr(MAX(trim(c.city)), 1, 1)) || substr(MAX(trim(c.city)), 2) AS sehir,
              COUNT(*) AS musteri_sayisi
            FROM customers c
            WHERE c.is_deleted = 0 AND trim(c.city) <> ''
            GROUP BY {_CITY_KEY}
            ORDER BY musteri_sayisi DESC, sehir
            LIMIT 3
        """),
        assumptions=(
            "Şehri kayıtlı olmayan müşteriler dahil edilmemiştir.",
            messages.DELETED_LEFT_OUT,
        ),
    ),
    # One category with everything below it, and a top N with a tie-breaker.
    Example(
        question="Ev & Yaşam kategorisinde en çok ciro getiren 3 ürün hangileri?",
        sql=_one_line("""
            WITH RECURSIVE subtree(category_id) AS (
              SELECT category_id FROM categories WHERE name = 'Ev & Yaşam'
              UNION ALL
              SELECT k.category_id FROM categories k JOIN subtree s ON k.parent_id = s.category_id
            )
            SELECT p.name AS urun,
              ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS ciro
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id
            WHERE o.status <> 'cancelled'
              AND p.category_id IN (SELECT category_id FROM subtree)
            GROUP BY p.product_id, p.name
            ORDER BY ciro DESC, urun
            LIMIT 3
        """),
        assumptions=("Ev & Yaşam kategorisine alt kategorileri de dahil edilmiştir.",),
    ),
    # Every product rolled up to its top-level category.
    Example(
        question="Kategorilere göre toplam indirim tutarı nedir?",
        sql=_one_line("""
            WITH RECURSIVE tree(category_id, root_name) AS (
              SELECT category_id, name FROM categories WHERE parent_id IS NULL
              UNION ALL
              SELECT k.category_id, t.root_name
              FROM categories k JOIN tree t ON k.parent_id = t.category_id
            )
            SELECT t.root_name AS kategori, ROUND(SUM(oi.discount_amount), 2) AS toplam_indirim
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id
            JOIN tree t ON t.category_id = p.category_id
            WHERE o.status <> 'cancelled'
            GROUP BY t.root_name
            ORDER BY toplam_indirim DESC, kategori
        """),
        assumptions=(
            "Kategori olarak ana kategoriler esas alınmış, alt kategoriler bunlara dahil "
            "edilmiştir.",
            "İptal edilen siparişlerdeki indirimler dahil edilmemiştir.",
        ),
    ),
    # A percentage, with DISTINCT because a line can have several return rows.
    Example(
        question="Alt kategorilere göre iade oranı nedir?",
        sql=_one_line("""
            SELECT k.name AS alt_kategori,
              ROUND(100.0 * COUNT(DISTINCT r.order_item_id)
                / COUNT(DISTINCT oi.order_item_id), 2) AS iade_orani_yuzde
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id
            JOIN categories k ON k.category_id = p.category_id
            LEFT JOIN returns r ON r.order_item_id = oi.order_item_id
            WHERE o.status <> 'cancelled'
            GROUP BY k.category_id, k.name
            ORDER BY iade_orani_yuzde DESC, alt_kategori
        """),
        assumptions=(
            "İade oranı, iade edilen sipariş satırlarının iptal edilmeyen siparişlerdeki tüm "
            "satırlara oranıdır.",
        ),
    ),
    # Average basket: revenue over distinct orders. "No coupon" is NULL or an empty string.
    Example(
        question="Kuponlu ve kuponsuz siparişlerde ortalama sepet tutarı ne kadar?",
        sql=_one_line("""
            SELECT CASE WHEN o.coupon_code IS NOT NULL AND o.coupon_code <> ''
                THEN 'Kuponlu' ELSE 'Kuponsuz' END AS siparis_turu,
              ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount)
                / COUNT(DISTINCT o.order_id), 2) AS ortalama_sepet
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            WHERE o.status <> 'cancelled'
            GROUP BY siparis_turu
            ORDER BY siparis_turu
        """),
        assumptions=(
            "Ortalama sepet tutarı, cironun iptal edilmeyen sipariş sayısına bölünmesiyle "
            "hesaplanmıştır; kargo ücreti dahil değildir.",
        ),
    ),
    # Weekday in Türkiye time, Monday first. Order counts include cancelled orders.
    Example(
        question="Haftanın hangi günü kaç sipariş alıyoruz?",
        sql=_one_line("""
            SELECT CASE strftime('%w', o.order_ts, '+3 hours')
                WHEN '1' THEN 'Pazartesi' WHEN '2' THEN 'Salı' WHEN '3' THEN 'Çarşamba'
                WHEN '4' THEN 'Perşembe' WHEN '5' THEN 'Cuma' WHEN '6' THEN 'Cumartesi'
                ELSE 'Pazar' END AS gun,
              COUNT(*) AS siparis_sayisi
            FROM orders o
            GROUP BY strftime('%w', o.order_ts, '+3 hours')
            ORDER BY (strftime('%w', o.order_ts, '+3 hours') + 6) % 7
        """),
        assumptions=("Sipariş sayılarına iptal edilen siparişler dahildir.",),
    ),
    # Customers grouped by id, a quarter as a range of months, current customers only.
    Example(
        question="İkinci çeyrekte 50.000 TL'den fazla harcayan müşterilerimiz kimler?",
        sql=_one_line("""
            SELECT c.customer_id, c.full_name,
              ROUND(SUM(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS harcama
            FROM customers c
            JOIN orders o ON o.customer_id = c.customer_id
            JOIN order_items oi ON oi.order_id = o.order_id
            WHERE c.is_deleted = 0
              AND o.status <> 'cancelled'
              AND strftime('%Y-%m', o.order_ts, '+3 hours') BETWEEN '2025-04' AND '2025-06'
            GROUP BY c.customer_id, c.full_name
            HAVING harcama > 50000
            ORDER BY harcama DESC, c.full_name
        """),
        assumptions=(
            "2025 yılının ikinci çeyreği (Nisan-Haziran) esas alınmıştır.",
            messages.DELETED_LEFT_OUT,
        ),
    ),
    # A total about a named customer, still one row per customer. LEFT JOIN keeps a customer who
    # never ordered at 0, so that only an unknown name gives an empty result.
    Example(
        question="Müşterimiz Defne Aksoy'un toplam harcaması ne kadar?",
        sql=_one_line("""
            SELECT c.customer_id, c.full_name,
              ROUND(COALESCE(SUM(oi.quantity * oi.unit_price - oi.discount_amount), 0), 2)
                AS harcama
            FROM customers c
            LEFT JOIN orders o ON o.customer_id = c.customer_id AND o.status <> 'cancelled'
            LEFT JOIN order_items oi ON oi.order_id = o.order_id
            WHERE c.full_name = 'Defne Aksoy'
            GROUP BY c.customer_id, c.full_name
            ORDER BY c.customer_id
        """),
        assumptions=("Bu adı taşıyan her müşteri ayrı satırda gösterilmiştir.",),
    ),
    # A share of revenue. Inactive products keep their place in revenue.
    Example(
        question="Artık satılmayan ürünlerin toplam cirodaki payı yüzde kaç?",
        sql=_one_line("""
            SELECT ROUND(100.0 * SUM(CASE WHEN p.is_active = 0
                THEN oi.quantity * oi.unit_price - oi.discount_amount ELSE 0 END)
              / SUM(oi.quantity * oi.unit_price - oi.discount_amount), 2) AS ciro_payi_yuzde
            FROM order_items oi
            JOIN orders o ON o.order_id = oi.order_id
            JOIN products p ON p.product_id = oi.product_id
            WHERE o.status <> 'cancelled'
        """),
    ),
    # Something that never happened: NOT EXISTS, with the revenue rule inside.
    Example(
        question="Hiç satılmamış ürünler hangileri?",
        sql=_one_line("""
            SELECT p.name AS urun
            FROM products p
            WHERE NOT EXISTS (
              SELECT 1 FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
              WHERE oi.product_id = p.product_id AND o.status <> 'cancelled'
            )
            ORDER BY urun
        """),
        assumptions=(
            "Satıştaki ve satıştan kalkmış ürünler birlikte değerlendirilmiştir.",
            "Yalnızca iptal edilen siparişlerde yer alan ürünler satılmamış sayılmıştır.",
        ),
    ),
]


def select_examples(question: str, k: int) -> list[Example]:
    """Return the k examples closest to the question; 0 means all, negative means none."""
    if k < 0:
        return []
    if k == 0 or k >= len(EXAMPLES):
        return list(EXAMPLES)
    wanted = _trigrams(question)
    # sorted() is stable, so equally similar examples keep the order of the bank.
    ranked = sorted(
        EXAMPLES, key=lambda e: _similarity(wanted, _trigrams(e.question)), reverse=True
    )
    return ranked[:k]


def _trigrams(text: str) -> set[str]:
    """Split into three-letter pieces. Turkish adds suffixes, so "cirosu" and "ciroyu" are
    different words but share most of their trigrams."""
    folded = fold_tr(text)
    return {folded[i:i + 3] for i in range(len(folded) - 2)}


def _similarity(a: set[str], b: set[str]) -> float:
    """Jaccard overlap: the shared trigrams divided by all trigrams of the two questions."""
    return len(a & b) / len(a | b) if a | b else 0.0
