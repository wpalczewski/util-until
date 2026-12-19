"""Command line entry point: parse a demo into contract Parquet files.

Usage: parse DEMO [--out DIR] [--match-id ID]
Writes DIR/{match_id}/{name}.parquet for every contract table (rounds, events, ticks, damage...).
"""

import argparse
import time
from pathlib import Path

from parser_py.pipeline import parse_demo


def main(argv: list[str] | None = None) -> int:
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("demo", type=Path, help="path to a .dem file")
    args.add_argument("--out", type=Path, default=Path("data/matches"), help="output directory")
    args.add_argument("--match-id", help="defaults to the demo file name without extension")
    opts = args.parse_args(argv)

    match_id = opts.match_id or opts.demo.name.removesuffix(".dem")
    match_dir = opts.out / match_id
    started = time.perf_counter()

    rows = parse_demo(opts.demo, match_dir)
    for name, count in rows.items():
        print(f"{name}: {count} rows -> {match_dir / f'{name}.parquet'}")

    print(f"done in {time.perf_counter() - started:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
