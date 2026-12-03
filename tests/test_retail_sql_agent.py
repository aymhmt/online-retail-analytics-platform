import sqlite3

import pytest

from scripts import retail_sql_agent


def test_read_only_query_is_limited_and_returns_columns(tmp_path, monkeypatch):
    database_path = tmp_path / "retail.db"
    with sqlite3.connect(database_path) as connection:
        connection.execute("CREATE TABLE products (product_id TEXT)")
        connection.executemany(
            "INSERT INTO products VALUES (?)",
            [(str(index),) for index in range(250)],
        )
    monkeypatch.setattr(retail_sql_agent, "WAREHOUSE_PATH", database_path)

    columns, rows = retail_sql_agent.run_query(
        "SELECT product_id FROM products ORDER BY product_id"
    )

    assert columns == ["product_id"]
    assert len(rows) == retail_sql_agent.MAX_ROWS


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM dim_customer",
        "SELECT 1; DROP TABLE dim_customer",
    ],
)
def test_sql_agent_rejects_non_select_or_multiple_statements(sql):
    with pytest.raises(ValueError):
        retail_sql_agent._validate(sql)
