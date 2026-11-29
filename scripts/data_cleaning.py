from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import pandas as pd

NULL_MARKERS = {"", "null", "none", "nan", "n/a", "na", "<na>", "-", "—", "bilinmiyor", "unknown", "unspecified"}
MISSING_CATEGORY = "Belirtilmemiş"

CATEGORY_ALIASES = {
    "customers": {"segment": {"retail": "Bireysel", "business": "Kurumsal", "premium": "Premium"}},
    "accounts": {
        "account_type": {
            "checking": "Vadesiz Mevduat",
            "investment": "Yatırım Hesabı",
            "savings": "Tasarruf Hesabı",
            "yatirim hesabi": "Yatırım Hesabı",
            "emeklilik hesabi": "Emeklilik Hesabı",
        },
        "status": {"active": "Aktif", "inactive": "Pasif", "frozen": "Donduruldu"},
    },
    "transactions": {
        "tx_type": {
            "deposit": "Para Yatırma",
            "withdrawal": "Para Çekme",
            "payment": "Ödeme",
            "transfer": "Transfer",
            "para yatirma": "Para Yatırma",
            "para cekme": "Para Çekme",
            "kartli odeme": "Kartlı Ödeme",
            "fatura odeme": "Fatura Ödeme",
            "yatirim alimi": "Yatırım Alımı",
        },
        "channel": {
            "mobile": "Mobil Uygulama",
            "web": "İnternet Şubesi",
            "branch": "Şube",
            "atm": "ATM",
            "internet subesi": "İnternet Şubesi",
            "sube": "Şube",
            "cagri merkezi": "Çağrı Merkezi",
        },
    },
}

ENTITY_SPECS = {
    "customers": {
        "columns": ("customer_id", "full_name", "email", "phone", "city", "segment", "registration_date"),
        "required": ("customer_id",),
        "dates": ("registration_date",),
        "numbers": (),
        "defaults": {"city": MISSING_CATEGORY, "segment": MISSING_CATEGORY},
    },
    "accounts": {
        "columns": ("account_id", "customer_id", "account_type", "balance", "opened_date", "status"),
        "required": ("account_id", "customer_id"),
        "dates": ("opened_date",),
        "numbers": ("balance",),
        "defaults": {"account_type": MISSING_CATEGORY, "status": MISSING_CATEGORY},
    },
    "transactions": {
        "columns": ("transaction_id", "account_id", "tx_date", "amount", "tx_type", "channel", "description"),
        "required": ("transaction_id", "account_id", "tx_date", "amount"),
        "dates": ("tx_date",),
        "numbers": ("amount",),
        "defaults": {"tx_type": MISSING_CATEGORY, "channel": MISSING_CATEGORY},
    },
    "expenses": {
        "columns": ("gider_id", "departman", "tarih", "tutar", "kategori", "aciklama", "onaylayan", "tutar_gecerli_mi", "tarih_gecerli_mi"),
        "required": ("gider_id", "tarih", "tutar"),
        "dates": ("tarih",),
        "numbers": ("tutar",),
        "defaults": {"departman": MISSING_CATEGORY, "kategori": MISSING_CATEGORY},
    },
}


