from __future__ import annotations

import math
import os
import re
import sys
from pathlib import Path

from api.services.governance import get_customer_360, list_customers
from api.services.warehouse import PROJECT_ROOT, fetch_all, fetch_one
from scripts.rag_config import get_gemini_model

WAREHOUSE_SOURCE = "SQLite veri ambarı"


def detect_intent(question: str) -> str:
    text = question.casefold()
    if any(word in text for word in ("doküman", "dokuman", "politika", "prosedür", "sözleşme", "sss", "yatırım politikası")):
        return "documents"
    if any(word in text for word in ("tahmin", "forecast", "gelecek ay", "önümüzdeki")):
        return "forecast"
    if any(word in text for word in ("anomali", "olağandışı", "şüpheli", "inceleme adayı")):
        return "anomalies"
    if any(word in text for word in ("churn", "terk", "ayrılma riski", "müşteri kaybı", "pasifleş")):
        return "churn"
    if any(word in text for word in ("segment", "küme", "rfm", "müşteri grubu")):
        return "segments"
    if any(word in text for word in ("müşteri", "musteri", "customer")):
        return "customers"
    if any(word in text for word in ("gider", "harcama", "expense")):
        return "expenses"
    if any(word in text for word in ("gelir", "revenue", "kazanç")):
        return "revenue"
    if any(word in text for word in ("kpi", "özet", "toplam hesap", "kaç müşteri", "kaç işlem", "genel durum")):
        return "kpis"
    return "sql"


def _answer_for(intent: str, data: dict) -> str:
    if intent == "kpis":
        return (
            f"Ambar özeti: {data['customer_count']:,} müşteri, {data['account_count']:,} hesap, "
            f"{data['transaction_count']:,} işlem. Brüt işlem hacmi {data['gross_transaction_volume']:,.2f} TL, "
            f"net hareket {data['transaction_volume']:,.2f} TL."
        )
    if intent == "segments":
        segments = data["segments"]
        summary = "; ".join(f"{name}: {item['customer_count']:,} müşteri" for name, item in segments.items())
        return f"{data['customer_count']:,} müşteri {data['cluster_count']} davranış kümesine ayrıldı: {summary}."
    if intent == "churn":
        count = data["risk_level_counts"].get("High", 0)
        return f"İnaktivite proxy’sine göre {count:,} müşteri yüksek risk bandında. Bu sonuç gerçek churn etiketiyle doğrulanmış churn tahmini değildir."
    if intent == "anomalies":
        return f"{data['sample_size']:,} sayısal işlem tarandı; {data['anomaly_count']:,} kayıt ML veya kural tabanlı inceleme adayı olarak işaretlendi. Bu bir fraud kararı değildir."
    if intent == "forecast":
        forecast = data["forecast"]
        values = ", ".join(f"{row['month']}: {row['value']:,.0f} TL" for row in forecast)
        return f"{data['metric_label']} için {data['model']} modeliyle tahmin: {values}. {data['caveat']}"
    if intent == "customers":
        if "customer" in data:
            customer = data["customer"]
            summary = data["summary"]
            return (
                f"{customer.get('ad_soyad') or 'Müşteri'} için {summary['account_count']} hesap, "
                f"{summary['transaction_count']} işlem ve {summary['total_balance']:,.2f} TL bakiye bulundu. "
                f"Aktivite ön taraması: {data['activity_risk']['label']}."
            )
        return f"Müşteri aramasında {data['total']:,} eşleşme bulundu. Customer 360 için müşteri numarası belirtin."
    if intent == "expenses":
        total = sum(float(row["total_amount"] or 0) for row in data)
        return f"Doğrulanmış gider toplamı {total:,.2f} TL; {len(data)} gider kırılımı veri ekinde."
    if intent == "revenue":
        total = sum(float(row["amount"] or 0) for row in data)
        return f"Pozitif işlem tutarlarından hesaplanan gelir proxy’si {total:,.2f} TL; aylık sonuçlar veri ekinde."
    return "İstek ilgili veri aracından işlendi. Yanıt yalnızca bağlı kaynakların döndürdüğü verilere dayanır."


def _get_customer_id(question: str) -> int | None:
    match = re.search(r"(?:müşteri|musteri|customer)\D{0,30}(\d{1,10})", question, re.IGNORECASE)
    return int(match.group(1)) if match else None


def _run_documents(question: str) -> dict:
    scripts_directory = str(PROJECT_ROOT / "scripts")
    if scripts_directory not in sys.path:
        sys.path.insert(0, scripts_directory)
    import retriever
    import generator

    results = retriever.search(question)
    if not results:
        return {"cevap": retriever.NO_DOCUMENT_MESSAGE, "kaynaklar": []}
    context = retriever.build_context(results)
    return {"cevap": generator.generate_answer(question, context), "kaynaklar": retriever.get_unique_sources(results)}


def _tool_kpis(question: str) -> tuple[dict, str, str]:
    data = fetch_one(
        """
        SELECT (SELECT COUNT(*) FROM dim_musteri) AS customer_count,
               (SELECT COUNT(*) FROM dim_hesap) AS account_count,
               (SELECT COUNT(*) FROM fact_islem) AS transaction_count,
               (SELECT COALESCE(SUM(tutar),0) FROM fact_islem WHERE typeof(tutar) IN ('integer','real')) AS transaction_volume,
               (SELECT COALESCE(SUM(ABS(tutar)),0) FROM fact_islem WHERE typeof(tutar) IN ('integer','real')) AS gross_transaction_volume
        """
    )
    return data, "SQLite KPI aggregates", WAREHOUSE_SOURCE


def _tool_segments(question: str) -> tuple[dict, str, str]:
    from ml.segmentation.service import segment_customers
    data = segment_customers()
    return data, data["method"], WAREHOUSE_SOURCE


