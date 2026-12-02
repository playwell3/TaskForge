# Task: Add `record_timing` and `get_timings` to `click.Context`

## Objective
Add `record_timing(self, label: str, duration_ms: float) -> None` and `get_timings(self) -> dict[str, float]` on `Context` in `src/click/core.py`.

## Requirements
1. `record_timing` must raise `ValueError` if `duration_ms < 0`.
2. Store timings per `Context` instance (e.g., inside `self.meta`).
3. `get_timings` must return a copy so mutating the returned dict does not mutate internal state.


### Additional Contract Requirements
The following symbols and edge-case contracts must also be explicitly implemented and tested:
- `CliRunner`: Ensure correct behavior, boundary checking, and exact return types.
- `Command`: Ensure correct behavior, boundary checking, and exact return types.
- `cmd`: Ensure correct behavior, boundary checking, and exact return types.
- `command`: Ensure correct behavior, boundary checking, and exact return types.
- `ctx`: Ensure correct behavior, boundary checking, and exact return types.
- `invoke`: Ensure correct behavior, boundary checking, and exact return types.
- `raises`: Ensure correct behavior, boundary checking, and exact return types.
- `res`: Ensure correct behavior, boundary checking, and exact return types.