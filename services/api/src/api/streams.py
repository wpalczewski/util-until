"""Redis Streams producer. Message format: contracts/messages/parse.schema.json."""

import uuid
from functools import cache

from redis import Redis

from api.config import get_settings

PARSE_STREAM = "parse"
MESSAGE_SCHEMA_VERSION = "1"


@cache
def get_redis() -> Redis:
    # decode_responses: return str instead of bytes
    return Redis.from_url(get_settings().redis_url, decode_responses=True)


def enqueue_parse(redis: Redis, match_id: uuid.UUID, demo_key: str) -> str:
    """Append a parse job to the stream (XADD); returns the entry id Redis assigned."""
    return redis.xadd(
        PARSE_STREAM,
        {
            "schema_version": MESSAGE_SCHEMA_VERSION,
            "match_id": str(match_id),
            "demo_key": demo_key,
        },
    )
