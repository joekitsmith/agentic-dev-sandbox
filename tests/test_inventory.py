from datetime import date

import pytest

from pantry import inventory
from pantry.inventory import PantryError

TODAY = date(2026, 12, 23)


def batch(name, qty, expires=None):
    return {"name": name, "quantity": qty, "expires": expires}


def test_add_normalizes_name_and_keeps_batches_separate():
    items = inventory.add([], "  Milk ", 2, "2026-12-30")
    items = inventory.add(items, "milk", 1, "2027-01-05")
    assert items == [
        batch("milk", 2, "2026-12-30"),
        batch("milk", 1, "2027-01-05"),
    ]


def test_add_without_expiry():
    assert inventory.add([], "rice", 1) == [batch("rice", 1, None)]


@pytest.mark.parametrize("qty", ["0", "-1", "abc", "1.5"])
def test_add_rejects_bad_quantity(qty):
    with pytest.raises(PantryError):
        inventory.add([], "rice", qty)


@pytest.mark.parametrize("when", ["2026-02-30", "23/12/2026", "tomorrow"])
def test_add_rejects_bad_date(when):
    with pytest.raises(PantryError):
        inventory.add([], "rice", 1, when)


def test_add_rejects_empty_name():
    with pytest.raises(PantryError):
        inventory.add([], "   ", 1)


def test_sorted_soonest_first_undated_last():
    items = [
        batch("rice", 1, None),
        batch("milk", 1, "2027-01-05"),
        batch("eggs", 1, "2026-12-30"),
        batch("apple", 1, "2026-12-30"),
    ]
    names = [b["name"] for b in inventory.sorted_batches(items)]
    assert names == ["apple", "eggs", "milk", "rice"]


def test_is_expired_boundary():
    assert inventory.is_expired(batch("x", 1, "2026-12-22"), TODAY)
    assert not inventory.is_expired(batch("x", 1, "2026-12-23"), TODAY)
    assert not inventory.is_expired(batch("x", 1, None), TODAY)


def test_use_takes_from_earliest_batch_first():
    items = [batch("milk", 3, "2027-01-05"), batch("milk", 2, "2026-12-30")]
    result = inventory.use(items, "milk", 1)
    assert sorted(result, key=lambda b: b["expires"]) == [
        batch("milk", 1, "2026-12-30"),
        batch("milk", 3, "2027-01-05"),
    ]


def test_use_spans_two_batches_and_removes_empty_ones():
    items = [batch("milk", 2, "2026-12-30"), batch("milk", 3, "2027-01-05")]
    result = inventory.use(items, "milk", 4)
    assert result == [batch("milk", 1, "2027-01-05")]


def test_use_undated_batch_goes_last():
    items = [batch("milk", 1, None), batch("milk", 1, "2027-01-05")]
    result = inventory.use(items, "milk", 1)
    assert result == [batch("milk", 1, None)]


def test_use_refuses_more_than_there_is_and_changes_nothing():
    items = [batch("milk", 2, "2026-12-30")]
    with pytest.raises(PantryError, match="only 2"):
        inventory.use(items, "milk", 3)
    assert items == [batch("milk", 2, "2026-12-30")]


def test_use_unknown_food_is_an_error():
    with pytest.raises(PantryError, match="no eggs"):
        inventory.use([batch("milk", 1, None)], "eggs", 1)


def test_use_ignores_other_foods():
    items = [batch("milk", 1, "2026-12-30"), batch("eggs", 6, "2026-12-30")]
    result = inventory.use(items, "eggs", 2)
    assert batch("milk", 1, "2026-12-30") in result
    assert batch("eggs", 4, "2026-12-30") in result


def test_shopping_list_includes_food_that_was_used_up():
    items = inventory.use([batch("milk", 1, None)], "milk", 1)
    out, soon = inventory.shopping_list(items, ["milk"], TODAY, 3)
    assert out == ["milk"]
    assert soon == []


def test_shopping_list_does_not_list_food_in_stock_as_run_out():
    items = [batch("rice", 1, None)]
    out, _ = inventory.shopping_list(items, ["rice", "eggs"], TODAY, 3)
    assert out == ["eggs"]


def test_shopping_list_expiry_window():
    items = [
        batch("cream", 1, "2026-12-27"),  # day 4: outside
        batch("milk", 1, "2026-12-26"),  # day 3: inside
        batch("eggs", 1, "2026-12-20"),  # already expired: inside
        batch("rice", 1, None),  # undated: never
    ]
    _, soon = inventory.shopping_list(items, [], TODAY, 3)
    assert soon == [batch("eggs", 1, "2026-12-20"), batch("milk", 1, "2026-12-26")]


def test_shopping_list_zero_days_means_today_only():
    items = [batch("milk", 1, "2026-12-23"), batch("eggs", 1, "2026-12-24")]
    _, soon = inventory.shopping_list(items, [], TODAY, 0)
    assert soon == [batch("milk", 1, "2026-12-23")]


def test_shopping_list_rejects_negative_days():
    with pytest.raises(PantryError):
        inventory.shopping_list([], [], TODAY, -1)


def test_known_names_merges_stock_and_known():
    items = [batch("rice", 1, None), batch("milk", 1, None)]
    assert inventory.known_names(items, ["tea", "milk"]) == ["milk", "rice", "tea"]
