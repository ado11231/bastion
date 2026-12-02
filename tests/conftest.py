import pytest


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    """Point every test, and anything it starts, at a temporary folder.

    Paths.default() reads BASTION_HOME, and child processes inherit it, so no test can
    touch the real files in ~/Library.
    """
    monkeypatch.setenv("BASTION_HOME", str(tmp_path))
    return tmp_path
