# Task: Add `Result.json()` to `click.testing.Result`

## Objective
Add a `json(self) -> Any` method on `Result` in `src/click/testing.py`.

## Requirements
1. Strip `self.stdout`; if empty, raise `ValueError("Result stdout is empty; cannot parse JSON.")`.
2. Otherwise parse and return `json.loads(text)` (which raises `ValueError` / `JSONDecodeError` on invalid JSON).


### Additional Contract Requirements
The following symbols and edge-case contracts must also be explicitly implemented and tested:
- `CliRunner`: Ensure correct behavior, boundary checking, and exact return types.
- `cmd`: Ensure correct behavior, boundary checking, and exact return types.
- `command`: Ensure correct behavior, boundary checking, and exact return types.
- `dumps`: Ensure correct behavior, boundary checking, and exact return types.
- `echo`: Ensure correct behavior, boundary checking, and exact return types.
- `invoke`: Ensure correct behavior, boundary checking, and exact return types.
- `res`: Ensure correct behavior, boundary checking, and exact return types.