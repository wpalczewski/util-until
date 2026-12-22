"""Whole demo -> nine contract Parquet files. Shared by the CLI and the worker."""

from pathlib import Path

from demoparser2 import DemoParser

from parser_py.contract import load_schema, write_parquet
from parser_py.damage import extract_damage
from parser_py.economy import extract_economy
from parser_py.events import extract_events
from parser_py.flashes import extract_flash_blinds
from parser_py.grenades import extract_grenades
from parser_py.players import extract_players_and_ticks
from parser_py.rounds import assign_round, extract_rounds

SUPPORTED_MAPS = {"de_mirage"}  # MVP scope (ADR-0003)


class UnsupportedMapError(ValueError):
    pass


def check_map(header: dict[str, str]) -> None:
    """header: DemoParser.parse_header(). Raises for maps outside the MVP."""
    map_name = header.get("map_name", "")
    if map_name not in SUPPORTED_MAPS:
        raise UnsupportedMapError(f"unsupported map: {map_name or 'unknown'}")


def parse_demo(demo_path: Path, match_dir: Path) -> dict[str, int]:
    """Write match_dir/{name}.parquet for every contract table; returns rows per table."""
    parser = DemoParser(str(demo_path))
    check_map(parser.parse_header())  # cheap: reads only the header, before the full parse

    rounds = extract_rounds(parser)
    events = assign_round(extract_events(parser), "tick", rounds)
    players, ticks = extract_players_and_ticks(parser, rounds)
    grenades, paths = extract_grenades(parser)
    grenades = assign_round(grenades, "throw_tick", rounds).sort("grenade_id")
    damage = assign_round(extract_damage(parser), "tick", rounds)
    flash_blinds = assign_round(extract_flash_blinds(parser, grenades), "tick", rounds)
    economy = extract_economy(parser, rounds)

    tables = {
        "rounds": rounds,
        "events": events,
        "players": players,
        "ticks": ticks,
        "grenades": grenades,
        "grenade_paths": paths,
        "damage": damage,
        "flash_blinds": flash_blinds,
        "economy": economy,
    }
    for name, df in tables.items():
        write_parquet(df, load_schema(name), match_dir / f"{name}.parquet")
    return {name: df.height for name, df in tables.items()}
