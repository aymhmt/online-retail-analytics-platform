import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

import pandas as pd

API_COLLECTION_KEYS = ("data", "items", "results", "records")

COLUMN_ALIASES = {
    "customers": {
        "musteri_id": "customer_id",
        "ad_soyad": "full_name",
        "eposta": "email",
        "telefon": "phone",
        "sehir": "city",
        "kayit_tarihi": "registration_date",
    },
    "accounts": {
        "hesap_id": "account_id",
        "musteri_id": "customer_id",
        "hesap_turu": "account_type",
        "bakiye": "balance",
        "acilis_tarihi": "opened_date",
        "durum": "status",
    },
    "transactions": {
        "islem_id": "transaction_id",
        "hesap_id": "account_id",
        "islem_tarihi": "tx_date",
        "tutar": "amount",
        "islem_turu": "tx_type",
        "kanal": "channel",
        "aciklama": "description",
    },
    "expenses": {
        "date": "tarih",
        "department": "departman",
        "category": "kategori",
        "amount": "tutar",
        "description": "aciklama",
        "approved_by": "onaylayan",
        "amount_valid": "tutar_gecerli_mi",
        "date_valid": "tarih_gecerli_mi",
    },
}


def read_tabular_file(file_path: Path) -> pd.DataFrame:
    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(file_path)
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        return pd.read_excel(file_path)
    raise ValueError(f"Desteklenmeyen dosya türü: {suffix or '(uzantısız)'}")


def read_api_frame(endpoint: str, token: str | None = None) -> pd.DataFrame:
    scheme = urlparse(endpoint).scheme.lower()
    if scheme not in {"http", "https"}:
        raise ValueError("Kaynak API adresi http:// veya https:// ile başlamalıdır.")

    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(endpoint, headers=headers)
    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        raise RuntimeError(f"Kaynak API HTTP {error.code} yanıtı verdi.") from None
    except (URLError, TimeoutError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Kaynak API okunamadı: {type(error).__name__}.") from None

    while isinstance(payload, dict):
        collection = next(
            (payload[key] for key in API_COLLECTION_KEYS if key in payload),
            None,
        )
        if collection is None:
            raise ValueError("API yanıtında data, items, results veya records listesi bulunamadı.")
        payload = collection

    if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
        raise ValueError("API yanıtı JSON nesnelerinden oluşan bir liste olmalıdır.")

    return pd.DataFrame(payload)


def normalize_source_columns(frame: pd.DataFrame, entity: str) -> pd.DataFrame:
    aliases = COLUMN_ALIASES.get(entity, {})
    existing_columns = set(frame.columns)
    rename_map = {
        alias: canonical
        for alias, canonical in aliases.items()
        if alias in existing_columns and canonical not in existing_columns
    }
    return frame.rename(columns=rename_map)