import pytest

from parser_py.pipeline import UnsupportedMapError, check_map
from parser_py.worker import describe_error


def test_check_map_accepts_mirage() -> None:
    check_map({"map_name": "de_mirage"})


def test_check_map_rejects_other_maps() -> None:
    with pytest.raises(UnsupportedMapError, match="unsupported map: de_cache"):
        check_map({"map_name": "de_cache"})


def test_check_map_rejects_missing_map_name() -> None:
    with pytest.raises(UnsupportedMapError, match="unknown"):
        check_map({})


def test_describe_error() -> None:
    PanicException = type("PanicException", (BaseException,), {})  # stand-in for pyo3's class

    assert describe_error(UnsupportedMapError("unsupported map: de_cache")) == (
        "unsupported map: de_cache"
    )
    assert describe_error(PanicException("index out of range")).startswith(
        "demo file is corrupted or not a CS2 demo"
    )
    # demoparser2's own error class lives in a module called "DemoParser"
    DemoParserError = type("Exception", (Exception,), {"__module__": "DemoParser"})
    assert describe_error(DemoParserError("UnknownFile")).startswith(
        "demo file is corrupted or not a CS2 demo"
    )
    assert describe_error(KeyError("x")) == "internal error: KeyError: 'x'"
