# Bastion

Keeps the software on your Mac up to date on a schedule you choose.

* Updates Homebrew apps & tools, App Store apps, npm & pipx packages.
* Checks developer tools for known security flaws first & holds back any update whose new version has one.
* Never closes your apps, never asks for a password, never restarts your Mac.

> **Status:** early work. The core pieces (settings, saved state, lock, schedule) are built. Updating, the security check & the menu are not yet.

## Use

```sh
bastion            # open the menu
bastion run        # update if a run is due (launchd runs this every hour & at login)
bastion run --now  # update now
bastion install    # start Bastion every hour & at login
bastion uninstall  # stop that
```

## Develop

Needs macOS & [uv](https://docs.astral.sh/uv/).

```sh
uv sync            # install
uv run pytest      # tests
uv run ruff check  # lint
```

## Docs

* [FEATURES.md](docs/FEATURES.md): what Bastion does.
* [ARCHITECTURE.md](docs/ARCHITECTURE.md): how it works & what every file does.
