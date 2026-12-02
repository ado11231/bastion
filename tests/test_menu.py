import asyncio
from datetime import date, datetime, timedelta

import pytest
from textual.widgets import Button, DataTable, Input, Select, Static, Switch, TabbedContent

from bastion.menu import home, packages
from bastion.menu.app import BastionApp
from bastion.menu.package import PackageScreen
from bastion.store.config import Override, load_config
from bastion.store.packages import PackageRow, save_packages
from bastion.store.paths import Paths
from bastion.store.state import RunRecord, State, save_state


@pytest.fixture
def paths(monkeypatch):
    # The Packages screen builds a fresh list when it opens. Tests skip that.
    monkeypatch.setattr(packages, "refresh_command", lambda: ["/usr/bin/true"])
    return Paths.default()


def run_app(paths, test):
    """Drive the menu headless. `test` is an async function given the app and pilot."""

    async def main():
        app = BastionApp(paths)
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            await test(app, pilot)

    asyncio.run(main())


def text_of(app, selector):
    return str(app.query_one(selector, Static).render())


def test_home_shows_never_run(paths):
    async def test(app, pilot):
        assert "never" in text_of(app, "#last-run")
        assert "next hourly check" in text_of(app, "#next-run")

    run_app(paths, test)


def test_home_shows_last_run(paths):
    finished = datetime.now().astimezone() - timedelta(hours=1)
    state = State()
    state.record(RunRecord(finished - timedelta(minutes=5), finished, updated=["brew:a", "brew:b"]))
    save_state(paths.state, state)

    async def test(app, pilot):
        assert "2 updated" in text_of(app, "#last-run")
        assert text_of(app, "#next-run").startswith("Next run: ")

    run_app(paths, test)


def test_switch_turns_bastion_off_and_saves(paths):
    async def test(app, pilot):
        await pilot.click("#enabled")
        await pilot.pause()
        assert app.query_one("#enabled", Switch).value is False
        assert "while Bastion is off" in text_of(app, "#next-run")
        assert load_config(paths.config).enabled is False

    run_app(paths, test)


def test_update_now_starts_a_run(paths, monkeypatch):
    started = []
    monkeypatch.setattr(home, "start_update_now", lambda: started.append(True))

    async def test(app, pilot):
        await pilot.click("#update-now")
        await pilot.pause()
        assert started == [True]
        assert app.query_one("#update-now", Button).disabled

    run_app(paths, test)


# packages


def save_rows(paths):
    save_packages(
        paths.packages,
        [
            PackageRow("brew:bat", "brew", "bat", "0.26.1", "0.27.0"),
            PackageRow("brew:git", "brew", "git", "2.52.0"),
            PackageRow("npm:left-pad", "npm", "left-pad", "1.0.0", "2.0.0"),
        ],
    )
    save_state(
        paths.state,
        State(held_back={"npm:left-pad": {"version": "2.0.0", "reason": "GHSA-1 high"}}),
    )


def shown_keys(app):
    table = app.query_one("#package-table", DataTable)
    return [row.value for row in table.rows]


async def open_packages(app, pilot):
    app.query_one(TabbedContent).active = "packages"
    await pilot.pause()
    app.query_one("#package-table", DataTable).focus()
    await pilot.pause()


def test_packages_search_and_filters(paths):
    save_rows(paths)

    async def test(app, pilot):
        await open_packages(app, pilot)
        assert shown_keys(app) == ["brew:bat", "brew:git", "npm:left-pad"]

        app.query_one("#filter", Select).value = "updates"
        await pilot.pause()
        assert shown_keys(app) == ["brew:bat", "npm:left-pad"]

        app.query_one("#filter", Select).value = "held_back"
        await pilot.pause()
        assert shown_keys(app) == ["npm:left-pad"]

        app.query_one("#filter", Select).value = "all"
        app.query_one("#search", Input).value = "GI"
        await pilot.pause()
        assert shown_keys(app) == ["brew:git"]

    run_app(paths, test)


def test_space_unchecks_and_a_toggles_a_whole_source(paths):
    save_rows(paths)

    async def test(app, pilot):
        await open_packages(app, pilot)
        await pilot.press("space")
        assert load_config(paths.config).packages["brew:bat"].checked is False

        # One brew package is unchecked, so "a" checks them all.
        await pilot.press("a")
        config = load_config(paths.config)
        assert config.package("brew:bat").checked and config.package("brew:git").checked
        await pilot.press("a")
        config = load_config(paths.config)
        assert not config.package("brew:bat").checked and not config.package("brew:git").checked
        assert config.package("npm:left-pad").checked

    run_app(paths, test)


def test_override_a_held_back_update(paths):
    save_rows(paths)

    async def test(app, pilot):
        await open_packages(app, pilot)
        await pilot.press("down", "down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, PackageScreen)

        app.screen.query_one("#until", Input).value = "not a date"
        await pilot.click("#override")
        await pilot.pause()
        assert isinstance(app.screen, PackageScreen)  # stays open on a bad date
        # A button ignores a second press while its press animation is still showing.
        await pilot.pause(0.5)

        app.screen.query_one("#until", Input).value = "2026-12-31"
        await pilot.click("#override")
        await pilot.pause()
        override = load_config(paths.config).packages["npm:left-pad"].override
        assert override == Override("2.0.0", date(2026, 12, 31))

    run_app(paths, test)


def test_package_screen_saves_version_lock(paths):
    save_rows(paths)

    async def test(app, pilot):
        await open_packages(app, pilot)
        await pilot.press("enter")
        await pilot.pause()
        await pilot.click("#lock")
        await pilot.press("escape")
        await pilot.pause()
        assert load_config(paths.config).packages["brew:bat"].version_lock

    run_app(paths, test)
