"""Load Parquet contracts from contracts/parquet and enforce them when writing and reading files."""

import json
import os
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

# src/parser_py/contract.py -> parents[4] is the repository root.
DEFAULT_CONTRACTS_DIR = Path(__file__).resolve().parents[4] / "contracts" / "parquet"

POLARS_TYPES: dict[str, pl.DataType] = {
    "int32": pl.Int32(),
    "float32": pl.Float32(),
    "string": pl.String(),
    "bool": pl.Boolean(),
}


class ContractError(ValueError):
    """Data does not match its contract."""


def load_schema(name: str) -> dict:
    contracts_dir = Path(os.environ.get("CONTRACTS_DIR", DEFAULT_CONTRACTS_DIR))
    return json.loads((contracts_dir / f"{name}.schema.json").read_text())


def conform(df: pl.DataFrame, schema: dict) -> pl.DataFrame:
    """Return df with exactly the contract's columns, in order and types; raise if it cannot."""
    columns = schema["columns"]
    missing = [c["name"] for c in columns if c["name"] not in df.columns]
    if missing:
        raise ContractError(f"{schema['name']}: missing columns {missing}")

    out = df.select(pl.col(c["name"]).cast(POLARS_TYPES[c["type"]]) for c in columns)
    with_nulls = [c["name"] for c in columns if not c["nullable"] and out[c["name"]].null_count()]
    if with_nulls:
        raise ContractError(f"{schema['name']}: nulls in non-nullable columns {with_nulls}")
    return out


def write_parquet(df: pl.DataFrame, schema: dict, path: Path) -> None:
    table = conform(df, schema).to_arrow()
    table = table.replace_schema_metadata({"schema_version": schema["schema_version"]})
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path)


def check_file(path: Path, schema: dict) -> list[str]:
    """Contract test for a written file: returns a list of problems (empty = valid)."""
    table = pq.read_table(path)
    problems = []
    metadata = table.schema.metadata or {}
    version = metadata.get(b"schema_version", b"").decode()
    if version != schema["schema_version"]:
        problems.append(f"schema_version is {version!r}, expected {schema['schema_version']!r}")

    expected = [(c["name"], POLARS_TYPES[c["type"]]) for c in schema["columns"]]
    actual = list(pl.from_arrow(table).schema.items())
    if actual != expected:
        problems.append(f"columns {actual} != contract {expected}")
    else:
        df = pl.from_arrow(table)
        for c in schema["columns"]:
            if not c["nullable"] and df[c["name"]].null_count():
                problems.append(f"nulls in non-nullable column {c['name']}")
    return problems
