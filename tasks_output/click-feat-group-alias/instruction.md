# Task: Add `Group.add_alias()` in `click.core`

## Objective
Add `add_alias(self, alias: str, target: str) -> None` to `Group` and update `Group.get_command` to resolve registered aliases.

## Requirements
1. Raise `KeyError` if `target` is not in `self.commands`.
2. Invoking an alias on the CLI must execute the target command.


### Additional Contract Requirements
The following symbols and edge-case contracts must also be explicitly implemented and tested:
- `CliRunner`: Ensure correct behavior, boundary checking, and exact return types.
- `cli`: Ensure correct behavior, boundary checking, and exact return types.
- `echo`: Ensure correct behavior, boundary checking, and exact return types.
- `group`: Ensure correct behavior, boundary checking, and exact return types.
- `invoke`: Ensure correct behavior, boundary checking, and exact return types.
- `raises`: Ensure correct behavior, boundary checking, and exact return types.
- `res`: Ensure correct behavior, boundary checking, and exact return types.
- `status`: Ensure correct behavior, boundary checking, and exact return types.
- `strip`: Ensure correct behavior, boundary checking, and exact return types.