from pathlib import Path

import polars as pl
import pytest

from parser_py.contract import ContractError, check_file, conform, write_parquet

SCHEMA = {
    "name": "example",
    "schema_version": "1",
    "columns": [
        {"name": "id", "type": "int32", "nullable": False},
        {"name": "label", "type": "string", "nullable": True},
    ],
}


def test_conform_orders_and_casts_columns() -> None:
    df = pl.DataFrame({"extra": [1], "label": ["a"], "id": [5]})

    out = conform(df, SCHEMA)

    assert out.schema == pl.Schema({"id": pl.Int32, "label": pl.String})


def test_conform_rejects_missing_column() -> None:
    with pytest.raises(ContractError, match="missing columns"):
        conform(pl.DataFrame({"id": [1]}), SCHEMA)


def test_conform_rejects_null_in_non_nullable_column() -> None:
    with pytest.raises(ContractError, match="non-nullable"):
        conform(pl.DataFrame({"id": [None], "label": ["a"]}), SCHEMA)


def test_written_file_passes_contract_check(tmp_path: Path) -> None:
    path = tmp_path / "example.parquet"

    write_parquet(pl.DataFrame({"id": [1, 2], "label": ["a", None]}), SCHEMA, path)

    assert check_file(path, SCHEMA) == []


def test_contract_check_reports_wrong_version(tmp_path: Path) -> None:
    path = tmp_path / "example.parquet"
    write_parquet(pl.DataFrame({"id": [1], "label": ["a"]}), SCHEMA, path)

    problems = check_file(path, {**SCHEMA, "schema_version": "2"})

    assert problems and "schema_version" in problems[0]
