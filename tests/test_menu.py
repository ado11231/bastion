import asyncio
from datetime import date, datetime, time, timedelta

import pytest
from textual.widgets import (
    Button,
    DataTable,
    Input,
    RadioButton,
    Select,
    Static,
    Switch,
    TabbedContent,
)

from bastion.menu import home, packages
from bastion.menu.app import SET_TERMINAL_BACKGROUND, BastionApp
from bastion.menu.package import PackageScreen
from bastion.menu.schedule import parse_clock_time
from bastion.menu.theme import BACKGROUND, RATING_COLORS, RED, reason_text
from bastion.store.config import (
    Config,
    NewPackages,
    Override,
    PackageSettings,
    Strictness,
    load_config,
    save_config,
)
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
        assert text_of(app, "#last-run") == "Never"
        assert text_of(app, "#next-run") == "At the next hourly check"
        assert "every day at 9:00 am" in text_of(app, "#schedule-summary")

    run_app(paths, test)


def test_home_shows_last_run(paths):
    finished = datetime.now().astimezone() - timedelta(hours=1)
    state = State()
    state.record(RunRecord(finished - timedelta(minutes=5), finished, updated=["brew:a", "brew:b"]))
    save_state(paths.state, state)

    async def test(app, pilot):
        assert "2 updated" in text_of(app, "#last-run")
        assert text_of(app, "#next-run").endswith(("AM", "PM"))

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


# schedule, security and settings, all on Home


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("9:00", time(9, 0)),
        ("21:30", time(21, 30)),
        ("9:30 pm", time(21, 30)),
        ("12:15am", time(0, 15)),
        ("12:00 PM", time(12, 0)),
    ],
)
def test_parse_clock_time(text, expected):
    assert parse_clock_time(text) == expected


def test_parse_clock_time_uses_the_dropdown_half_only_when_needed():
    assert parse_clock_time("9:30", "pm") == time(21, 30)
    assert parse_clock_time("9:30 am", "pm") == time(9, 30)
    assert parse_clock_time("21:30", "am") == time(21, 30)


@pytest.mark.parametrize("text", ["", "9", "25:00", "9:75", "13:00 pm", "nine"])
def test_parse_clock_time_rejects(text):
    with pytest.raises(ValueError):
        parse_clock_time(text)


async def open_tab(app, pilot, tab):
    app.query_one(TabbedContent).active = tab
    await pilot.pause()


def test_schedule_is_saved(paths):
    async def test(app, pilot):
        app.query_one("#every", Select).value = 3
        app.query_one("#at", Input).value = "not yet"
        await pilot.pause()
        assert load_config(paths.config).schedule.every_days == 3
        assert load_config(paths.config).schedule.at == time(9, 0)

        app.query_one("#at", Input).value = "7:30 pm"
        await pilot.pause()
        assert load_config(paths.config).schedule.at == time(19, 30)

        # The dropdown picks am or pm for a time typed without one.
        app.query_one("#half", Select).value = "am"
        app.query_one("#at", Input).value = "6:15"
        await pilot.pause()
        assert load_config(paths.config).schedule.at == time(6, 15)
        app.query_one("#half", Select).value = "pm"
        await pilot.pause()
        assert load_config(paths.config).schedule.at == time(18, 15)

        # A 24 hour time moves the dropdown to match.
        app.query_one("#at", Input).value = "21:00"
        await pilot.pause()
        assert app.query_one("#half", Select).value == "pm"
        assert load_config(paths.config).schedule.at == time(21, 0)
        # Home's summary follows the new schedule straight away.
        assert "every 3 days at 9:00 pm" in text_of(app, "#schedule-summary")

    run_app(paths, test)


def test_strictness_new_packages_and_cleanup_are_saved(paths):
    async def test(app, pilot):
        # Set the values directly. These sections sit low on Home, so a click could
        # land outside the visible part of the column.
        app.query_one("#critical", RadioButton).value = True
        app.query_one("#ask", RadioButton).value = True
        app.query_one("#cleanup", Switch).value = False
        await pilot.pause()
        config = load_config(paths.config)
        assert config.strictness is Strictness.CRITICAL
        assert config.new_packages is NewPackages.ASK
        assert config.cleanup is False
        # Cleanup's switch leaves Bastion's own on and off switch alone.
        assert config.enabled is True

    run_app(paths, test)


def test_security_lists_held_back_and_removes_overrides(paths):
    save_rows(paths)
    save_config(
        paths.config,
        Config(packages={"npm:left-pad": PackageSettings(override=Override("2.0.0"))}),
    )

    async def test(app, pilot):
        held = app.query_one("#held-back-table", DataTable)
        assert [row.value for row in held.rows] == ["npm:left-pad"]

        held.focus()
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, PackageScreen)
        await pilot.press("escape")
        await pilot.pause()

        app.query_one("#overrides-table", DataTable).focus()
        await pilot.press("d")
        await pilot.pause()
        assert load_config(paths.config).packages["npm:left-pad"].override is None
        assert app.query_one("#overrides-table", DataTable).row_count == 0

    run_app(paths, test)


