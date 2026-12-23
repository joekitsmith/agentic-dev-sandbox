# pantry

A small command-line tool that keeps track of the food in the house and when it goes off.

## Usage

```
pantry add milk 2 --expires 2026-12-30   # record food; --expires is optional
pantry add rice 1                        # no expiry date
pantry list                              # soonest to go off first; past dates marked EXPIRED
pantry use milk 1                        # take out from the batch that goes off first
pantry shop                              # shopping list: run out, or going off within 3 days
pantry shop --days 7                     # count food that goes off within 7 days instead
```

- Names are case-insensitive, and extra spaces are ignored.
- Quantities are positive whole numbers.
- `use` refuses to take more than there is and changes nothing when it does.
- Adding the same food with a different date keeps it as a separate batch.
- `shop` lists food that has run out, then batches that go off on or before today plus
  `--days` days (default 3, and 0 means today only). Food that has already expired is
  listed and marked EXPIRED. Food with no expiry date is only listed once it has run out.
  `shop` never changes the data file.

## Data file

Everything is stored in one JSON file. Its location is:

- `$PANTRY_FILE`, if that environment variable is set, otherwise
- `~/.pantry.json`

```
PANTRY_FILE=/path/to/pantry.json pantry list
```

The file also holds `known`, a list of every food the pantry has seen, so `shop` can list
food that has run out. Files from older versions have no `known` list and still work. The
first `add` or `use` records the food currently in stock, but food that ran out before the
upgrade can't be recovered. If an older version of pantry saves the file, it removes the
`known` list, and every food that has run out is forgotten. Afterwards only food still in
stock is remembered again.

## Development

Requires Python 3.9 or newer. The program uses only the standard library.

```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest
```
