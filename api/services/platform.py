import os

from api.services.etl_monitoring import list_etl_runs
from api.services.governance import get_data_catalog
from api.services.warehouse import PROJECT_ROOT, WAREHOUSE_PATH, get_table_counts


def get_data_source_status() -> dict:
    csv_path = os.getenv("VEGA_EXPENSE_CSV", str(PROJECT_ROOT / "data" / "processed" / "expense_report_clean.csv"))
    mysql_configured = bool(os.getenv("VEGA_MYSQL_PASSWORD") or os.getenv("MYSQL_PASSWORD"))
    sources = [
        {"name": "MySQL", "kind": "database", "configured": mysql_configured, "detail": "Bağlantı bilgisi gizli"},
        {"name": "Gider CSV/Excel", "kind": "file", "configured": os.path.isfile(csv_path), "detail": "Yol: proje içi veya VEGA_EXPENSE_CSV"},
    ]
    for name, variable in (
        ("Müşteri REST API", "VEGA_API_CUSTOMERS_URL"),
        ("Hesap REST API", "VEGA_API_ACCOUNTS_URL"),
        ("İşlem REST API", "VEGA_API_TRANSACTIONS_URL"),
        ("Gider REST API", "VEGA_API_EXPENSES_URL"),
    ):
        sources.append({"name": name, "kind": "rest_api", "configured": bool(os.getenv(variable)), "detail": f"{variable} {'tanımlı' if os.getenv(variable) else 'boş'}"})
    return {"sources": sources}


def get_warehouse_overview() -> dict:
    catalog = get_data_catalog()
    try:
        size_bytes = WAREHOUSE_PATH.stat().st_size
    except OSError:
        size_bytes = 0
    return {
        "path": str(WAREHOUSE_PATH),
        "size_bytes": size_bytes,
        "table_count": len(catalog["tables"]),
        "record_count": sum(table["record_count"] for table in catalog["tables"]),
        "tables": catalog["tables"],
        "last_updated": catalog["last_updated"],
    }


def get_system_status() -> dict:
    tables = get_table_counts()
    runs = list_etl_runs(limit=1)
    return {
        "status": "ok" if WAREHOUSE_PATH.is_file() else "degraded",
        "warehouse": {"available": WAREHOUSE_PATH.is_file(), "table_count": len(tables), "tables": tables},
        "integrations": {
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
            "mysql_configured": bool(os.getenv("VEGA_MYSQL_PASSWORD") or os.getenv("MYSQL_PASSWORD")),
            "jwt_auth_enabled": os.getenv("VEGA_AUTH_ENABLED", "false").lower() in {"true", "1", "yes", "on"},
        },
        "last_etl_run": runs[0] if runs else None,
    }