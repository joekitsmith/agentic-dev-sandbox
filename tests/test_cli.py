import json
from datetime import date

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


TODAY = date(2026, 12, 23)

OLD_FORMAT = {
    "items": [
        {"name": "milk", "quantity": 1, "expires": "2026-12-30"},
        {"name": "rice", "quantity": 1, "expires": None},
    ]
}


def test_shop_lists_food_that_was_used_up(pantry_file, capsys):
    cli.main(["add", "milk", "2"])
    cli.main(["use", "milk", "2"])
    capsys.readouterr()
    assert cli.main(["shop"]) == 0
    out = capsys.readouterr().out
    assert "Run out:" in out and "milk" in out
    saved = json.loads(pantry_file.read_text())
    assert saved == {"items": [], "known": ["milk"]}


def test_shop_days_option_changes_the_window(pantry_file):
    cli.run(["add", "milk", "1", "--expires", "2026-12-27"])
    cli.run(["add", "eggs", "1", "--expires", "2026-12-24"])
    default = cli.run(["shop"], today=TODAY)
    assert "eggs" in default and "milk" not in default
    assert "Going off by 2026-12-26:" in default
    wider = cli.run(["shop", "--days", "7"], today=TODAY)
    assert "eggs" in wider and "milk" in wider
    assert "Going off by 2026-12-30:" in wider


def test_shop_marks_expired_food(pantry_file):
    cli.run(["add", "eggs", "6", "--expires", "2026-12-01"])
    out = cli.run(["shop"], today=TODAY)
    assert "EXPIRED" in out


@pytest.mark.parametrize("days", ["-1", "abc", "1.5"])
def test_shop_rejects_bad_days(pantry_file, capsys, days):
    assert cli.main(["shop", "--days", days]) == 2
    assert "days must" in capsys.readouterr().err


def test_shop_does_not_create_the_file(pantry_file):
    assert cli.main(["shop"]) == 0
    assert not pantry_file.exists()


def test_shop_does_not_change_the_file(pantry_file):
    pantry_file.parent.mkdir(parents=True)
    pantry_file.write_text(json.dumps(OLD_FORMAT))
    before = pantry_file.read_bytes()
    assert cli.main(["shop"]) == 0
    assert pantry_file.read_bytes() == before


def test_shop_with_nothing_to_buy(pantry_file, capsys):
    assert cli.main(["shop"]) == 0
    assert "Nothing to buy." in capsys.readouterr().out


def test_old_format_file_loads_and_gains_known_on_next_save(pantry_file, capsys):
    pantry_file.parent.mkdir(parents=True)
    pantry_file.write_text(json.dumps(OLD_FORMAT))
    assert cli.main(["list"]) == 0
    assert "milk" in capsys.readouterr().out
    assert cli.main(["add", "tea", "1"]) == 0
    saved = json.loads(pantry_file.read_text())
    assert saved["items"] == [
        *OLD_FORMAT["items"],
        {"name": "tea", "quantity": 1, "expires": None},
    ]
    assert saved["known"] == ["milk", "rice", "tea"]


def test_known_that_is_not_a_list_is_reported(pantry_file, capsys):
    pantry_file.parent.mkdir(parents=True)
    pantry_file.write_text(json.dumps({"items": [], "known": "milk"}))
    assert cli.main(["shop"]) == 1
    assert "not a valid pantry file" in capsys.readouterr().err


def test_save_without_known_writes_only_items(pantry_file):
    store.save(pantry_file, [])
    assert json.loads(pantry_file.read_text()) == {"items": []}
