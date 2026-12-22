"""End-to-end check on a FACEIT demo (no grenade_thrown event, pre-match round before
begin_new_match). Skipped when the demo is not available (e.g. in CI).

Expected values were counted from the demo's own events (weapon_fire, round_end, player_blind).
"""

import os
from pathlib import Path

import polars as pl
import pytest
from demoparser2 import DemoParser

from parser_py.cli import main
from parser_py.contract import check_file, load_schema

REPO_ROOT = Path(__file__).resolve().parents[3]
DEMO = Path(
    os.environ.get(
        "FACEIT_DEMO_PATH",
        REPO_ROOT / "data/demos/1-19ccd7ce-9fb8-4c1e-86f3-842f94a0dafe-1-1.dem",
    )
)

pytestmark = pytest.mark.skipif(not DEMO.exists(), reason=f"demo not found: {DEMO}")


@pytest.fixture(scope="module")
def match_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("matches")
    assert main([str(DEMO), "--out", str(out), "--match-id", "faceit"]) == 0
    return out / "faceit"


def test_files_match_contract(match_dir: Path) -> None:
    for path in sorted(match_dir.glob("*.parquet")):
        assert check_file(path, load_schema(path.stem)) == []


def test_pre_match_round_is_dropped(match_dir: Path) -> None:
    rounds = pl.read_parquet(match_dir / "rounds.parquet")

    assert rounds["round"].to_list() == list(range(1, 23))
    assert dict(rounds["winner"].value_counts().rows()) == {"CT": 13, "T": 9}


def test_grenades_found_without_grenade_thrown(match_dir: Path) -> None:
    grenades = pl.read_parquet(match_dir / "grenades.parquet")
    counts = dict(grenades["grenade_type"].value_counts().rows())

    # weapon_fire counts in this demo, without its one decoy.
    assert counts == {"flash": 69, "smoke": 91, "he": 74, "incendiary": 53, "molotov": 30}


def test_flash_blinds_equal_player_blind_events(match_dir: Path) -> None:
    blinds = pl.read_parquet(match_dir / "flash_blinds.parquet")
    events = pl.from_pandas(DemoParser(str(DEMO)).parse_event("player_blind"))
    expected = events.select(
        tick=pl.col("tick").cast(pl.Int32), steamid=pl.col("user_steamid").cast(pl.String)
    )

    assert sorted(blinds.select("tick", "steamid").rows()) == sorted(expected.rows())


def test_economy_has_every_player_in_every_round(match_dir: Path) -> None:
    assert pl.read_parquet(match_dir / "economy.parquet").height == 22 * 10
