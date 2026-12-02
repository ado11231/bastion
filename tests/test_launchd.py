import plistlib
from pathlib import Path

from bastion.launchd.agent import build_agent, search_path


def test_search_path_keeps_user_folders_first_without_repeats():
    path = search_path("/Users/me/.local/share/mise/shims:/usr/bin::/opt/homebrew/bin")
    folders = path.split(":")
    assert folders[:3] == ["/Users/me/.local/share/mise/shims", "/usr/bin", "/opt/homebrew/bin"]
    assert len(folders) == len(set(folders))
    assert "/usr/local/bin" in folders


def test_agent_runs_every_hour_and_at_login_on_its_own_python():
    agent = build_agent("/venv/bin/python", Path("/logs/bastion.log"), "/usr/bin")
    assert agent["ProgramArguments"] == ["/venv/bin/python", "-m", "bastion.main", "run"]
    assert agent["StartInterval"] == 3600 and agent["RunAtLoad"] is True
    # It must be a valid plist.
    assert plistlib.loads(plistlib.dumps(agent)) == agent
