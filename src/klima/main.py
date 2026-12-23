"""Command line entry point."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from klima import __version__, paths
from klima.app import MAX_COMPARE, KlimaApp, set_up_logging
from klima.config import Settings, clamp_refresh, load_settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="klima",
        description=(
            "Weather for your terminal. Name one city to open it, several to compare "
            "them, or none to start at the prompt."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--config", type=Path, help=f"settings file (default: {paths.config_file()})"
    )
    parser.add_argument("--theme", help="theme name, for example amber, phosphor or nord")
    parser.add_argument("--units", choices=("metric", "imperial"))
    parser.add_argument(
        "--refresh-minutes",
        type=int,
        metavar="N",
        help="minutes between automatic refreshes (1 to 720, default 30)",
    )
    parser.add_argument("--debug", action="store_true", help=f"write a log to {paths.log_file()}")
    parser.add_argument(
        "locations",
        nargs="*",
        metavar="CITY",
        help=f'city names, up to {MAX_COMPARE}; "Portland, Maine" narrows by region',
    )
    return parser


def resolve(args: argparse.Namespace) -> tuple[Settings, list[str]]:
    """Combine the settings file with the command line, which wins."""
    settings = load_settings(args.config.expanduser() if args.config else None)
    if args.theme:
        settings.theme = args.theme
    if args.units:
        settings.units = args.units
    if args.refresh_minutes is not None:
        settings.refresh_minutes = clamp_refresh(args.refresh_minutes)
    locations = [name.strip() for name in args.locations if name.strip()]
    return settings, locations or settings.locations


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.debug:
        set_up_logging(paths.log_file())
    settings, locations = resolve(args)
    KlimaApp(settings, locations).run()


if __name__ == "__main__":
    main()