@dataclass
class CleaningResult:
    frame: pd.DataFrame
    rejected: list[dict[str, Any]]
    stats: dict[str, Any]


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip().casefold() in NULL_MARKERS
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _explicitly_false(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().casefold() in {"0", "false", "no", "hayir", "hayır"}
    if isinstance(value, (bool, int, float)):
        return value == 0
    return False


def _clean_text(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    cleaned = re.sub(r"\s+", " ", value).strip()
    return None if cleaned.casefold() in NULL_MARKERS else cleaned


def _normalize_email(value: Any) -> tuple[str | None, bool]:
    if _is_missing(value):
        return None, False
    email = str(value).strip().casefold()
    local, separator, domain = email.partition("@")
    if separator and local and domain and "@" not in domain and "." in domain and not any(character.isspace() for character in email):
        return email, False
    return None, True


def _normalize_phone(value: Any) -> tuple[str | None, bool]:
    if _is_missing(value):
        return None, False
    original = str(value).strip()
    digits = "".join(character for character in original if character.isdigit())
    if not 8 <= len(digits) <= 15:
        return None, True
    return ("+" if original.startswith("+") else "") + digits, False


def _parse_number(value: Any) -> tuple[float | None, bool]:
    if _is_missing(value):
        return None, False
    if isinstance(value, bool):
        return None, True
    if isinstance(value, (int, float)):
        number = float(value)
        return (number, False) if math.isfinite(number) else (None, True)

    text = str(value).strip().replace("₺", "").replace("TL", "").replace("tl", "")
    text = text.replace(" ", "")
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")

    try:
        number = float(text)
    except (TypeError, ValueError):
        return None, True
    return (number, False) if math.isfinite(number) else (None, True)


def _parse_date(value: Any) -> tuple[str | None, bool]:
    if _is_missing(value):
        return None, False
    if isinstance(value, (datetime, date, pd.Timestamp)):
        parsed = pd.Timestamp(value)
    else:
        parsed = pd.to_datetime(str(value).strip(), errors="coerce", dayfirst=True)
    if pd.isna(parsed):
        return None, True
    parsed = pd.Timestamp(parsed)
    if parsed.tzinfo is not None:
        parsed = parsed.tz_convert("UTC").tz_localize(None)
    if parsed.hour == parsed.minute == parsed.second == parsed.microsecond == 0:
        return parsed.date().isoformat(), False
    return parsed.isoformat(sep=" ", timespec="seconds"), False


def _row_hash(row: dict[str, Any]) -> str:
    payload = json.dumps(row, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _rejection(entity: str, row: dict[str, Any], primary_key: str, reasons: list[str]) -> dict[str, Any]:
    key = row.get(primary_key)
    return {
        "entity": entity,
        "source": row.get("_etl_source") or "unknown",
        "record_key_hash": None if _is_missing(key) else hashlib.sha256(str(key).encode("utf-8")).hexdigest(),
        "reason_codes": ",".join(sorted(set(reasons))),
        "payload_sha256": _row_hash(row),
    }


def _prepare_frame(entity: str, frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    source = frame.copy()
    if "_etl_source" not in source:
        source["_etl_source"] = "unknown"
    for column in columns:
        if column not in source:
            source[column] = None
        source[column] = source[column].map(_clean_text)
        aliases = CATEGORY_ALIASES.get(entity, {}).get(column, {})
        if aliases:
            source[column] = source[column].map(
                lambda value, aliases=aliases: aliases.get(value.casefold(), value)
                if isinstance(value, str)
                else value
            )
    return source


def _normalize_row_values(row: dict[str, Any], spec: dict[str, Any]) -> set[str]:
    parse_errors: set[str] = set()
    for column in spec["dates"]:
        row[column], invalid = _parse_date(row.get(column))
        if invalid:
            parse_errors.add(column)
    for column in spec["numbers"]:
        row[column], invalid = _parse_number(row.get(column))
        if invalid:
            parse_errors.add(column)
    for column, normalizer in (("email", _normalize_email), ("phone", _normalize_phone)):
        if column in row:
            row[column], invalid = normalizer(row.get(column))
            if invalid:
                parse_errors.add(column)
    return parse_errors


def _row_reasons(
    row: dict[str, Any],
    required: set[str],
    parse_errors: set[str],
    references: dict[str, set],
) -> list[str]:
    reasons = []
    for column in required:
        if _is_missing(row.get(column)):
            reason = "invalid_required" if column in parse_errors else "missing_required"
            reasons.append(f"{reason}:{column}")
    for column, allowed_values in references.items():
        value = row.get(column)
        if not _is_missing(value) and value not in allowed_values:
            reasons.append(f"orphan_reference:{column}")
    return reasons


def _is_empty_business_row(row: dict[str, Any], columns: list[str], primary_key: str) -> bool:
    return all(_is_missing(row.get(column)) for column in columns if column != primary_key)


def _source_flag_reasons(entity: str, row: dict[str, Any]) -> list[str]:
    if entity != "expenses":
        return []
    return [
        f"source_validation_failed:{field}"
        for flag, field in (("tutar_gecerli_mi", "tutar"), ("tarih_gecerli_mi", "tarih"))
        if _explicitly_false(row.get(flag))
    ]


def _prepare_candidate(
    entity: str,
    row: dict[str, Any],
    columns: list[str],
    primary_key: str,
    spec: dict[str, Any],
    required: set[str],
    references: dict[str, set],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, bool]:
    original = dict(row)
    if _is_empty_business_row(row, columns, primary_key):
        return None, _rejection(entity, original, primary_key, ["empty_row"]), True

    parse_errors = _normalize_row_values(row, spec)
    reasons = _row_reasons(row, required, parse_errors, references)
    reasons.extend(_source_flag_reasons(entity, row))
    row["_clean_invalid_optional"] = [
        column
        for column in spec["numbers"] + spec["dates"] + ("email", "phone")
        if column in parse_errors and column not in required
    ]
    if reasons:
        return None, _rejection(entity, original, primary_key, reasons), False
    return row, None, False


def _filter_rows(
    entity: str,
    source: pd.DataFrame,
    columns: list[str],
    primary_key: str,
    spec: dict[str, Any],
    references: dict[str, set],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], Counter[str], int]:
    required = set(spec["required"]) | {primary_key}
    accepted = []
    rejected = []
    reasons_count: Counter[str] = Counter()
    empty_rows = 0

    for row in source.to_dict(orient="records"):
        accepted_row, rejection, was_empty = _prepare_candidate(
            entity, row, columns, primary_key, spec, required, references
        )
        if rejection:
            rejected.append(rejection)
            reasons_count.update(rejection["reason_codes"].split(","))
            empty_rows += int(was_empty)
        else:
            accepted.append(accepted_row)

    return accepted, rejected, reasons_count, empty_rows


def _deduplicate_rows(
    entity: str,
    rows: list[dict[str, Any]],
    primary_key: str,
    rejected: list[dict[str, Any]],
    reasons_count: Counter[str],
) -> tuple[list[dict[str, Any]], int]:
    latest_by_key = {}
    duplicate_rows = []
    for row in rows:
        key = str(row.get(primary_key)).strip()
        previous = latest_by_key.get(key)
        if previous is not None:
            duplicate_rows.append(previous)
        latest_by_key[key] = row

    for row in duplicate_rows:
        rejected.append(_rejection(entity, row, primary_key, ["duplicate_key_superseded"]))
    if duplicate_rows:
        reasons_count["duplicate_key_superseded"] += len(duplicate_rows)
    return list(latest_by_key.values()), len(duplicate_rows)


def _apply_defaults(
    rows: list[dict[str, Any]],
    defaults: dict[str, str],
    entity: str,
) -> tuple[Counter[str], Counter[str]]:
    filled_count: Counter[str] = Counter()
    optional_invalid_count: Counter[str] = Counter()
    for row in rows:
        for column, default in defaults.items():
            if _is_missing(row.get(column)):
                row[column] = default
                filled_count[column] += 1
        if entity == "expenses":
            row["tutar_gecerli_mi"] = 1
            row["tarih_gecerli_mi"] = 1
        optional_invalid_count.update(row.pop("_clean_invalid_optional", []))
        row.pop("_etl_source", None)
    return filled_count, optional_invalid_count


def clean_records(
    entity: str,
    frame: pd.DataFrame,
    *,
    primary_key: str,
    references: dict[str, set] | None = None,
) -> CleaningResult:
    if entity not in ENTITY_SPECS:
        raise ValueError(f"Bilinmeyen veri varlığı: {entity}")

    spec = ENTITY_SPECS[entity]
    columns = list(spec["columns"])
    if primary_key not in columns:
        columns.insert(0, primary_key)
    source = _prepare_frame(entity, frame, columns)
    input_rows = len(source)
    rows, rejected, reason_counts, empty_rows = _filter_rows(
        entity, source, columns, primary_key, spec, references or {}
    )
    rows, duplicate_keys = _deduplicate_rows(entity, rows, primary_key, rejected, reason_counts)
    filled_count, optional_invalid_count = _apply_defaults(rows, spec["defaults"], entity)
    cleaned = pd.DataFrame(rows, columns=columns)
    stats = {
        "input_rows": input_rows,
        "output_rows": len(cleaned),
        "rejected_rows": len(rejected),
        "empty_rows_removed": empty_rows,
        "duplicate_keys_removed": duplicate_keys,
        "imputed_by_column": dict(filled_count),
        "optional_invalid_values_nulled": dict(optional_invalid_count),
        "rejection_reasons": dict(reason_counts),
    }
    return CleaningResult(frame=cleaned, rejected=rejected, stats=stats)
