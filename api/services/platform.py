import os

from api.services.warehouse import WAREHOUSE_PATH, WAREHOUSE_TABLES, connect_warehouse, get_table_counts

TABLE_METADATA = {
    "dim_customer": {
        "source": "UCI Online Retail / CustomerID (pseudonim; doğrudan kimlik bilgisi yok)",
        "grain": "Bir satır kaynak müşteri numarasıdır",
        "columns": {
            "customer_id": "Kaynağın pseudonim müşteri numarası",
            "country": "Kaynak ülke alanı",
        },
    },
    "dim_product": {
        "source": "UCI Online Retail / StockCode ve Description",
        "grain": "Bir satır kaynak ürün kodudur",
        "columns": {"product_id": "Kaynak ürün kodu", "description": "Kaynak ürün açıklaması"},
    },
    "dim_invoice": {
        "source": "UCI Online Retail / InvoiceNo, InvoiceDate, CustomerID, Country",
        "grain": "Bir satır faturadır; C ile başlayan faturalar iptal olarak işaretlenir",
        "columns": {
            "invoice_no": "Kaynak fatura numarası",
            "customer_id": "dim_customer.customer_id; kaynakta yoksa NULL",
            "invoice_date": "Fatura tarihi ve saati",
            "country": "Kaynak ülke alanı",
            "is_cancellation": "İptal faturası göstergesi",
        },
    },
    "fact_sales_line": {
        "source": "UCI Online Retail / fatura satırları",
        "grain": "Bir satır bir fatura-ürün kalemidir",
        "columns": {
            "line_id": "İçe aktarma sırasında oluşturulan satır anahtarı",
            "invoice_no": "dim_invoice.invoice_no",
            "product_id": "dim_product.product_id",
            "quantity": "Satış miktarı; iade miktarları negatif olabilir",
            "unit_price_gbp": "Birim fiyat (GBP)",
            "line_total_gbp": "quantity × unit_price_gbp (GBP)",
        },
    },
    "dataset_metadata": {
        "source": "UCI Machine Learning Repository",
        "grain": "Bir satır içe aktarılan veri kümesi sürümüdür",
        "columns": {
            "source_url": "Resmî veri kümesi sayfası",
            "doi": "Kalıcı veri kümesi referansı",
            "license": "Yeniden kullanım lisansı",
            "attribution": "Gerekli atıf",
            "archive_sha256": "İndirilen kaynak arşivin SHA-256 özeti",
        },
    },
}


def _last_updated() -> str | None:
    if not WAREHOUSE_PATH.is_file():
        return None
    with connect_warehouse() as connection:
        row = connection.execute(
            "SELECT imported_at_utc FROM dataset_metadata LIMIT 1"
        ).fetchone()
    return row[0] if row else None


def get_retail_catalog() -> dict:
    with connect_warehouse() as connection:
        tables = []
        for table in WAREHOUSE_TABLES:
            columns = [
                row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')
            ]
            metadata = TABLE_METADATA[table]
            tables.append(
                {
                    "table": table,
                    "source": metadata["source"],
                    "grain": metadata["grain"],
                    "record_count": connection.execute(
                        f'SELECT COUNT(*) FROM "{table}"'
                    ).fetchone()[0],
                    "columns": [
                        {
                            "name": column,
                            "description": metadata["columns"].get(
                                column, "Kaynak veri alanı"
                            ),
                        }
                        for column in columns
                    ],
                }
            )
    return {"last_updated": _last_updated(), "tables": tables}


def get_retail_lineage() -> dict:
    updated = _last_updated()
    steps = [
        ("UCI Online Retail ZIP", "SHA-256 özeti ve lisans/atıf metadatasını kaydet", "dataset_metadata"),
        ("InvoiceNo, CustomerID, StockCode", "Kaynak kimliklerini pseudonim ve NULL değerleri koruyarak normalize et", "dim_invoice + dim_customer + dim_product"),
        ("InvoiceNo + StockCode + Quantity + UnitPrice", "Fatura kalemlerini koru; tutarı GBP olarak hesapla; negatif iadeleri ve iptalleri işaretle", "fact_sales_line"),
        ("Retail SQLite yıldız şeması", "Salt-okunur analitik sorgular ve RFM/inaktivite benchmark'ı", "API + dashboard + ML"),
    ]
    return {
        "last_updated": updated,
        "lineage": [
            {
                "source": source,
                "transformation": transform,
                "destination": destination,
                "last_updated": updated,
            }
            for source, transform, destination in steps
        ],
    }


def get_data_source_status() -> dict:
    available = WAREHOUSE_PATH.is_file()
    details = "Kaynak indirilip içe aktarıldı." if available else "Henüz içe aktarılmadı."
    return {
        "sources": [
            {
                "name": "UCI Online Retail",
                "kind": "public_dataset",
                "configured": available,
                "source_url": "https://archive.ics.uci.edu/dataset/352/online+retail",
                "detail": details,
            }
        ]
    }


def get_warehouse_overview() -> dict:
    catalog = get_retail_catalog()
    size_bytes = WAREHOUSE_PATH.stat().st_size if WAREHOUSE_PATH.is_file() else 0
    return {
        "path": str(WAREHOUSE_PATH),
        "size_bytes": size_bytes,
        "table_count": len(catalog["tables"]),
        "record_count": sum(table["record_count"] for table in catalog["tables"]),
        "tables": catalog["tables"],
        "last_updated": catalog["last_updated"],
    }


def get_system_status() -> dict:
    available = WAREHOUSE_PATH.is_file()
    tables = get_table_counts() if available else {}
    return {
        "status": "ok" if available and all(tables.values()) else "degraded",
        "warehouse": {
            "available": available,
            "table_count": len(tables),
            "tables": tables,
        },
        "integrations": {
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
        },
        "dataset_updated_at": _last_updated(),
    }