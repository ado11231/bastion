# Architecture

* How Bastion works inside & what every file does.
* What it does: [FEATURES.md](FEATURES.md).

## Contents

* [Overview](#overview)
* [Terms](#terms)
* [Parts](#parts)
* [A Run](#a-run)
* [When To Run](#when-to-run)
* [Sources](#sources)
* [Security Check](#security-check)
* [Menu](#menu)
* [Startup](#startup)
* [Files](#files)
* [Safety](#safety)
* [Problems](#problems)
* [File List](#file-list)
* [Libraries](#libraries)

## Overview

* Bastion is a Python program with two sides: a menu you open & a runner that does the updates.
* The menu only changes the settings file. The runner reads it & does the work.
* macOS wakes the runner every hour & at login. The runner decides if a run is due.

* **Check often, update rarely.** Waking up costs almost nothing. Updating only happens when it is due.
* **Every source works the same way.** Homebrew, the App Store, npm & pipx each answer the same three questions, so the runner treats them all alike.
* **Parts stay separate.** The menu knows nothing about Homebrew or npm. The security check knows nothing about the menu.
* **Save it to a file.** Anything that must last between runs is in a file.

## Terms

| Term | Meaning |
| --- | --- |
| **Runner** | The part that checks for & installs updates. Runs in the background. |
| **Menu** | The screen you open with `bastion`. |
| **Source** | One place packages come from, such as Homebrew or npm. Each has its own file. |
| **launchd** | The part of macOS that starts programs on a timer or at login. |
| **OSV** | A free public list of known flaws that programs can look things up in. |
| **`brew vulns`** | Homebrew's own flaw check. |
| **Lock file** | A file that exists only while a run is going, so a second run knows to stop. |

## Parts

```mermaid
flowchart TD
    Menu["menu<br/>the screens"] --> Config[("config.toml")]
    Config --> Runner["runner<br/>does the updates"]
    Runner --> Sources["sources<br/>brew, mas, npm, pipx"]
    Runner --> Security["security<br/>the flaw check"]
    Runner --> State[("state.json")]

    classDef default stroke:#c97d3a
    linkStyle default stroke:#c97d3a
```

| Part | Job | Never Uses |
| --- | --- | --- |
| **runner** | Runs the steps of an update in order. | `menu` |
| **sources** | Runs brew, mas, npm & pipx & reads what they print. | `menu`, `security` |
| **security** | Looks up flaws & decides what to hold back. | `menu`, `sources` |
| **menu** | The screens. Changes the settings file. | `sources` |
| **store** | Reads & writes all saved files. | everything else |

* The menu shows the package list from a saved file. It never asks Homebrew or npm itself. The runner keeps that file up to date.

## A Run

```mermaid
flowchart TD
    A["Find what has an update"] --> B["Keep only checked packages"]
    B --> C["Check tools for flaws"]
    C --> D["Install, flaw fixes first"]
    D --> E["Delete old downloads"]
    E --> F["Save results & notify"]

    classDef default stroke:#c97d3a
    linkStyle default stroke:#c97d3a
```

* Before any of that, the runner stops right away if any of these is true:

| Check | Stops If |
| --- | --- |
| **On or off** | Bastion is turned off. |
| **Due** | A run is not due yet. Update now skips this check. |
| **Lock** | Another run is going. |
| **Internet** | The internet is down. |

* One failed package does not stop the run. It is written to the log & the run moves on.

## When To Run

* `state.json` holds the time of the last finished run.
* `config.toml` holds how often to run & at what time.
* From those, the runner works out when the next run is due.

| Situation | Result |
| --- | --- |
| The due time has passed | Run now. |
| The due time has not passed | Stop. |
| No run has ever finished | Run now. |
| The last run stopped early | It does not count. The next check tries again. |

## Sources

* Each source is one file with the same three functions.

```python
class Source:
    def installed(self) -> list[Package]: ...
    def outdated(self) -> list[Update]: ...
    def upgrade(self, update: Update) -> Result: ...
```

| Source | Find Updates | Install Updates |
| --- | --- | --- |
| **Homebrew apps** | `brew outdated --cask --greedy --json=v2` | `brew upgrade --cask <name>` |
| **Homebrew tools** | `brew outdated --formula --json=v2` | `brew upgrade <name>` |
| **App Store** | `mas outdated` | `mas upgrade <id>` |
| **npm** | `npm outdated -g --json` | `npm install -g <name>@<version>` |
| **pipx** | `pipx list --json` & the PyPI website | `pipx upgrade <name>` |
| **macOS** | `softwareupdate --list` | Never. It only reports. |

* `--greedy` makes Homebrew include apps that also update themselves, such as VS Code.
* Each package is saved as source & name together, such as `brew:node` or `npm:typescript`, so two with the same name never mix.

## Security Check

* Lives in `security/`. It takes a list of updates & gives each one a result.

| Source | How It Is Checked |
| --- | --- |
| **Homebrew tools** | New version: read the source repo & tag from `brew info --json=v2`, then look them up in OSV as a `GIT` package. Current version: `brew vulns --json <name>`. |
| **npm** | Look up the name & new version in OSV. |
| **pipx** | Look up the name & new version in OSV. |

* `brew vulns` only checks the version that is installed, never the new one. That is why the new version is looked up in OSV directly.
* The current version is checked too, so the runner knows which updates fix a flaw.
* OSV can check many packages in one request, so the whole list is sent at once.
* A flaw whose name starts with `MAL-` means the package is harmful. It is always held back.
* Each flaw's rating is compared to the strictness setting. A flaw with no rating is a warning, not a block.
* The rating comes from `database_specific.severity` (GitHub advisories) first. If that is missing, it is worked out from the CVSS vector with the `cvss` library. If neither exists, the flaw has no rating.
* An update that cannot be checked (OSV down, no source repo) is installed & warned about, the same as a flaw with no rating.
* Only Homebrew tools whose source is on GitHub have a repo & tag to look up. Others, such as curl & node, are unchecked.
* An update fixes a flaw when a flaw in the installed version is gone from the new one.
* Overrides are applied last. An override never applies to a harmful package.

## Menu

* Lives in `menu/`. Built with Textual.
* Three tabs, set up by `app.py`: Home, Packages & History. Each reads & writes `config.toml`.
* Home gathers the schedule, security & settings sections. Each group lives in its own file & Home places them in two columns.
* A tab reads the saved files again each time it is shown, so a change on one tab shows on the others.
* `theme.py` holds the colors & `bastion.tcss` holds every screen's layout. Each color means one thing everywhere: green is updated, yellow is held back, red is harmful or failed, blue is new, purple marks titles.
* While the menu is open, the whole terminal window takes the menu's background color & goes back to normal when it closes.

| File | Shows |
| --- | --- |
| `home.py` | The Home tab. Left: on or off beside Update now, the last & next run, then the security sections. Right: the schedule & settings sections. |
| `packages.py` | The package list, search, filters & select all. |
| `package.py` | Settings for one package. A popup opened from Packages or Home's held back list. |
| `schedule.py` | Home's Schedule section: how often & what time. |
| `security.py` | Home's held back updates & overrides. |
| `settings.py` | Home's Strictness, new package handling & cleanup. |
| `history.py` | Past runs on the left, and every package the chosen run touched on the right. |
| `widgets.py` | Shared widgets: a table that leaves left and right free, and the on and off slider. |

| Key | Does |
| --- | --- |
| `space` | Packages: check or uncheck a package. |
| `a` | Packages: check or uncheck every package in that source. |
| `r` | Packages: build the list again. |
| `enter` | Packages & Home's held back list: open a package's settings. |
| `d` | Home's overrides list: remove an override. |
| `q` | Quit. |

* Update now starts the runner on its own, so the menu still works while it updates.
* The Packages screen shows the saved list right away, then starts `bastion run --list-only` in the background. That writes a fresh `packages.json` & the screen reloads it when it is done.

## Startup

* `bastion install` saves a small settings file for launchd in `~/Library/LaunchAgents/`.
* That file tells macOS to:

* Start `bastion run` every hour.
* Start `bastion run` at login.
* Give it the full list of folders where programs live, so it can find `brew` & `npm`. launchd starts with almost none. This includes version manager folders such as mise's shims, taken from your PATH when you run `bastion install`.

* After sleep, macOS runs any missed hourly wake. After the Mac was off, it does not. The login wake & `state.json` cover that.
* Turning Bastion off in the menu does not remove this file. The runner reads the setting & stops.

## Files

* All files live in `~/Library/Application Support/bastion/`, except the log.

| File | Holds |
| --- | --- |
| `config.toml` | On or off, schedule, strictness, cleanup, new package handling & every package setting. |
| `state.json` | Last finished run, held back updates & the last 100 runs. |
| `packages.json` | The package list the menu shows. |
| `bastion.lock` | Exists only during a run. |
| `~/Library/Logs/bastion.log` | The full details of every run. |

* Files are written to a new copy first, then swapped in, so a crash cannot leave one half written.

## Safety

* **One run at a time.** The runner holds `fcntl.flock` on the lock file. macOS lets go of it when the process ends, even after a crash, so a stale lock cannot happen.
* **No waiting on passwords.** Commands run with no input, in their own session with no terminal, & with `SUDO_ASKPASS=/usr/bin/false`. A password prompt fails right away instead of waiting forever.
* **Homebrew updates itself once.** The run starts with `brew update`, then sets `HOMEBREW_NO_AUTO_UPDATE=1` so later brew commands do not update again or print extra text.
* **No frozen updates.** Every command has a time limit. Past it, the command is stopped & the package is skipped.
* **No closed apps.** Before updating an app, the runner checks if it is open. If so, it skips it.
* **Bastion cannot break itself.** It runs on its own copy of Python, installed by `uv`, so updating Homebrew's Python does not affect it.

## Problems

| Problem | Plan |
| --- | --- |
| Each tool prints results in a different layout. | Each source turns its tool's output into the same `Update` shape. Tests use saved output. |
| npm & pipx do not always say what the new version is. | Ask the npm & PyPI websites for the newest version first. |
| Locking Node to one main version in Homebrew. | Homebrew keeps main versions as their own packages, such as `node@22`. Stay on that one. For other formulae, a version lock skips any update that changes the main version. |
| Version lock for npm & pipx. | Get every version from `npm view <name> versions --json` or PyPI's JSON & pick the newest with the same main version. |
| `mas` missing or not signed in. | The App Store source is marked unavailable & skipped. The menu says why. |
| Homebrew blocks pip from installing into its Python. | Handle Python tools through pipx, which keeps each one separate. |
| Knowing which app a Homebrew app package installs. | Read the app name from `brew info --cask --json=v2`, then check if it is open. |
| Testing a held back update when real ones are rare. | Point the check at a known flawed version in tests. |

## File List

```
bastion/
├── pyproject.toml          the package, its libraries & the bastion command
├── src/bastion/
│   ├── main.py             reads the command: menu, run, install, uninstall
│   ├── runner.py           the steps of a run
│   ├── schedule.py         works out if a run is due
│   ├── lock.py             the lock file
│   ├── protect.py          time limits, open app check, password answer
│   ├── notify.py           Mac notifications
│   ├── web.py              JSON requests to OSV & PyPI, & the internet check
│   ├── models.py           shared: Package, Update, Result
│   ├── sources/            base.py, then one file per source: brew, cask, mas, npm, pipx, macos
│   ├── security/           check.py (verdicts & overrides), osv.py, brew.py, ratings.py
│   ├── store/              config.toml, state.json, packages.json
│   ├── menu/               one file per screen
│   └── launchd/            agent.py saves & removes the launchd file
└── tests/                  saved tool output, saved OSV answers & full run tests
```

## Libraries

| Library | Used For |
| --- | --- |
| `textual` | The menu. |
| `tomli-w` | Writing `config.toml`. Reading uses Python's own `tomllib`. |
| `packaging` | Comparing version numbers. |
| `cvss` | Working out a flaw's rating from its CVSS vector. |
| `fcntl` | The lock. Built in. |
| `subprocess` | Running brew, mas, npm, pipx & `brew vulns`. Built in. |
| `urllib` | Looking things up in OSV, npm & PyPI. Built in. |
| `json` | Reading tool output & saved files. Built in. |
| `logging` | The log file. Built in. |
| `pytest` | Tests. |
