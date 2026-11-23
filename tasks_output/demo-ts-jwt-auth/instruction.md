# Task: JWT Bearer Authentication Strategy

## Overview
Implement the concrete `JwtAuthStrategy` conforming to `IAuthStrategy` in `src/auth/jwt_strategy.ts`.

## Requirements
1. Implement `JwtAuthStrategy` implementing `IAuthStrategy`:
   - `authenticate(header: string): { userId: string } | null`
2. Validate that `header` starts with `'Bearer '`.
3. Extract token slice and return `{ userId: 'usr_123' }` when token is `'valid_token'`.
4. Return `null` for missing, malformed, or invalid tokens.

## Verification
```bash
pnpm test
```


### Additional Contract Requirements
The following symbols and edge-case contracts must also be explicitly implemented and tested:
- `toBeNull`: Ensure correct behavior, boundary checking, and exact return types.
- `toEqual`: Ensure correct behavior, boundary checking, and exact return types.