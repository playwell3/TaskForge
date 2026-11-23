# Task: Token Bucket Rate Limiter Middleware

## Overview
Implement an in-memory `TokenBucketRateLimiter` class in `app/middleware/rate_limiter.py` to enforce per-client rate limiting.

## Requirements
1. Implement class `TokenBucketRateLimiter(capacity: int, refill_rate_per_sec: float)`.
2. Implement method `acquire(tokens: int = 1) -> bool`:
   - Refills tokens proportional to elapsed time: `min(capacity, tokens + elapsed * refill_rate)`.
   - If available tokens $\ge$ requested tokens, decrement and return `True`.
   - Otherwise, return `False` without altering the token balance.
3. Handle floating point precision and non-negative parameters.

## Verification
Verify the implementation with:
```bash
pytest tests/test_rate_limiter.py -v
```
All assertions must pass cleanly.


### Additional Contract Requirements
The following symbols and edge-case contracts must also be explicitly implemented and tested:
- `limiter`: Ensure correct behavior, boundary checking, and exact return types.
- `sleep`: Ensure correct behavior, boundary checking, and exact return types.