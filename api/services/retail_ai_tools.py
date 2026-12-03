from __future__ import annotations

import math
import re
import sys
from pathlib import Path

from api.services.retail_analytics import (
    get_country_sales,
    get_customer_profile,
    get_monthly_sales,
    get_retail_kpis,
    get_top_products,
    list_retail_customers,
)
from api.services.warehouse import PROJECT_ROOT


def detect_intent(question: str) -> str:
    text = question.casefold()
    if any(word in text for word in ("doküman", "dokuman", "kaynak", "lisans", "veri sözlüğü")):
        return "documents"
    if any(word in text for word in ("tahmin", "forecast", "gelecek ay", "önümüzdeki")):
        return "forecast"
    if any(word in text for word in ("anomali", "aykırı", "olağandışı", "sapma")):
        return "outliers"
    if any(word in text for word in ("churn", "terk", "müşteri kaybı", "pasifleş", "inaktivite")):
        return "inactivity"
    if any(word in text for word in ("segment", "küme", "rfm", "müşteri grubu")):
        return "segments"
    if any(word in text for word in ("ürün", "product", "stockcode", "stok kodu")):
        return "products"
    if any(word in text for word in ("müşteri", "musteri", "customer")):
        return "customers"
    if any(word in text for word in ("ülke", "country", "bölge", "region")):
        return "countries"
    if any(word in text for word in ("satış", "sipariş", "fatura", "iade", "ciro")):
        return "sales"
    if any(word in text for word in ("kpi", "özet", "kaç müşteri", "kaç ürün", "genel durum")):
        return "kpis"
    return "sql"


def _format_gbp(value) -> str:
    return f"£{float(value or 0):,.2f}"


def _answer_for(intent: str, data):
    if intent == "kpis":
        return (
            f"{data['customer_count']:,} müşteri, {data['product_count']:,} ürün ve "
            f"{data['order_count']:,} iptal olmayan sipariş var. "
            f"Net satış {_format_gbp(data['net_sales_gbp'])}."
        )
    if intent == "sales":
        total = sum(float(row["net_sales_gbp"] or 0) for row in data)
        return f"Aylık geçmişte toplam net satış {_format_gbp(total)} olarak hesaplandı."
    if intent == "products":
        items = ", ".join(
            f"{row['description'] or row['product_id']} ({_format_gbp(row['net_sales_gbp'])})"
            for row in data[:5]
        )
        return f"Net satışta öne çıkan ürünler: {items}."
    if intent == "countries":
        items = ", ".join(
            f"{row['country']} ({_format_gbp(row['net_sales_gbp'])})"
            for row in data[:5]
        )
        return f"Ülke kırılımında net satışlar: {items}."
    if intent == "customers":
        if "customer" in data:
            item = data["customer"]
            return (
                f"CustomerID {item['customer_id']}: {item['order_count']} sipariş, "
                f"{_format_gbp(item['net_sales_gbp'])} net satış; son alışveriş "
                f"{item['last_purchase_date'] or 'yok'}. Kaynak pseudonim numara kullanır."
            )
        return f"Müşteri aramasında {data['total']:,} kayıt bulundu."
    if intent == "inactivity":
        return (
            f"{data['high_priority_count']:,} müşteri tarihsel gözlem penceresinde "
            f"inaktivite öncelik eşiğini aşıyor. {data['caveat']}"
        )
    if intent == "segments":
        summary = "; ".join(
            f"{name}: {item['customer_count']:,} müşteri"
            for name, item in data["segments"].items()
        )
        return f"{data['customer_count']:,} müşteri {data['cluster_count']} RFM kümesinde: {summary}."
    if intent == "outliers":
        return (
            f"{data['sample_size']:,} satış satırı tarandı; "
            f"{data['outlier_count']:,} istatistiksel inceleme adayı bulundu. {data['caveat']}"
        )
    if intent == "forecast":
        values = ", ".join(
            f"{row['month']}: {row['value']:,.2f}" for row in data["forecast"]
        )
        return f"{data['metric_label']} için {data['model']} tahmini: {values}. {data['caveat']}"
    return "Yanıt, bağlı perakende veri ambarındaki sonuçlara dayanır."


def _customer_id(question: str) -> str | None:
    match = re.search(
        r"(?:müşteri|musteri|customer)\D{0,30}(\d{1,12})",
        question,
        re.IGNORECASE,
    )
    return match.group(1) if match else None


def _tool_forecast(question: str):
    from ml.retail.service import forecast_sales

    text = question.casefold()
    metric = (
        "order_count"
        if any(word in text for word in ("sipariş", "fatura"))
        else "units_sold"
        if any(word in text for word in ("adet", "miktar"))
        else "net_sales_gbp"
    )
    result = forecast_sales(metric=metric, horizon=3)
    return result, result["model"], "UCI Online Retail / aylık gözlem"


def _tool_inactivity(question: str):
    from ml.retail.service import score_customer_inactivity

    result = score_customer_inactivity(limit=100)
    return result, result["method"], "UCI Online Retail / tarihsel alışveriş recency"


def _tool_segments(question: str):
    from ml.retail.service import segment_customers

    result = segment_customers()
    return result, result["method"], "UCI Online Retail / RFM özellikleri"


