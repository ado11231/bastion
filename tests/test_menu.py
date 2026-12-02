import asyncio
from datetime import datetime, timedelta

import pytest
from textual.widgets import Button, Static, Switch

from bastion.menu import home
from bastion.menu.app import BastionApp
from bastion.store.config import load_config
from bastion.store.paths import Paths
from bastion.store.state import RunRecord, State, save_state


@pytest.fixture
def paths(tmp_path):
    return Paths(home=tmp_path, log=tmp_path / "bastion.log")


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
