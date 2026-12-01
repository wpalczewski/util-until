"""Command line entry point: parse a demo into contract Parquet files.

Usage: parse DEMO [--out DIR] [--match-id ID]
Writes DIR/{match_id}/{rounds,events,players,ticks,grenades,grenade_paths}.parquet.
"""

import argparse
import time
from pathlib import Path

from demoparser2 import DemoParser

from parser_py.contract import load_schema, write_parquet
from parser_py.events import extract_events
from parser_py.grenades import extract_grenades
from parser_py.players import extract_players_and_ticks
from parser_py.rounds import assign_round, extract_rounds


def main(argv: list[str] | None = None) -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("demo", type=Path, help="path to a .dem file")
    args.add_argument("--out", type=Path, default=Path("data/matches"), help="output directory")
    args.add_argument("--match-id", help="defaults to the demo file name without extension")
    opts = args.parse_args(argv)

    match_id = opts.match_id or opts.demo.name.removesuffix(".dem")
    match_dir = opts.out / match_id
    started = time.perf_counter()

    parser = DemoParser(str(opts.demo))
    rounds = extract_rounds(parser)
    events = assign_round(extract_events(parser), "tick", rounds)
    players, ticks = extract_players_and_ticks(parser, rounds)
    grenades, paths = extract_grenades(parser)
    grenades = assign_round(grenades, "throw_tick", rounds).sort("grenade_id")

    tables = {
        "rounds": rounds,
        "events": events,
        "players": players,
        "ticks": ticks,
        "grenades": grenades,
        "grenade_paths": paths,
    }
    for name, df in tables.items():
        write_parquet(df, load_schema(name), match_dir / f"{name}.parquet")
        print(f"{name}: {df.height} rows -> {match_dir / f'{name}.parquet'}")

    print(f"done in {time.perf_counter() - started:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
