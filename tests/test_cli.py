import json

import pytest

from pantry import cli, store


@pytest.fixture
def pantry_file(tmp_path, monkeypatch):
    path = tmp_path / "data" / "pantry.json"
    monkeypatch.setenv("PANTRY_FILE", str(path))
    return path


def test_data_path_uses_env_var(pantry_file):
    assert store.data_path() == pantry_file


def test_data_path_defaults_to_home(monkeypatch, tmp_path):
    monkeypatch.delenv("PANTRY_FILE", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert store.data_path() == tmp_path / ".pantry.json"


def test_round_trip_add_list_use(pantry_file, capsys):
    assert cli.main(["add", "Milk", "2", "--expires", "2026-12-30"]) == 0
    assert cli.main(["add", "rice", "1"]) == 0
    assert cli.main(["use", "milk", "1"]) == 0
    assert cli.main(["list"]) == 0
    out = capsys.readouterr().out
    assert "milk" in out and "2026-12-30" in out and "rice" in out
    saved = json.loads(pantry_file.read_text())
    assert saved["items"] == [
        {"name": "milk", "quantity": 1, "expires": "2026-12-30"},
        {"name": "rice", "quantity": 1, "expires": None},
    ]


def test_list_shows_soonest_first_and_marks_expired(pantry_file, capsys, monkeypatch):
    cli.main(["add", "rice", "1"])
    cli.main(["add", "milk", "1", "--expires", "2027-01-05"])
    cli.main(["add", "eggs", "6", "--expires", "2026-12-01"])
    capsys.readouterr()
    assert cli.main(["list"]) == 0
    lines = capsys.readouterr().out.splitlines()[1:]
    names = [line.split()[0] for line in lines]
    assert names == ["eggs", "milk", "rice"]
    assert "EXPIRED" in lines[0]
    assert "EXPIRED" not in lines[1]


def test_list_empty(pantry_file, capsys):
    assert cli.main(["list"]) == 0
    assert "empty" in capsys.readouterr().out


def test_use_too_much_fails_with_message_and_keeps_data(pantry_file, capsys):
    cli.main(["add", "milk", "1"])
    before = pantry_file.read_text()
    assert cli.main(["use", "milk", "5"]) == 1
    assert "only 1" in capsys.readouterr().err
    assert pantry_file.read_text() == before


def test_bad_date_is_rejected_by_argparse(pantry_file, capsys):
    assert cli.main(["add", "milk", "1", "--expires", "31/12/2026"]) == 2
    assert "invalid date" in capsys.readouterr().err
    assert not pantry_file.exists()


def test_bad_quantity_is_rejected_by_argparse(pantry_file):
    assert cli.main(["add", "milk", "0"]) == 2
    assert not pantry_file.exists()


def test_corrupt_file_is_reported(pantry_file, capsys):
    pantry_file.parent.mkdir(parents=True)
    pantry_file.write_text("not json")
    assert cli.main(["list"]) == 1
    assert "not a valid pantry file" in capsys.readouterr().err


def test_save_creates_missing_folder(pantry_file):
    store.save(pantry_file, [{"name": "x", "quantity": 1, "expires": None}])
    assert json.loads(pantry_file.read_text())["items"][0]["name"] == "x"
