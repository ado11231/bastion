# Features

* What Bastion does & how it behaves.
* How it is built: [ARCHITECTURE.md](ARCHITECTURE.md).

## Contents

* [Overview](#overview)
* [Terms](#terms)
* [What It Updates](#what-it-updates)
* [Security Check](#security-check)
* [Package List](#package-list)
* [Package Settings](#package-settings)
* [Schedule](#schedule)
* [Missed Updates](#missed-updates)
* [Menu](#menu)
* [Reports](#reports)
* [Protections](#protections)
* [Rules](#rules)

## Overview

* Bastion keeps the software on your Mac up to date on a schedule you choose.
* Apps update as normal. Developer tools are checked for known security flaws first & are held back if the new version has one.
* You control it from a menu in the terminal: turn it on or off, set the schedule & pick what it updates.
* If your Mac was off when an update was due, Bastion notices & updates the next time it can.

* **Safe first.** A flawed update is held back, never installed quietly.
* **You choose.** Nothing is updated unless it is checked in the list.
* **Stays out of the way.** It never closes your apps, never asks for a password & never restarts your Mac.

## Terms

| Term | Meaning |
| --- | --- |
| **Package** | Anything Bastion can update: an app or a tool. |
| **Source** | Where a package comes from, such as Homebrew or the App Store. |
| **Run** | One pass where Bastion checks for & installs updates. |
| **Flaw** | A known security problem in a version of a package. |
| **Strictness** | How serious a flaw must be before Bastion holds an update back. |
| **Held back** | An update Bastion skipped because the new version has a serious flaw. |
| **Version lock** | Keeps a package on its current main version, such as Node 22. |
| **Override** | Your choice to install an update even though it was held back. |

## What It Updates

| Source | What It Covers | Checked For Flaws |
| --- | --- | --- |
| **Homebrew apps** | Apps like VS Code & browsers. | No. Always updated. |
| **App Store** | Apps from the Mac App Store. | No. Always updated. |
| **Homebrew tools** | Terminal tools like Node, Python & git. | Yes. |
| **npm** | Node packages installed for the whole computer. | Yes. |
| **pipx** | Python terminal tools. | Yes. |
| **macOS** | System updates. | No. Bastion only tells you one is ready. |

* macOS updates are never installed by Bastion, because they need a restart.

## Security Check

* Before a tool is updated, Bastion looks up the new version in public lists of known flaws.

```mermaid
flowchart TD
    A["An update is ready"] --> B{"Does the new version<br/>have a serious flaw?"}
    B -->|No| C["Install it"]
    B -->|Yes| D["Hold it back"]
    D --> E["Check again next run"]

    classDef default stroke:#c97d3a
    linkStyle default stroke:#c97d3a
```

| Result | What Bastion Does |
| --- | --- |
| **Clear** | No known flaws. Installs it. |
| **Fixes a flaw** | Your current version has a flaw & the update fixes it. Installs it before the others. |
| **Held back** | The new version has a serious flaw. Keeps your current version & tells you why. |
| **Harmful** | The package is marked as harmful. Always held back. An override cannot change this. |
| **No rating** | A flaw exists but has no rating. Installs it & warns you. |
| **Unchecked** | The check could not run, such as OSV being down. Installs it & warns you. |

* Strictness has two levels: hold back only **Critical** flaws, or hold back **Critical & High** flaws.
* A held back update is checked again every run. Once a clean version comes out, it installs.

## Package List

* The Packages screen lists everything on your Mac that Bastion can update, grouped by source.

| Column | Shows |
| --- | --- |
| **Checkbox** | Whether Bastion is allowed to update it. |
| **Name** | The package name. |
| **Current** | The version you have. |
| **Latest** | The newest version. |
| **Status** | Clear, fixes a flaw, held back, or harmful. |

* **Search** by name.
* **Select all or none** for a whole source.
* **Filter** to show only packages with updates, or only packages with flaws.
* **Refresh** to build the list again. The last list shows right away while the new one loads.

### New Packages

* When you install something new, it is handled one of two ways. You pick which on Home.

| Setting | What Happens |
| --- | --- |
| **Include** | It is checked & updated from then on. This is the default. |
| **Ask** | It shows as new in the list & is not updated until you check it. |

## Package Settings

* Open any package in the list to change its settings.

| Setting | Does |
| --- | --- |
| **Version lock** | Only installs updates within the current main version. Node 22 gets 22.x updates, never 24. |
| **Override** | Installs a held back update anyway. Can end on a date you set. |
| **Always skip** | Never updates it. |

## Schedule

| Setting | Example |
| --- | --- |
| **How often** | Every day, or every 3 days. |
| **Time** | 9:00 am. |
| **On or off** | Off stops every run until you turn it back on. |

* **Update now** in the menu starts a run right away, whatever the schedule says.

## Missed Updates

* Bastion checks every hour & every time you log in whether an update is due.
* It keeps a record of when it last updated.
* If the Mac was off or asleep when a run was due, Bastion runs at the next check.
* If nothing is due, it stops in under a second.

## Menu

* Type `bastion` in the terminal to open the menu.

| Screen | Does |
| --- | --- |
| **Home** | Everything about how Bastion runs. See below. |
| **Packages** | The list of everything Bastion can update. See [Package List](#package-list). |
| **History** | Past runs & what each one updated, held back, or skipped. |

* Home has two columns.

| Column | Sections |
| --- | --- |
| **Left** | On or off & the Update now button, the last & next run, held back updates & overrides. |
| **Right** | The schedule, strictness, how new packages are handled & cleanup. |

## Reports

* After each run, a Mac notification sums it up. For example: 6 apps updated, 3 tools updated, Node held back.
* Every run is written to a log with the full details: what changed, what was held back & why, & what was skipped.
* After updating, Bastion deletes old downloads & old versions to free disk space. This can be turned off on Home.

## Protections

| Situation | What Bastion Does |
| --- | --- |
| An app is open | Skips it & tries again next run. |
| An update asks for your password | Skips it & tells you. It never waits for a password. |
| An update freezes | Stops it after a set time & moves on. |
| No internet | Stops & tries again at the next check. The missed run is not counted. |
| A run is already going | The second run does not start. |
| The App Store is not set up | `mas` missing or not signed in: App Store apps are skipped & the menu says why. |

## Rules

* **Nothing flawed is installed without your say.** A held back update needs your override.
* **Harmful packages are never installed.**
* **Unchecked means untouched.**
* **Your work is never interrupted.** No closing apps, no password prompts, no restarts.
* **Every run is recorded.** The last 100 runs are kept in History.
