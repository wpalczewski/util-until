"""Small helpers around demoparser2 that return Polars frames."""

import polars as pl
from demoparser2 import DemoParser


def read_event(
    parser: DemoParser, name: str, empty_schema: dict[str, pl.DataType], **kwargs: list[str]
) -> pl.DataFrame:
    """parse_event as Polars.

    demoparser2 returns an empty list when the event never happened in the demo; then we return an
    empty frame with empty_schema so later selects and joins still work.
    kwargs are passed through (player=[...] / other=[...] props to attach to the event).
    """
    result = parser.parse_event(name, **kwargs)
    if isinstance(result, list):
        return pl.DataFrame(schema=empty_schema)
    return pl.from_pandas(result)
