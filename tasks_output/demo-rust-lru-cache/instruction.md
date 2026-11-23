# Task: Bounded LRU Cache with Capacity Eviction

## Overview
Implement an algorithmic Least Recently Used (`LRUCache`) data structure in `src/lru.rs`.

## Requirements
1. Implement struct `LRUCache<K, V>` with methods:
   - `new(capacity: usize) -> Self`: Initialize cache with fixed capacity.
   - `get(&mut self, key: &K) -> Option<&V>`: Return reference to value if present, marking key as most recently used.
   - `put(&mut self, key: K, val: V)`: Insert or update key-value pair. If capacity is exceeded, evict the least recently used key.
2. Ensure operations run in expected O(1) time complexity.
3. Handle zero capacity and duplicate keys gracefully.

## Verification
```bash
cargo test
```
All unit tests in `tests/test_lru.rs` must pass with zero failures.


### Additional Contract Requirements
The following symbols and edge-case contracts must also be explicitly implemented and tested:
- `Some`: Ensure correct behavior, boundary checking, and exact return types.