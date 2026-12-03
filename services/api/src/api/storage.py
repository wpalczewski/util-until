"""S3 storage (RustFS locally): one bucket, raw demos under demos/, parser output under matches/."""

import uuid
from functools import cache

import boto3
from botocore.client import BaseClient, Config
from botocore.exceptions import ClientError

from api.config import get_settings


@cache
def get_s3_client() -> BaseClient:
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name="us-east-1",  # RustFS ignores it, boto3 requires one
        # bucket in the path (host/bucket/key), not in the hostname (bucket.host/key)
        config=Config(s3={"addressing_style": "path"}),
    )


def ensure_bucket(client: BaseClient, bucket: str) -> None:
    """Create the bucket on first start; do nothing if it already exists."""
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError:
        client.create_bucket(Bucket=bucket)


def demo_key(match_id: uuid.UUID) -> str:
    return f"demos/{match_id}.dem"
