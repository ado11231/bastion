"""Entry point: reads the command and hands it to the right part of Bastion."""

from __future__ import annotations

import argparse
import logging
import sys

from bastion.store.paths import Paths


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


def start_logging(paths: Paths) -> None:
    """Write the full details of every run to the log file."""
    paths.log.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=paths.log,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    command = args.command or "menu"
    paths = Paths.default()

    if command == "run":
        # Imported here so opening the menu does not load every source.
        from bastion import runner

        start_logging(paths)
        if args.list_only:
            runner.refresh_package_list(paths)
        else:
            runner.run(paths, force=args.now)
        return 0

    if command == "menu":
        from bastion.menu.app import BastionApp

        BastionApp(paths).run()
        return 0

    if command == "install":
        from bastion.launchd import agent

        result = agent.install(paths)
        if not result.ok:
            print(f"could not start Bastion: {result.stderr.strip()}", file=sys.stderr)
            return 1
        print("Bastion will check for updates every hour and at login.")
        return 0

    # The only command left is uninstall.
    from bastion.launchd import agent

    agent.uninstall()
    print("Bastion will no longer start on its own. Your settings are kept.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
