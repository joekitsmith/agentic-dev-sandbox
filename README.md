# pantry

A small command-line tool that keeps track of the food in the house and when it goes off.

## Usage

```
pantry add milk 2 --expires 2026-12-30   # record food; --expires is optional
pantry add rice 1                        # no expiry date
pantry list                              # soonest to go off first; past dates marked EXPIRED
pantry use milk 1                        # take out from the batch that goes off first
```

- Names are case-insensitive, and extra spaces are ignored.
- Quantities are positive whole numbers.
- `use` refuses to take more than there is and changes nothing when it does.
- Adding the same food with a different date keeps it as a separate batch.

## Data file

Everything is stored in one JSON file. Its location is:

- `$PANTRY_FILE`, if that environment variable is set, otherwise
- `~/.pantry.json`

```
PANTRY_FILE=/path/to/pantry.json pantry list
```

## Development

Requires Python 3.9 or newer. The program uses only the standard library.

```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest
```
