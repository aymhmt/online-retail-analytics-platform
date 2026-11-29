from datetime import date

from scripts.generate_synthetic_sources import build_datasets


def test_build_datasets_splits_relational_records_between_sources():
    mysql_source, api_source, expenses = build_datasets(
        customer_count=7,
        account_count=11,
        transaction_count=31,
        expense_count=5,
        seed=17,
        today=date(2026, 10, 7),
    )

    assert len(mysql_source["customers"]) + len(api_source["customers"]) == 7
    assert len(mysql_source["accounts"]) + len(api_source["accounts"]) == 11
    assert len(mysql_source["transactions"]) + len(api_source["transactions"]) == 31
    assert len(expenses) == 5
    assert api_source["expenses"] == []

    for source_name, source in (("mysql", mysql_source), ("api", api_source)):
        customer_ids = {row["customer_id"] for row in source["customers"]}
        account_ids = {row["account_id"] for row in source["accounts"]}
        assert all(row["customer_id"] in customer_ids for row in source["accounts"])
        assert all(row["account_id"] in account_ids for row in source["transactions"])
        assert all(
            (row["customer_id"] <= 4) == (source_name == "mysql")
            for row in source["customers"]
        )


def test_build_datasets_are_deterministic_for_a_seed():
    arguments = {
        "customer_count": 10,
        "account_count": 14,
        "transaction_count": 35,
        "expense_count": 8,
        "seed": 9,
        "today": date(2026, 10, 7),
    }

    first_generation = build_datasets(**arguments)
    second_generation = build_datasets(**arguments)
    assert first_generation == second_generation
