import time

import pytest

from bastion.protect import CommandResult, CommandTimedOut, is_app_open, run_command


def test_command_output_is_captured():
    result = run_command(["/bin/echo", "hello"])
    assert result.ok and result.stdout == "hello\n"


def test_command_gets_no_input():
    # cat would wait forever on a terminal. With no input it ends at once.
    assert run_command(["/bin/cat"], timeout=5).stdout == ""


def test_sudo_gives_up_instead_of_waiting():
    result = run_command(["/bin/sh", "-c", "echo $SUDO_ASKPASS $HOMEBREW_NO_AUTO_UPDATE"])
    assert result.stdout.split() == ["/usr/bin/false", "1"]


def test_frozen_command_is_stopped_with_its_children():
    started = time.monotonic()
    with pytest.raises(CommandTimedOut):
        # The shell starts sleep as a child. Both must be stopped.
        run_command(["/bin/sh", "-c", "sleep 30; echo done"], timeout=0.5)
    assert time.monotonic() - started < 5


def test_missing_program_raises():
    with pytest.raises(FileNotFoundError):
        run_command(["bastion-no-such-program"])


def test_password_prompt_is_recognised():
    assert CommandResult(1, "", "sudo: a password is required\n").needs_password
    assert CommandResult(1, "", "sudo: no password was provided\n").needs_password
    assert not CommandResult(1, "", "Error: download failed").needs_password
    assert not CommandResult(0, "", "sudo: password ok").needs_password


def test_closed_app_is_not_open():
    assert not is_app_open("Bastion Test App That Does Not Exist")
