"""End-to-end check on a real pro demo. Skipped when the demo is not available (e.g. in CI).

Expected values were counted from the demo's own grenade_thrown events
(see notebooks/01_first_demo.ipynb). Replace with tests/fixtures once our own short demo exists.
"""

import os
from pathlib import Path

import polars as pl
import pytest

from parser_py.cli import main
from parser_py.contract import check_file, load_schema

REPO_ROOT = Path(__file__).resolve().parents[3]
DEMO = Path(os.environ.get("DEMO_PATH", REPO_ROOT / "data/demos/vitality-vs-mouz-m1-mirage.dem"))

TABLES = (
    "rounds",
    "events",
    "players",
    "ticks",
    "grenades",
    "grenade_paths",
    "damage",
    "flash_blinds",
    "economy",
)

pytestmark = pytest.mark.skipif(not DEMO.exists(), reason=f"demo not found: {DEMO}")


@pytest.fixture(scope="module")
def match_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("matches")
    assert main([str(DEMO), "--out", str(out), "--match-id", "m1"]) == 0
    return out / "m1"


def test_files_match_contract(match_dir: Path) -> None:
    for name in TABLES:
        assert check_file(match_dir / f"{name}.parquet", load_schema(name)) == []


def test_every_grenade_thrown_event_becomes_one_grenade(match_dir: Path) -> None:
    grenades = pl.read_parquet(match_dir / "grenades.parquet")
    counts = dict(grenades["grenade_type"].value_counts().rows())

    assert counts == {"flash": 137, "smoke": 136, "he": 91, "incendiary": 59, "molotov": 41}


def test_smoke_he_flash_always_detonate(match_dir: Path) -> None:
    grenades = pl.read_parquet(match_dir / "grenades.parquet")
    undetonated = grenades.filter(
        pl.col("grenade_type").is_in(["smoke", "he", "flash"]) & pl.col("detonate_tick").is_null()
    )

    assert undetonated.height == 0


def test_rounds_cover_the_whole_match(match_dir: Path) -> None:
    rounds = pl.read_parquet(match_dir / "rounds.parquet")

    assert rounds["round"].to_list() == list(range(1, 22))
    assert dict(rounds["winner"].value_counts().rows()) == {"T": 6, "CT": 15}


def test_events_counts_match_demo_events(match_dir: Path) -> None:
    events = pl.read_parquet(match_dir / "events.parquet")
    counts = dict(events["event_type"].value_counts().rows())

    assert counts == {"kill": 143, "bomb_planted": 10, "bomb_defused": 4, "bomb_exploded": 2}
    assert events["round"].null_count() == 0


def test_every_grenade_has_a_round(match_dir: Path) -> None:
    grenades = pl.read_parquet(match_dir / "grenades.parquet")

    assert grenades["round"].null_count() == 0


def test_players_are_two_teams_of_five(match_dir: Path) -> None:
    players = pl.read_parquet(match_dir / "players.parquet")

    assert dict(players["team_name"].value_counts().rows()) == {"Vitality": 5, "MOUZ": 5}


def test_every_round_has_five_players_per_side(match_dir: Path) -> None:
    ticks = pl.read_parquet(match_dir / "ticks.parquet")
    per_side = ticks.group_by("round", "side").agg(pl.col("steamid").n_unique())

    assert per_side.height == 21 * 2
    assert per_side["steamid"].unique().to_list() == [5]
    assert (ticks["tick"] % 8).max() == 0


def test_damage_has_every_player_hurt_event(match_dir: Path) -> None:
    assert pl.read_parquet(match_dir / "damage.parquet").height == 550


def test_flash_blinds_match_flash_duration_changes(match_dir: Path) -> None:
    # flash_duration changes on detonation ticks. Two flashes share tick 85361: its 3 blinds
    # appear once, without grenade_id.
    blinds = pl.read_parquet(match_dir / "flash_blinds.parquet")

    assert blinds.height == 246
    assert blinds.filter(pl.col("grenade_id").is_null())["tick"].unique().to_list() == [85361]


def test_every_started_fire_has_a_burn_end(match_dir: Path) -> None:
    fires = pl.read_parquet(match_dir / "grenades.parquet").filter(
        pl.col("grenade_type").is_in(["molotov", "incendiary"])
        & pl.col("detonate_tick").is_not_null()
    )

    assert fires.height > 0
    assert fires["burn_end_tick"].null_count() == 0
    assert (fires["burn_end_tick"] > fires["detonate_tick"]).all()
