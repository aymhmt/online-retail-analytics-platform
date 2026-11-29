
import os
import re
import sqlite3
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(
    os.getenv(
        "VEGA_WAREHOUSE_PATH",
        str(PROJECT_ROOT / "data" / "processed" / "veri_ambari.db"),
    )
).expanduser()
MAX_ROWS = 200
TIMEOUT_SEC = 5

ENUM_COLUMNS = {
    "dim_musteri": ["segment", "sehir"],
    "dim_hesap": ["hesap_turu", "durum"],
    "fact_islem": ["islem_turu", "kanal"],
    "fact_gider": ["kategori", "onaylayan"],
}

SCHEMA_DOC = """
SQLite veri ambari. Tablolar:

dim_musteri(musteri_id, ad_soyad, eposta, telefon, sehir, segment, kayit_tarihi)
dim_hesap(hesap_id, musteri_id, hesap_turu, bakiye, acilis_tarihi, durum)
dim_departman(departman_id, departman_adi)
fact_islem(islem_id, hesap_id, islem_tarihi, tutar, islem_turu, kanal, aciklama)
fact_gider(gider_id, departman_id, tarih, kategori, tutar, aciklama, onaylayan,
           tutar_gecerli_mi, tarih_gecerli_mi)

Iliskiler:
- fact_islem.hesap_id  -> dim_hesap.hesap_id
- dim_hesap.musteri_id -> dim_musteri.musteri_id
- fact_gider.departman_id -> dim_departman.departman_id
(Islemden musteriye gitmek icin dim_hesap uzerinden JOIN gerekir.)

Kurallar:
- Sadece tek bir SELECT (veya WITH ... SELECT) yaz. Baska hicbir sey yazma.
- fact_gider'de tutar veya tarih analizi yapiyorsan
  tutar_gecerli_mi = 1 ve tarih_gecerli_mi = 1 filtresini ekle.
- Tarih islemleri icin SQLite fonksiyonlari kullan: strftime('%Y-%m', islem_tarihi), date(...).
- fact_gider.tarih TEXT'tir, strftime ile kullanmadan once formatini dusun.
- Sonuc cok satir donebilirse ORDER BY + LIMIT kullan.
- Sadece SQL dondur, aciklama ekleme.
""".strip()


def _authorizer(action, arg1, arg2, dbname, source):
    """SQLite seviyesinde salt-okunur zorlamasi: SELECT/READ/FUNCTION/RECURSIVE disinda her sey reddedilir."""
    allowed = {21, 20, 31, 33}  # SELECT, READ, FUNCTION, RECURSIVE
    return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(f"{DB_PATH.resolve().as_uri()}?mode=ro", uri=True)
    conn.set_authorizer(_authorizer)
    return conn


def _clean_sql(text: str) -> str:
    text = re.sub(r"^```(?:sql)?", "", text.strip(), flags=re.MULTILINE)
    text = re.sub(r"```$", "", text, flags=re.MULTILINE).strip()
    return text.rstrip(";").strip()


def _validate(sql: str) -> None:
    if ";" in sql:
        raise ValueError("Birden fazla ifade yasak.")
    if not re.match(r"^\s*(select|with)\b", sql, re.IGNORECASE):
        raise ValueError("Sadece SELECT sorgularina izin var.")


def _enum_hints() -> str:
    """Kategorik sutunlardaki gercek degerleri okuyup modele verir (uydurma deger yazmasini onler)."""
    lines = []
    with _connect() as conn:
        for table, cols in ENUM_COLUMNS.items():
            for col in cols:
                try:
                    rows = conn.execute(
                        f"SELECT DISTINCT {col} FROM {table} WHERE {col} IS NOT NULL LIMIT 30"
                    ).fetchall()
                except sqlite3.Error:
                    continue
                vals = [str(r[0]) for r in rows]
                lines.append(f"- {table}.{col}: {vals}")
    return "Sutunlardaki gercek degerler:\n" + "\n".join(lines)


def run_query(sql: str):
    _validate(sql)
    wrapped = f"SELECT * FROM ({sql}) LIMIT {MAX_ROWS}"
    deadline = time.time() + TIMEOUT_SEC
    conn = _connect()
    conn.set_progress_handler(lambda: 1 if time.time() > deadline else 0, 10000)
    try:
        cur = conn.execute(wrapped)
        cols = [d[0] for d in cur.description]
        return cols, cur.fetchall()
    finally:
        conn.close()


class SQLAgent:
    def __init__(self, llm):
        """llm: callable(system: str, user: str) -> str"""
        self.llm = llm
        self.system = SCHEMA_DOC + "\n\n" + _enum_hints()

    def generate_sql(self, question: str, error: str | None = None, prev_sql: str | None = None) -> str:
        user = f"Soru: {question}"
        if error:
            user += f"\n\nOnceki SQL hata verdi.\nSQL: {prev_sql}\nHata: {error}\nDuzeltilmis SQL yaz."
        return _clean_sql(self.llm(self.system, user))

    def ask(self, question: str) -> dict:
        sql = self.generate_sql(question)
        try:
            cols, rows = run_query(sql)
        except Exception as e:  # bir kez kendini duzeltmeyi dene
            sql = self.generate_sql(question, error=str(e), prev_sql=sql)
            cols, rows = run_query(sql)

        preview = [dict(zip(cols, r)) for r in rows[:50]]
        cevap = self.llm(
            "Sen bir finans veri analistisin. Turkce, kisa ve net cevap ver. "
            "Sadece verilen sonuca dayan, rakam uydurma.",
            f"Soru: {question}\nSQL: {sql}\nSonuc ({len(rows)} satir, ilk 50): {preview}",
        )
        return {"sql": sql, "kolonlar": cols, "satirlar": rows, "cevap": cevap}