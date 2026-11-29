import math
from collections import Counter, defaultdict
from datetime import date, datetime, timezone

from api.services.warehouse import WAREHOUSE_TABLES, connect_warehouse

TABLE_KEYS = {
    "dim_musteri": "musteri_id",
    "dim_hesap": "hesap_id",
    "dim_departman": "departman_id",
    "fact_islem": "islem_id",
    "fact_gider": "gider_id",
}
TABLE_QUALITY_COLUMNS = {
    "dim_musteri": ("musteri_id", "ad_soyad", "eposta", "telefon", "sehir", "segment", "kayit_tarihi"),
    "dim_hesap": ("hesap_id", "musteri_id", "hesap_turu", "bakiye", "acilis_tarihi", "durum"),
    "dim_departman": ("departman_id", "departman_adi"),
    "fact_islem": ("islem_id", "hesap_id", "islem_tarihi", "tutar", "islem_turu", "kanal", "aciklama"),
    "fact_gider": (
        "gider_id", "departman_id", "tarih", "kategori", "tutar",
        "aciklama", "onaylayan", "tutar_gecerli_mi", "tarih_gecerli_mi",
    ),
}

UNSPECIFIED_VALUE = "Belirtilmemiş"
ACCOUNT_TYPES = {
    "Vadesiz Mevduat", "Vadeli Mevduat", "Yatırım Hesabı", "Emeklilik Hesabı",
    "Tasarruf Hesabı", "Yatirim Hesabi", "Emeklilik Hesabi", UNSPECIFIED_VALUE,
}
ACCOUNT_STATUSES = {"Aktif", "Pasif", "Donduruldu", UNSPECIFIED_VALUE}
TRANSACTION_TYPES = {
    "EFT", "Havale", "Komisyon Kesintisi", "Para Yatırma", "Para Çekme",
    "Yatırım Alımı", "Yatırım Satımı", "Ödeme", "Kartlı Ödeme", "Fatura Ödeme",
    "Transfer", "Para Yatirma", "Para Cekme", "Kartli Odeme", "Fatura Odeme",
    "Yatirim Alimi", UNSPECIFIED_VALUE,
}
CHANNELS = {
    "ATM", "Mobil Uygulama", "Çağrı Merkezi", "İnternet Şubesi", "Şube",
    "Cagri Merkezi", "Internet Subesi", "Sube", UNSPECIFIED_VALUE,
}
CUSTOMER_SEGMENTS = {
    "Bireysel", "KOBI", "KOBİ", "Kurumsal", "Premium", "Yüksek Bütçeli Müşteri", UNSPECIFIED_VALUE,
}
TABLE_NUMERIC_COLUMNS = {"fact_islem": "tutar", "dim_hesap": "bakiye"}