# history


def test_history_lists_runs_and_shows_details(paths):
    state = State()
    first = at_time(1)
    state.record(RunRecord(first, first + timedelta(minutes=4), updated=["brew:bat"]))
    second = at_time(2)
    state.record(
        RunRecord(second, second + timedelta(seconds=20), held_back=["npm:x"], failed=["brew:y"])
    )
    save_state(paths.state, state)

    async def test(app, pilot):
        await open_tab(app, pilot, "history")
        table = app.query_one("#history-table", DataTable)
        assert table.row_count == 2
        # Newest first.
        # Zero counts show as a dash.
        assert [str(cell) for cell in table.get_row_at(0)[:3]] == [
            "Mon Nov 2",
            "9:00 AM",
            "<1 min",
        ]
        assert [str(cell) for cell in table.get_row_at(0)[3:]] == ["-", "1", "-", "1"]
        details = text_of(app, "#run-details")
        assert details.startswith("Monday, November 2\n9:00 AM, took <1 min")
        # Names are padded so the sources line up in one column.
        assert "Held back  1\n  x   npm" in details
        assert "Failed  1\n  y   brew" in details

        table.focus()
        await pilot.press("down")
        await pilot.pause()
        details = text_of(app, "#run-details")
        assert details.startswith("Sunday, November 1\n9:00 AM to 9:04 AM, took 4 min")
        assert details.endswith("Updated  1\n  bat   brew")

    run_app(paths, test)


def test_history_says_when_there_are_no_runs(paths):
    async def test(app, pilot):
        await open_tab(app, pilot, "history")
        assert app.query_one("#history-empty").display
        assert not app.query_one("#history-table").display

    run_app(paths, test)


def at_time(day: int) -> datetime:
    return datetime(2026, 11, day, 9, 0).astimezone()


# colors


def test_reasons_are_colored_by_rating():
    text = reason_text("CVE-1 critical, GHSA-2 medium, MAL-3 harmful")
    assert str(text) == "CVE-1 critical, GHSA-2 medium, MAL-3 harmful"
    colored_words = {str(text)[span.start : span.end]: str(span.style) for span in text.spans}
    assert colored_words == {
        "critical": RATING_COLORS["critical"],
        "medium": RATING_COLORS["medium"],
        "MAL-3 harmful": f"bold {RED}",
    }


def test_menu_sets_the_whole_terminal_background():
    # The escape code must carry the same gray the menu draws with.
    assert BACKGROUND in SET_TERMINAL_BACKGROUND


# arrow keys


def test_arrow_keys_move_through_the_list_and_from_search_into_it(paths):
    save_rows(paths)

    async def test(app, pilot):
        await pilot.click("#--content-tab-packages")
        await pilot.pause()
        table = app.query_one("#package-table", DataTable)
        await pilot.press("down", "down")
        assert table.cursor_row == 2

        app.query_one("#search", Input).focus()
        await pilot.press("b", "down")
        assert app.focused is table

    run_app(paths, test)


def test_arrow_keys_move_through_the_package_popup(paths):
    save_rows(paths)

    async def test(app, pilot):
        await open_packages(app, pilot)
        await pilot.press("enter")
        await pilot.pause()
        assert app.focused.id == "checked"
        await pilot.press("down")
        assert app.focused.id == "lock"
        await pilot.press("up")
        assert app.focused.id == "checked"

    run_app(paths, test)


def test_left_and_right_switch_tabs_from_anywhere_that_does_not_use_them(paths):
    save_rows(paths)

    async def test(app, pilot):
        tabs = app.query_one(TabbedContent)
        await pilot.press("right")
        await pilot.pause()
        assert tabs.active == "packages"
        assert app.focused is app.query_one("#package-table", DataTable)

        # From inside the package list, the side arrows still switch tabs.
        await pilot.press("right")
        await pilot.pause()
        assert tabs.active == "history"
        await pilot.press("right")
        await pilot.pause()
        assert tabs.active == "home"  # wraps around from History
        await pilot.press("left")
        await pilot.pause()
        assert tabs.active == "history"  # and back the other way

        # In the search box they move the text cursor instead.
        await pilot.press("left")
        await pilot.pause()
        assert tabs.active == "packages"
        app.query_one("#search", Input).focus()
        await pilot.press("b", "left")
        assert tabs.active == "packages"

        # With a popup open, the tabs behind it stay put.
        await pilot.press("down", "enter")
        await pilot.pause()
        assert isinstance(app.screen, PackageScreen)
        await pilot.press("right")
        await pilot.press("escape")
        await pilot.pause()
        assert tabs.active == "packages"

    run_app(paths, test)
