"""Read parsed Parquet tables for a match from S3."""

import io
import uuid
from typing import Any

import pyarrow.compute as pc
import pyarrow.parquet as pq
from botocore.client import BaseClient


def parquet_key(match_id: uuid.UUID, table: str) -> str:
    return f"matches/{match_id}/{table}.parquet"


def read_parquet_rows(
    s3: BaseClient,
    bucket: str,
    match_id: uuid.UUID,
    table: str,
    *,
    columns: list[str] | None = None,
    round_number: int | None = None,
) -> list[dict[str, Any]]:
    """Download a match Parquet table from S3 and return rows as dicts."""
    response = s3.get_object(Bucket=bucket, Key=parquet_key(match_id, table))
    buf = io.BytesIO(response["Body"].read())
    # When filtering by round, ensure 'round' is read even if not in `columns`.
    read_cols = columns
    if columns is not None and round_number is not None and "round" not in columns:
        read_cols = [*columns, "round"]

    pa_table = pq.read_table(buf, columns=read_cols)
    if round_number is not None:
        pa_table = pa_table.filter(pc.equal(pa_table["round"], round_number))
        if columns is not None and "round" not in columns:
            pa_table = pa_table.select(columns)

    return pa_table.to_pylist()