def _tool_outliers(question: str):
    from ml.retail.service import detect_sales_outliers

    result = detect_sales_outliers(limit=20)
    return result, result["method"], "UCI Online Retail / satış satırları"


def _tool_customer(question: str):
    customer_id = _customer_id(question)
    if customer_id:
        result = get_customer_profile(customer_id)
        if result is None:
            raise LookupError("Müşteri bulunamadı.")
        return result, "Satın alma geçmişi", "UCI CustomerID (pseudonim)"
    search = re.sub(r"\D{0,30}\d{1,12}", "", question, count=1).strip()
    result = list_retail_customers(search=search or None, limit=20)
    return result, "Müşteri araması", "UCI CustomerID (pseudonim)"


def _tool_documents(question: str):
    scripts_directory = str(PROJECT_ROOT / "scripts")
    if scripts_directory not in sys.path:
        sys.path.insert(0, scripts_directory)
    import retriever
    import generator

    results = retriever.search(question)
    if not results:
        return (
            {"cevap": retriever.NO_DOCUMENT_MESSAGE, "kaynaklar": []},
            "RAG retrieval",
            "Proje perakende veri dokümanları",
        )
    context = retriever.build_context(results)
    return (
        {
            "cevap": generator.generate_answer(question, context),
            "kaynaklar": retriever.get_unique_sources(results),
        },
        "RAG retrieval",
        "Proje perakende veri dokümanları",
    )


def _tool_sql(question: str):
    from api.routes.ai import _get_sql_agent

    result = _get_sql_agent().ask(question)
    data = {
        "sql": result["sql"],
        "columns": result["kolonlar"],
        "rows": [dict(zip(result["kolonlar"], row)) for row in result["satirlar"]],
    }
    return {"result": data, "answer": result["cevap"]}, "Read-only SQL", "Perakende SQLite ambarı"


TOOL_HANDLERS = {
    "kpis": lambda question: (get_retail_kpis(), "Source aggregates", "UCI Online Retail"),
    "sales": lambda question: (get_monthly_sales(), "Monthly net sales", "UCI Online Retail"),
    "products": lambda question: (get_top_products(20), "Net product sales", "UCI Online Retail"),
    "countries": lambda question: (get_country_sales(20), "Country sales aggregation", "UCI Online Retail"),
    "customers": _tool_customer,
    "inactivity": _tool_inactivity,
    "segments": _tool_segments,
    "outliers": _tool_outliers,
    "forecast": _tool_forecast,
    "documents": _tool_documents,
    "sql": _tool_sql,
}


def route_question(question: str) -> dict:
    cleaned = question.strip()
    if not cleaned:
        raise ValueError("Soru boş olamaz.")
    intent = detect_intent(cleaned)
    data, method, source = TOOL_HANDLERS[intent](cleaned)
    if intent == "documents":
        return {
            "intent": intent,
            "tool": "rag",
            "cevap": data["cevap"],
            "kaynaklar": data["kaynaklar"],
            "data_source": source,
            "method": method,
        }
    if intent == "sql":
        return {
            "intent": intent,
            "tool": "sql_analytics",
            "cevap": data["answer"],
            "data": data["result"],
            "data_source": source,
            "method": method,
        }
    return {
        "intent": intent,
        "tool": intent,
        "cevap": _answer_for(intent, data),
        "data": data,
        "data_source": source,
        "method": method,
    }


def analyze_chart(payload: dict) -> dict:
    title = str(payload.get("title", "Grafik analizi"))[:120]
    points = payload.get("points", [])
    if not isinstance(points, list) or not 1 <= len(points) <= 120:
        raise ValueError("Grafik analizi için 1-120 veri noktası gereklidir.")
    clean_points = []
    for point in points:
        if not isinstance(point, dict) or not isinstance(point.get("label"), str):
            raise ValueError("Her grafik noktası label ve numeric value içermelidir.")
        value = point.get("value")
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("Grafik value sonlu bir sayı olmalıdır.")
        clean_points.append({"label": point["label"][:80], "value": float(value)})
    first, last = clean_points[0], clean_points[-1]
    change = last["value"] - first["value"]
    change_percent = change / abs(first["value"]) * 100 if first["value"] else None
    direction = "yükseldi" if change > 0 else "geriledi" if change < 0 else "değişmedi"
    highest = max(clean_points, key=lambda point: point["value"])
    lowest = min(clean_points, key=lambda point: point["value"])
    return {
        "answer": (
            f"{title}: ilk noktadan son noktaya {abs(change):,.2f} birim {direction}. "
            f"En yüksek değer {highest['label']} ({highest['value']:,.2f}), "
            f"en düşük değer {lowest['label']} ({lowest['value']:,.2f})."
        ),
        "metrics": {
            "change": round(change, 2),
            "change_percent": round(change_percent, 2) if change_percent is not None else None,
            "points": len(clean_points),
        },
        "data_source": str(payload.get("data_source", "Dashboard grafiği"))[:120],
        "method": "İlk-son değişim ve gözlenen aralığın uç değerleri",
        "points": clean_points,
    }
