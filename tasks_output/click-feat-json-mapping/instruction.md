# Task: Add `JsonMappingParamType` (`JSON_MAPPING`) to `click.types`

## Objective
Implement `JsonMappingParamType(ParamType)` and export `JSON_MAPPING` in `src/click/types.py`.

## Requirements
1. Set `name = "json_mapping"`.
2. In `convert(self, value, param, ctx)`: return `value` if already a `dict`; parse JSON strings via `json.loads`; fail via `self.fail(...)` on `JSONDecodeError`, non-string/non-dict values, or parsed values that are not `dict` (message containing `Expected a JSON object mapping.`).
3. Export `JSON_MAPPING = JsonMappingParamType()` at module level.


### Additional Contract Requirements
The following symbols and edge-case contracts must also be explicitly implemented and tested:
- `CliRunner`: Ensure correct behavior, boundary checking, and exact return types.
- `cmd`: Ensure correct behavior, boundary checking, and exact return types.
- `command`: Ensure correct behavior, boundary checking, and exact return types.
- `echo`: Ensure correct behavior, boundary checking, and exact return types.
- `invoke`: Ensure correct behavior, boundary checking, and exact return types.
- `option`: Ensure correct behavior, boundary checking, and exact return types.
- `res`: Ensure correct behavior, boundary checking, and exact return types.
- `strip`: Ensure correct behavior, boundary checking, and exact return types.