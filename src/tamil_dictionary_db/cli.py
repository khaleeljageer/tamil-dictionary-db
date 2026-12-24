"""Command line interface. Exit codes: 0 success, 2 bad input, 3 acquisition, 4 processing,
5 validation."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .acquire import AcquireError, discover, fetch, get_snapshot
from .build import ValidationError, build
from .pilot import run_pilot
from .xml_reader import DumpError, read_pages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tamil-dictionary-db")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("discover", help="print the latest completed snapshot")
    p = commands.add_parser("fetch", help="download and verify a snapshot")
    p.add_argument("--date", required=True, help="YYYYMMDD")
    p.add_argument("--cache", type=Path, required=True)
    p = commands.add_parser("inventory", help="report page layouts")
    p.add_argument("--dump", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p = commands.add_parser("build", help="build the JSONL and SQLite dictionary")
    p.add_argument("--dump", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
        if args.command == "discover":
            print(json.dumps(asdict(discover()), indent=2))
        elif args.command == "fetch":
            snapshot = get_snapshot(args.date)
            if snapshot is None:
                raise AcquireError(f"{args.date}: snapshot is not complete")
            print(fetch(snapshot, args.cache))
        else:
            if not args.dump.is_file():
                print(f"error: no such file: {args.dump}", file=sys.stderr)
                return 2
            if args.command == "inventory":
                run_pilot(read_pages(args.dump), args.out)
            else:
                print(json.dumps(build(args.dump, args.out), ensure_ascii=False, indent=2))
    except AcquireError as e:
        print(f"error: {e}", file=sys.stderr)
        return 3
    except ValidationError as e:
        print(f"error: {e}", file=sys.stderr)
        return 5
    except (DumpError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 4
    return 0
