"""Entry point: reads the command and hands it to the right part of Bastion."""

from __future__ import annotations

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bastion", description="Keeps your Mac up to date.")
    commands = parser.add_subparsers(dest="command")

    commands.add_parser("menu", help="open the menu (the default)")

    run = commands.add_parser("run", help="check for and install updates if a run is due")
    run.add_argument("--now", action="store_true", help="run even if not due (Update now)")
    run.add_argument("--list-only", action="store_true", help="only refresh packages.json")

    commands.add_parser("install", help="start Bastion every hour and at login")
    commands.add_parser("uninstall", help="stop Bastion starting on its own")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    command = args.command or "menu"
    print(f"bastion {command}: not built yet", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
