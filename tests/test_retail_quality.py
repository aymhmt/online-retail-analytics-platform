import sqlite3

from api.services.retail_quality import build_data_quality_report


def test_quality_score_counts_duplicate_dimension_keys():
    with sqlite3.connect(":memory:") as connection:
        connection.executescript(
            """
            CREATE TABLE dim_customer (customer_id TEXT, country TEXT);
            CREATE TABLE dim_product (product_id TEXT, description TEXT);
            CREATE TABLE dim_invoice (
                invoice_no TEXT, customer_id TEXT, invoice_date TEXT,
                country TEXT, is_cancellation INTEGER
            );
            CREATE TABLE fact_sales_line (
                line_id INTEGER, invoice_no TEXT, product_id TEXT, quantity REAL,
                unit_price_gbp REAL, line_total_gbp REAL
            );
            CREATE TABLE dataset_metadata (
                dataset_name TEXT, source_url TEXT, doi TEXT, license TEXT,
                attribution TEXT, archive_sha256 TEXT
            );
            INSERT INTO dim_customer VALUES ('1', 'UK'), ('1', 'UK');
            INSERT INTO dim_product VALUES ('P1', 'Product');
            INSERT INTO dim_invoice VALUES ('I1', '1', '2011-01-01', 'UK', 0);
            INSERT INTO fact_sales_line VALUES (1, 'I1', 'P1', 1, 2, 2);
            INSERT INTO dataset_metadata VALUES ('Retail', 'source', 'doi', 'license', 'credit', 'hash');
            """
        )

        report = build_data_quality_report(connection)

    customer_table = next(row for row in report["tables"] if row["table"] == "dim_customer")
    assert customer_table["duplicates"] == 1
    assert customer_table["quality_score"] == 50.0
    assert report["invalid_records"] == 0
    assert report["duplicate_records"] == 1
    assert report["quality_issues"] == 1
