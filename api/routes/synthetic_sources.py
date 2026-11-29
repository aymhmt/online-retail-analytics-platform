import json
import os
from pathlib import Path

from fastapi import APIRouter

from api.services.warehouse import PROJECT_ROOT

router = APIRouter(prefix="/source-data", tags=["synthetic-sources"])
SOURCE_DATA_PATH = Path(
    os.getenv(
        "VEGA_SYNTHETIC_API_DATA",
        str(PROJECT_ROOT / "data" / "source_api" / "synthetic_sources.json"),
    )
).expanduser()


def _get_sources() -> dict[str, list[dict]]:
    if not SOURCE_DATA_PATH.is_file():
        raise FileNotFoundError(
            f"Sentetik API veri dosyası bulunamadı: {SOURCE_DATA_PATH}. "
            "Önce scripts.generate_synthetic_sources çalıştırılmalı."
        )

    payload = json.loads(SOURCE_DATA_PATH.read_text(encoding="utf-8"))
    required_keys = {"customers", "accounts", "transactions", "expenses"}
    if not isinstance(payload, dict) or not required_keys.issubset(payload):
        raise ValueError(f"Sentetik API veri dosyası geçersiz: {SOURCE_DATA_PATH}")
    if any(
        not isinstance(payload[key], list)
        or any(not isinstance(record, dict) for record in payload[key])
        for key in required_keys
    ):
        raise ValueError(f"Sentetik API veri dosyası geçersiz: {SOURCE_DATA_PATH}")
    return payload


@router.get("/customers")
def list_synthetic_customers() -> list[dict]:
    return _get_sources()["customers"]


@router.get("/accounts")
def list_synthetic_accounts() -> list[dict]:
    return _get_sources()["accounts"]


@router.get("/transactions")
def list_synthetic_transactions() -> list[dict]:
    return _get_sources()["transactions"]


@router.get("/expenses")
def list_synthetic_expenses() -> list[dict]:
    return _get_sources()["expenses"]