def _tool_churn(question: str) -> tuple[dict, str, str]:
    from ml.churn.service import score_churn_risk
    data = score_churn_risk(limit=100)
    return data, data["model"], "SQLite işlem ve hesap geçmişi"


def _tool_anomalies(question: str) -> tuple[dict, str, str]:
    from ml.anomaly.service import detect_transaction_anomalies
    data = detect_transaction_anomalies(limit=10)
    return data, data["combined_method"], "SQLite fact_islem"


def _tool_forecast(question: str) -> tuple[dict, str, str]:
    from ml.forecasting.service import forecast_metric
    text = question.casefold()
    if any(word in text for word in ("gider", "harcama")):
        metric = "expenses"
    elif any(word in text for word in ("gelir", "revenue")):
        metric = "revenue_proxy"
    else:
        metric = "transaction_volume"
    data = forecast_metric(metric, horizon=3)
    return data, data["model"], "SQLite aylık tarih serisi"


def _tool_customer(question: str) -> tuple[dict, str, str]:
    customer_id = _get_customer_id(question)
    if customer_id is not None:
        data = get_customer_360(customer_id)
        if data is None:
            raise LookupError("Müşteri bulunamadı.")
        return data, "Customer 360 warehouse joins", "dim_musteri + dim_hesap + fact_islem"
    cleaned_search = re.sub(r"\D{0,30}\d{1,10}", "", question, count=1).strip()
    data = list_customers(search=cleaned_search or None, limit=20, offset=0)
    return data, "Customer search", "SQLite dim_musteri"


def _tool_expenses(question: str) -> tuple[list[dict], str, str]:
    data = fetch_all(
        """
        SELECT COALESCE(kategori, 'Eksik / bilinmiyor') AS category,
               COUNT(*) AS expense_count, ROUND(SUM(tutar), 2) AS total_amount
        FROM fact_gider
        WHERE tutar_gecerli_mi = 1 AND tarih_gecerli_mi = 1
        GROUP BY category ORDER BY total_amount DESC
        """
    )
    return data, "Validated fact_gider aggregation", "SQLite fact_gider"


def _tool_revenue(question: str) -> tuple[list[dict], str, str]:
    data = fetch_all(
        """
        SELECT strftime('%Y-%m', islem_tarihi) AS month,
               ROUND(SUM(CASE WHEN typeof(tutar) IN ('integer','real') AND tutar > 0 THEN tutar ELSE 0 END), 2) AS amount
        FROM fact_islem WHERE strftime('%Y-%m', islem_tarihi) IS NOT NULL
        GROUP BY month ORDER BY month
        """
    )
    return data, "Positive transaction amount monthly aggregation", "SQLite fact_islem"


def _tool_documents(question: str) -> tuple[dict, str, str]:
    data = _run_documents(question)
    return data, "RAG retrieval", "Markdown şirket dokümanları + ChromaDB"


def _tool_sql(question: str) -> tuple[dict, str, str]:
    from scripts.sql_agent import SQLAgent
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("SQL analisti için GEMINI_API_KEY yapılandırılmamış.")
    from google import genai
    client = genai.Client(api_key=api_key)

    def llm(system: str, user: str) -> str:
        response = client.models.generate_content(
            model=get_gemini_model(),
            contents=f"{system}\n\n{user}",
        )
        return (getattr(response, "text", None) or "").strip()

    result = SQLAgent(llm=llm).ask(question)
    data = {"sql": result["sql"], "columns": result["kolonlar"], "rows": [dict(zip(result["kolonlar"], row)) for row in result["satirlar"]]}
    return {"result": data, "answer": result["cevap"]}, "Schema-aware read-only SQLAgent", WAREHOUSE_SOURCE


TOOL_HANDLERS = {
    "kpis": _tool_kpis,
    "segments": _tool_segments,
    "churn": _tool_churn,
    "anomalies": _tool_anomalies,
    "forecast": _tool_forecast,
    "customers": _tool_customer,
    "expenses": _tool_expenses,
    "revenue": _tool_revenue,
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
        return {"intent": intent, "tool": "rag", "cevap": data["cevap"], "kaynaklar": data["kaynaklar"], "data_source": source, "method": method}
    if intent == "sql":
        return {"intent": intent, "tool": "sql_analytics", "cevap": data["answer"], "data": data["result"], "data_source": source, "method": method}
    return {"intent": intent, "tool": intent, "cevap": _answer_for(intent, data), "data": data, "data_source": source, "method": method}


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

    first = clean_points[0]
    last = clean_points[-1]
    change = last["value"] - first["value"]
    change_percent = change / abs(first["value"]) * 100 if first["value"] else None
    highest = max(clean_points, key=lambda point: point["value"])
    lowest = min(clean_points, key=lambda point: point["value"])
    if change > 0:
        direction = "yükseldi"
    elif change < 0:
        direction = "geriledi"
    else:
        direction = "değişmedi"
    amount_text = f" (%{change_percent:.1f})" if change_percent is not None else ""
    answer = (
        f"{title}: ilk noktadan son noktaya {abs(change):,.2f} birim {direction}{amount_text}. "
        f"En yüksek değer {highest['label']} ({highest['value']:,.2f}), "
        f"en düşük değer {lowest['label']} ({lowest['value']:,.2f})."
    )
    return {
        "answer": answer,
        "metrics": {"change": round(change, 2), "change_percent": round(change_percent, 2) if change_percent is not None else None, "points": len(clean_points)},
        "data_source": str(payload.get("data_source", "Dashboard grafiği"))[:120],
        "method": "Grafik serisinde uç değer, ilk-son fark ve yüzde değişimi",
        "points": clean_points,
    }


__all__ = ["analyze_chart", "detect_intent", "route_question"]
