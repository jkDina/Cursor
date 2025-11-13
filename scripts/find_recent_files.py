#!/usr/bin/env python3

"""List files that were modified within a recent time window."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timedelta
from typing import Iterable, List, Tuple


def positive_float(value: str) -> float:
    """Return a positive float parsed from *value* or raise an argparse error."""
    try:
        parsed = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid float value: {value!r}") from exc

    if parsed < 0:
        raise argparse.ArgumentTypeError(f"value must be >= 0: {value!r}")

    return parsed


def create_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="List files that were modified within a recent time window.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Root directory to scan (default: current working directory).",
    )
    parser.add_argument(
        "--days",
        type=positive_float,
        default=0,
        help="Look back this many days (default: 0).",
    )
    parser.add_argument(
        "--hours",
        type=positive_float,
        default=24,
        help="Look back this many hours (default: 24).",
    )
    parser.add_argument(
        "--minutes",
        type=positive_float,
        default=0,
        help="Look back this many minutes (default: 0).",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=0,
        help="Limit the number of results (0 means no limit).",
    )
    parser.add_argument(
        "--absolute-paths",
        action="store_true",
        help="Print absolute paths instead of paths relative to the root.",
    )
    parser.add_argument(
        "--show-hidden",
        action="store_true",
        help="Include hidden files and directories in the results.",
    )

    return parser


def guard_directory(path: str) -> str:
    """Ensure *path* exists and is a directory."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"path does not exist: {path}")
    if not os.path.isdir(path):
        raise NotADirectoryError(f"path is not a directory: {path}")
    return os.path.abspath(path)


def iter_files(root: str, include_hidden: bool) -> Iterable[str]:
    """Yield file paths under *root*, optionally skipping hidden entries."""
    def on_error(err: OSError) -> None:
        print(f"Warning: {err}", file=sys.stderr)

    for dirpath, dirnames, filenames in os.walk(root, onerror=on_error):
        if not include_hidden:
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            filenames = [f for f in filenames if not f.startswith(".")]
        for filename in filenames:
            yield os.path.join(dirpath, filename)


def collect_recent_files(
    root: str,
    cutoff: datetime,
    include_hidden: bool,
) -> List[Tuple[float, str]]:
    """Return (mtime, path) for files modified since *cutoff*."""
    recent: List[Tuple[float, str]] = []

    for path in iter_files(root, include_hidden):
        try:
            stat = os.stat(path)
        except OSError as exc:
            print(f"Warning: unable to stat {path!r}: {exc}", file=sys.stderr)
            continue

        if stat.st_mtime >= cutoff.timestamp():
            recent.append((stat.st_mtime, path))

    return recent


def format_results(
    matches: List[Tuple[float, str]],
    root: str,
    absolute_paths: bool,
) -> Iterable[str]:
    """Yield formatted lines for *matches*."""
    for mtime, path in matches:
        timestamp = datetime.fromtimestamp(mtime).isoformat(sep=" ", timespec="seconds")
        display_path = path if absolute_paths else os.path.relpath(path, start=root)
        yield f"{timestamp}  {display_path}"


def main() -> int:
    parser = create_parser()
    args = parser.parse_args()

    lookback = timedelta(days=args.days, hours=args.hours, minutes=args.minutes)
    if lookback.total_seconds() <= 0:
        parser.error("total lookback must be greater than zero")

    try:
        root = guard_directory(args.path)
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        return 1
    except NotADirectoryError as exc:
        print(exc, file=sys.stderr)
        return 1

    cutoff = datetime.now() - lookback
    matches = collect_recent_files(root, cutoff, include_hidden=args.show_hidden)
    matches.sort(key=lambda item: item[0], reverse=True)

    if args.max_results > 0:
        matches = matches[: args.max_results]

    if not matches:
        print("No files were modified within the given time window.")
        return 0

    for line in format_results(matches, root, args.absolute_paths):
        print(line)

    return 0


if __name__ == "__main__":
    sys.exit(main())
