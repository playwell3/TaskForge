# Task: Add `HelpFormatter.write_key_values()` in `click.formatting`

## Objective
Add `write_key_values(self, pairs, sep=': ') -> None` to `HelpFormatter` in `src/click/formatting.py`.

## Requirements
1. Left-align keys to the longest key width and write `f"{key.ljust(max_k)}{sep}{val}"` via `self.write_text(...)`.
2. Do nothing if `pairs` is empty.


### Additional Contract Requirements
The following symbols and edge-case contracts must also be explicitly implemented and tested:
- `fmt`: Ensure correct behavior, boundary checking, and exact return types.
- `getvalue`: Ensure correct behavior, boundary checking, and exact return types.
- `section`: Ensure correct behavior, boundary checking, and exact return types.