def _missing(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _valid_email(value) -> bool:
    if not isinstance(value, str) or value.count("@") != 1 or any(character.isspace() for character in value):
        return False
    local_part, separator, domain = value.partition("@")
    return bool(separator and local_part and "." in domain and not domain.startswith(".") and not domain.endswith("."))


def _valid_phone(value) -> bool:
    digits = "".join(character for character in str(value) if character.isdigit())
    return 8 <= len(digits) <= 15


def _valid_date(value) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    candidate = value.strip().replace("Z", "+00:00")
    try:
        datetime.fromisoformat(candidate)
        return True
    except ValueError:
        try:
            date.fromisoformat(candidate)
            return True
        except ValueError:
            return False


def _collect_rows(connection) -> dict[str, list[dict]]:
    existing = {
        row[0]
        for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    missing_tables = set(WAREHOUSE_TABLES).difference(existing)
    if missing_tables:
        raise RuntimeError(f"Veri ambarı tabloları eksik: {', '.join(sorted(missing_tables))}")
    return {
        table: [dict(row) for row in connection.execute(f'SELECT * FROM "{table}"')]
        for table in WAREHOUSE_TABLES
    }


def _iqr_outlier_bounds(values: list[float]) -> tuple[float, float] | None:
    if len(values) < 8:
        return None
    ordered = sorted(values)

    def percentile(fraction: float) -> float:
        position = (len(ordered) - 1) * fraction
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        weight = position - lower
        return ordered[lower] * (1 - weight) + ordered[upper] * weight

    first_quartile = percentile(0.25)
    third_quartile = percentile(0.75)
    spread = third_quartile - first_quartile
    return first_quartile - 1.5 * spread, third_quartile + 1.5 * spread


def _validate_customer(row: dict) -> list[tuple[str, str]]:
    issues = []
    email = row.get("eposta")
    if not _missing(email) and not _valid_email(email):
        issues.append(("eposta", "invalid_email"))
    phone = row.get("telefon")
    if not _missing(phone) and not _valid_phone(phone):
        issues.append(("telefon", "invalid_phone"))
    registration_date = row.get("kayit_tarihi")
    if not _missing(registration_date):
        if not _valid_date(str(registration_date)):
            issues.append(("kayit_tarihi", "invalid_date"))
        elif str(registration_date)[:10] > date.today().isoformat():
            issues.append(("kayit_tarihi", "future_date"))
    segment = row.get("segment")
    if not _missing(segment) and segment not in CUSTOMER_SEGMENTS:
        issues.append(("segment", "unknown_domain_value"))
    return issues


def _validate_account(row: dict, customer_ids: set) -> list[tuple[str, str]]:
    issues = []
    customer_id = row.get("musteri_id")
    if not _missing(customer_id) and customer_id not in customer_ids:
        issues.append(("musteri_id", "orphan_customer"))
    account_type = row.get("hesap_turu")
    if not _missing(account_type) and account_type not in ACCOUNT_TYPES:
        issues.append(("hesap_turu", "unknown_domain_value"))
    status = row.get("durum")
    if not _missing(status) and status not in ACCOUNT_STATUSES:
        issues.append(("durum", "unknown_domain_value"))
    balance = row.get("bakiye")
    if not _missing(balance) and not _number(balance):
        issues.append(("bakiye", "invalid_amount"))
    elif _number(balance) and balance < 0:
        issues.append(("bakiye", "negative_balance"))
    opened_date = row.get("acilis_tarihi")
    if not _missing(opened_date) and not _valid_date(str(opened_date)):
        issues.append(("acilis_tarihi", "invalid_date"))
    return issues


def _validate_department(row: dict) -> list[tuple[str, str]]:
    name = row.get("departman_adi")
    if not _missing(name) and len(str(name).strip()) < 2:
        return [("departman_adi", "invalid_format")]
    return []


def _validate_transaction(row: dict, account_ids: set) -> list[tuple[str, str]]:
    issues = []
    account_id = row.get("hesap_id")
    if not _missing(account_id) and account_id not in account_ids:
        issues.append(("hesap_id", "orphan_account"))
    transaction_date = row.get("islem_tarihi")
    if not _missing(transaction_date) and not _valid_date(str(transaction_date)):
        issues.append(("islem_tarihi", "invalid_date"))
    amount = row.get("tutar")
    if not _missing(amount) and not _number(amount):
        issues.append(("tutar", "invalid_amount"))
    transaction_type = row.get("islem_turu")
    if not _missing(transaction_type) and transaction_type not in TRANSACTION_TYPES:
        issues.append(("islem_turu", "unknown_domain_value"))
    channel = row.get("kanal")
    if not _missing(channel) and channel not in CHANNELS:
        issues.append(("kanal", "unknown_domain_value"))
    return issues


def _validate_expense(row: dict, department_ids: set) -> list[tuple[str, str]]:
    issues = []
    department_id = row.get("departman_id")
    if not _missing(department_id) and department_id not in department_ids:
        issues.append(("departman_id", "orphan_department"))
    expense_date = row.get("tarih")
    if not _missing(expense_date) and not _valid_date(str(expense_date)):
        issues.append(("tarih", "invalid_date"))
    amount = row.get("tutar")
    if not _missing(amount) and not _number(amount):
        issues.append(("tutar", "invalid_amount"))
    if row.get("tutar_gecerli_mi") == 0:
        issues.append(("tutar", "source_validation_failed"))
    if row.get("tarih_gecerli_mi") == 0:
        issues.append(("tarih", "source_validation_failed"))
    return issues


def _validate_row(table: str, row: dict, customer_ids: set, account_ids: set, department_ids: set) -> list[tuple[str, str]]:
    validators = {
        "dim_musteri": lambda: _validate_customer(row),
        "dim_hesap": lambda: _validate_account(row, customer_ids),
        "dim_departman": lambda: _validate_department(row),
        "fact_islem": lambda: _validate_transaction(row, account_ids),
        "fact_gider": lambda: _validate_expense(row, department_ids),
    }
    validator = validators.get(table)
    return validator() if validator else []


def _table_reference_ids(rows_by_table: dict[str, list[dict]]) -> dict[str, set]:
    return {
        "customer_ids": {row["musteri_id"] for row in rows_by_table["dim_musteri"] if not _missing(row.get("musteri_id"))},
        "account_ids": {row["hesap_id"] for row in rows_by_table["dim_hesap"] if not _missing(row.get("hesap_id"))},
        "department_ids": {row["departman_id"] for row in rows_by_table["dim_departman"] if not _missing(row.get("departman_id"))},
    }


def _row_issues(table: str, row: dict, references: dict[str, set], outlier_bounds) -> list[tuple[str, str]]:
    issues = [(column, "missing_value") for column, value in row.items() if _missing(value)]
    issues.extend(
        _validate_row(
            table,
            row,
            references["customer_ids"],
            references["account_ids"],
            references["department_ids"],
        )
    )
    numeric_column = TABLE_NUMERIC_COLUMNS.get(table)
    value = row.get(numeric_column) if numeric_column else None
    if outlier_bounds and _number(value) and (value < outlier_bounds[0] or value > outlier_bounds[1]):
        issues.append((numeric_column, "statistical_outlier"))
    return issues


def _summarize_table(table: str, rows: list[dict], references: dict[str, set], sample_limit: int) -> dict:
    key = TABLE_KEYS[table]
    numeric_column = TABLE_NUMERIC_COLUMNS.get(table)
    numeric_values = [float(row[numeric_column]) for row in rows if numeric_column and _number(row.get(numeric_column))]
    outlier_bounds = _iqr_outlier_bounds(numeric_values) if numeric_column else None
    key_counts = Counter(row.get(key) for row in rows if not _missing(row.get(key)))
    duplicate_keys = {value for value, count in key_counts.items() if count > 1}
    missing_values = 0
    validation_errors = 0
    invalid_rows = set()
    issue_counts: Counter = Counter()
    samples = []

    for index, row in enumerate(rows):
        row_id = row.get(key)
        quality_row = {
            column: row.get(column)
            for column in TABLE_QUALITY_COLUMNS[table]
        }
        issues = _row_issues(table, quality_row, references, outlier_bounds)
        missing_values += sum(code == "missing_value" for _, code in issues)
        validation_errors += sum(
            code not in {"missing_value", "statistical_outlier"}
            for _, code in issues
        )
        if row_id in duplicate_keys:
            issues.append((key, "duplicate_record"))
        if any(code != "statistical_outlier" for _, code in issues):
            invalid_rows.add(index)
        for column, code in issues:
            issue_counts[code] += 1
            if len(samples) < sample_limit:
                samples.append({"record_id": row_id, "column": column, "code": code})

    total = len(rows)
    invalid_count = len(invalid_rows)
    return {
        "table": table,
        "total_records": total,
        "invalid_records": invalid_count,
        "missing_values": missing_values,
        "duplicates": sum(count - 1 for count in key_counts.values() if count > 1),
        "validation_errors": validation_errors,
        "outliers": issue_counts["statistical_outlier"],
        "quality_score": round(100 * (total - invalid_count) / total, 2) if total else 100.0,
        "issue_breakdown": dict(issue_counts),
        "sample_issues": samples,
    }


def build_data_quality_report(connection, sample_limit: int = 8) -> dict:
    rows_by_table = _collect_rows(connection)
    references = _table_reference_ids(rows_by_table)
    report_tables = [
        _summarize_table(table, rows_by_table[table], references, sample_limit)
        for table in WAREHOUSE_TABLES
    ]
    record_total = sum(item["total_records"] for item in report_tables)
    invalid_total = sum(item["invalid_records"] for item in report_tables)
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "total_records": record_total,
        "quality_score": round(100 * (record_total - invalid_total) / record_total, 2) if record_total else 100.0,
        "invalid_records": invalid_total,
        "tables": report_tables,
    }


def get_data_quality_report(sample_limit: int = 8) -> dict:
    with connect_warehouse() as connection:
        return build_data_quality_report(connection, sample_limit=sample_limit)


    