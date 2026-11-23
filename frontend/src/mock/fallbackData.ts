export interface TaskCandidate {
  task_id: string;
  track: 'track_a_git_time_travel' | 'track_b_ast_frontier_seam';
  language: string;
  title: string;
  description: string;
  difficulty: 'EASY' | 'MEDIUM' | 'HARD';
  difficulty_explanation?: string;
  tags: string[];
  base_commit: string;
  target_commit?: string;
  affected_files: string[];
  reference_patch: string;
  test_patch: string;
  instruction_markdown?: string;
  environment_fingerprint: {
    language: string;
    runtime_version: string;
    package_manager: string;
    base_docker_image: string;
    install_command: string;
    test_command: string;
  };
}

export interface GateAudit {
  status: 'PASSED' | 'FAILED' | 'SKIPPED';
  tests_run: number;
  tests_passed: number;
  tests_failed: number;
  duration_sec: number;
  reward_score: number;
  log_output?: string;
}

export interface ASTMutant {
  mutant_id: string;
  mutant_type: string;
  file_path: string;
  line_number: number;
  original_code_snippet: string;
  mutated_code_snippet: string;
  killed: boolean;
  verifier_log?: string;
  description?: string;
}

export interface VerifierState {
  task_id: string;
  current_gate: string;
  gate_history: string[];
  gate_audits: Record<string, GateAudit>;
  mutants: ASTMutant[];
  mutant_audit?: {
    status: 'PASSED' | 'FAILED';
    total_mutants: number;
    killed_mutants: number;
    survived_mutants: number;
    kill_rate: number;
    mutations: ASTMutant[];
  };
  ambiguity_audit?: {
    status: 'PASSED' | 'FAILED';
    score: number;
    symbols_checked: number;
    symbols_found: number;
    missing_symbols: string[];
    auto_patched: boolean;
  };
  is_approved: boolean;
}

export const FALLBACK_TASKS: TaskCandidate[] = [
  {
    task_id: "demo-py-rate-limiter",
    track: "track_a_git_time_travel",
    language: "python",
    title: "Token Bucket Rate Limiter Middleware",
    description: "Implement an in-memory token bucket rate limiting algorithm with burst capacity and refill rate controls.",
    difficulty: "MEDIUM",
    difficulty_explanation: "Requires thread-safe token refill calculation and sliding window boundary checks.",
    tags: ["python", "rate-limiting", "middleware", "concurrency"],
    base_commit: "7f8b9a1",
    target_commit: "c3e4d5f",
    affected_files: ["app/middleware/rate_limiter.py", "tests/test_rate_limiter.py"],
    reference_patch: `--- a/app/middleware/rate_limiter.py
+++ b/app/middleware/rate_limiter.py
@@ -1,4 +1,24 @@
+import time
+
+class TokenBucketRateLimiter:
+    def __init__(self, capacity: int, refill_rate_per_sec: float) -> None:
+        self.capacity = float(capacity)
+        self.refill_rate = float(refill_rate_per_sec)
+        self.tokens = float(capacity)
+        self.last_refill = time.time()
+
+    def acquire(self, tokens: int = 1) -> bool:
+        now = time.time()
+        elapsed = now - self.last_refill
+        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
+        self.last_refill = now
+        if self.tokens >= tokens:
+            self.tokens -= tokens
+            return True
+        return False`,
    test_patch: `--- a/tests/test_rate_limiter.py
+++ b/tests/test_rate_limiter.py
@@ -1,1 +1,15 @@
+from app.middleware.rate_limiter import TokenBucketRateLimiter
+
+def test_token_bucket_initial_capacity():
+    limiter = TokenBucketRateLimiter(capacity=5, refill_rate_per_sec=1.0)
+    assert limiter.acquire(5) is True
+    assert limiter.acquire(1) is False
+
+def test_token_bucket_refill():
+    import time
+    limiter = TokenBucketRateLimiter(capacity=2, refill_rate_per_sec=10.0)
+    assert limiter.acquire(2) is True
+    time.sleep(0.15)
+    assert limiter.acquire(1) is True`,
    environment_fingerprint: {
      language: "python",
      runtime_version: "3.11",
      package_manager: "poetry",
      base_docker_image: "python:3.11.8-slim-bookworm",
      install_command: "poetry install --no-interaction",
      test_command: "pytest tests/test_rate_limiter.py -v",
    },
    instruction_markdown: `# Task: Token Bucket Rate Limiter Middleware

## Overview
Implement an in-memory \`TokenBucketRateLimiter\` class in \`app/middleware/rate_limiter.py\` to enforce per-client rate limiting.

## Requirements
1. Implement class \`TokenBucketRateLimiter(capacity: int, refill_rate_per_sec: float)\`.
2. Implement method \`acquire(tokens: int = 1) -> bool\`:
   - Refills tokens proportional to elapsed time: \`min(capacity, tokens + elapsed * refill_rate)\`.
   - If available tokens $\\ge$ requested tokens, decrement and return \`True\`.
   - Otherwise, return \`False\` without altering the token balance.
3. Handle floating point precision and non-negative parameters.

## Verification
Verify the implementation with:
\`\`\`bash
pytest tests/test_rate_limiter.py -v
\`\`\`
All assertions must pass cleanly.`,
  },
  {
    task_id: "demo-ts-jwt-auth",
    track: "track_b_ast_frontier_seam",
    language: "typescript",
    title: "JWT Bearer Authentication Strategy",
    description: "Implement the abstract IAuthStrategy interface for validating Bearer tokens in incoming Express requests.",
    difficulty: "MEDIUM",
    difficulty_explanation: "Requires header token extraction, signature verification, and HTTP 401 error handling.",
    tags: ["typescript", "express", "jwt", "auth"],
    base_commit: "HEAD",
    affected_files: ["src/auth/jwt_strategy.ts", "test/auth/jwt_strategy.spec.ts"],
    reference_patch: `--- a/src/auth/jwt_strategy.ts
+++ b/src/auth/jwt_strategy.ts
@@ -1,1 +1,12 @@
+export interface IAuthStrategy {
+  authenticate(header: string): { userId: string } | null;
+}
+
+export class JwtAuthStrategy implements IAuthStrategy {
+  authenticate(header: string): { userId: string } | null {
+    if (!header || !header.startsWith('Bearer ')) return null;
+    const token = header.substring(7);
+    return token === 'valid_token' ? { userId: 'usr_123' } : null;
+  }
+}`,
    test_patch: `--- a/test/auth/jwt_strategy.spec.ts
+++ b/test/auth/jwt_strategy.spec.ts
@@ -1,1 +1,10 @@
+import { JwtAuthStrategy } from '../../src/auth/jwt_strategy';
+
+describe('JwtAuthStrategy', () => {
+  it('authenticates valid bearer token', () => {
+    const strategy = new JwtAuthStrategy();
+    expect(strategy.authenticate('Bearer valid_token')).toEqual({ userId: 'usr_123' });
+    expect(strategy.authenticate('Bearer invalid')).toBeNull();
+  });
+});`,
    environment_fingerprint: {
      language: "typescript",
      runtime_version: "20.11",
      package_manager: "pnpm",
      base_docker_image: "node:20.11-bookworm-slim",
      install_command: "pnpm install --frozen-lockfile",
      test_command: "pnpm test",
    },
    instruction_markdown: `# Task: JWT Bearer Authentication Strategy

## Overview
Implement the concrete \`JwtAuthStrategy\` conforming to \`IAuthStrategy\` in \`src/auth/jwt_strategy.ts\`.

## Requirements
1. Implement \`JwtAuthStrategy\` implementing \`IAuthStrategy\`:
   - \`authenticate(header: string): { userId: string } | null\`
2. Validate that \`header\` starts with \`'Bearer '\`.
3. Extract token slice and return \`{ userId: 'usr_123' }\` when token is \`'valid_token'\`.
4. Return \`null\` for missing, malformed, or invalid tokens.

## Verification
\`\`\`bash
pnpm test
\`\`\``,
  },
  {
    task_id: "demo-rust-lru-cache",
    track: "track_a_git_time_travel",
    language: "rust",
    title: "Bounded LRU Cache with Capacity Eviction",
    description: "Implement an algorithmic Least Recently Used (LRU) cache supporting O(1) get/put operations and eviction on capacity overflow.",
    difficulty: "HARD",
    difficulty_explanation: "Requires hash map + doubly linked list coordination with constant-time eviction ordering.",
    tags: ["rust", "algorithms", "caching", "data-structures", "cli"],
    base_commit: "e4a1b2c",
    target_commit: "f5b2c3d",
    affected_files: ["src/lru.rs", "tests/test_lru.rs"],
    reference_patch: `--- a/src/lru.rs
+++ b/src/lru.rs
@@ -1,1 +1,32 @@
+use std::collections::HashMap;
+
+pub struct LRUCache<K, V> {
+    capacity: usize,
+    map: HashMap<K, V>,
+    order: Vec<K>,
+}
+
+impl<K: Clone + Eq + std::hash::Hash, V: Clone> LRUCache<K, V> {
+    pub fn new(capacity: usize) -> Self {
+        Self { capacity, map: HashMap::new(), order: Vec::new() }
+    }
+    pub fn get(&mut self, key: &K) -> Option<&V> {
+        if let Some(pos) = self.order.iter().position(|x| x == key) {
+            let k = self.order.remove(pos);
+            self.order.push(k);
+            self.map.get(key)
+        } else {
+            None
+        }
+    }
+    pub fn put(&mut self, key: K, val: V) {
+        if self.map.len() >= self.capacity && !self.map.contains_key(&key) {
+            if !self.order.is_empty() {
+                let oldest = self.order.remove(0);
+                self.map.remove(&oldest);
+            }
+        }
+        self.map.insert(key.clone(), val);
+        if let Some(pos) = self.order.iter().position(|x| x == &key) {
+            self.order.remove(pos);
+        }
+        self.order.push(key);
+    }
+}`,
    test_patch: `--- a/tests/test_lru.rs
+++ b/tests/test_lru.rs
@@ -1,1 +1,15 @@
+use taskforge_lru::LRUCache;
+
+#[test]
+fn test_lru_basic_get_put() {
+    let mut cache = LRUCache::new(2);
+    cache.put(1, "one");
+    cache.put(2, "two");
+    assert_eq!(cache.get(&1), Some(&"one"));
+    cache.put(3, "three");
+    assert_eq!(cache.get(&2), None);
+    assert_eq!(cache.get(&3), Some(&"three"));
+}`,
    environment_fingerprint: {
      language: "rust",
      runtime_version: "1.76",
      package_manager: "cargo",
      base_docker_image: "rust:1.76-slim-bookworm",
      install_command: "cargo build",
      test_command: "cargo test",
    },
    instruction_markdown: `# Task: Bounded LRU Cache with Capacity Eviction

## Overview
Implement an algorithmic Least Recently Used (LRUCache) data structure in src/lru.rs.

## Requirements
1. Implement struct LRUCache<K, V> with methods:
   - new(capacity: usize) -> Self: Initialize cache with fixed capacity.
   - get(&mut self, key: &K) -> Option<&V>: Return reference to value if present, marking key as most recently used.
   - put(&mut self, key: K, val: V): Insert or update key-value pair. If capacity is exceeded, evict the least recently used key.
2. Ensure operations run in expected O(1) time complexity.
3. Handle zero capacity and duplicate keys gracefully.

## Verification
\`\`\`bash
cargo test
\`\`\`
All unit tests in tests/test_lru.rs must pass with zero failures.`,
  }
];

export const FALLBACK_VERIFIER_STATE: VerifierState = {
  task_id: "demo-py-rate-limiter",
  current_gate: "EXPORTED",
  gate_history: [
    "BASE_GREEN",
    "TEST_RED",
    "GOLD_GREEN",
    "MUTANT_RED",
    "HITL_APPROVAL",
    "EXPORTED"
  ],
  gate_audits: {
    base_green: {
      status: "PASSED",
      tests_run: 8,
      tests_passed: 8,
      tests_failed: 0,
      duration_sec: 2.14,
      reward_score: 1.0,
      log_output: "8 passed in 0.12s\nClean baseline confirmed at base_commit (7f8b9a1)."
    },
    test_red: {
      status: "PASSED",
      tests_run: 2,
      tests_passed: 0,
      tests_failed: 2,
      duration_sec: 1.89,
      reward_score: 0.0,
      log_output: "ImportError: cannot import name 'TokenBucketRateLimiter'\nAnti-vacuous gate passed: new feature tests fail on base_commit."
    },
    gold_green: {
      status: "PASSED",
      tests_run: 10,
      tests_passed: 10,
      tests_failed: 0,
      duration_sec: 3.05,
      reward_score: 1.0,
      log_output: "10 passed in 0.28s\nreward.txt = 1 (Harbor solvability verified)."
    }
  },
  mutants: [
    {
      mutant_id: "mut_1",
      mutant_type: "comparison_invert",
      file_path: "app/middleware/rate_limiter.py",
      line_number: 14,
      original_code_snippet: "self.tokens >= tokens",
      mutated_code_snippet: "self.tokens < tokens",
      killed: true,
      verifier_log: "FAILED tests/test_rate_limiter.py::test_token_bucket_initial_capacity",
      description: "Inverted capacity check >= to <"
    },
    {
      mutant_id: "mut_2",
      mutant_type: "return_none",
      file_path: "app/middleware/rate_limiter.py",
      line_number: 17,
      original_code_snippet: "return True",
      mutated_code_snippet: "return None",
      killed: true,
      verifier_log: "FAILED tests/test_rate_limiter.py::test_token_bucket_initial_capacity - assert None is True",
      description: "Erased return expression to None"
    },
    {
      mutant_id: "mut_3",
      mutant_type: "return_none",
      file_path: "app/middleware/rate_limiter.py",
      line_number: 18,
      original_code_snippet: "return False",
      mutated_code_snippet: "return None",
      killed: true,
      verifier_log: "FAILED tests/test_rate_limiter.py::test_token_bucket_initial_capacity - assert None is False",
      description: "Erased return expression to None"
    },
    {
      mutant_id: "mut_4",
      mutant_type: "boundary_shift",
      file_path: "app/middleware/rate_limiter.py",
      line_number: 12,
      original_code_snippet: "self.tokens + elapsed * self.refill_rate",
      mutated_code_snippet: "self.tokens + elapsed * self.refill_rate + 1",
      killed: true,
      verifier_log: "FAILED tests/test_rate_limiter.py::test_token_bucket_refill",
      description: "Shifted boundary constant by +1"
    },
    {
      mutant_id: "mut_5",
      mutant_type: "boundary_shift",
      file_path: "app/middleware/rate_limiter.py",
      line_number: 15,
      original_code_snippet: "self.tokens -= tokens",
      mutated_code_snippet: "self.tokens -= (tokens + 1)",
      killed: true,
      verifier_log: "FAILED tests/test_rate_limiter.py::test_token_bucket_refill",
      description: "Off-by-one boundary shift in token decrement"
    }
  ],
  mutant_audit: {
    status: "PASSED",
    total_mutants: 5,
    killed_mutants: 5,
    survived_mutants: 0,
    kill_rate: 1.0,
    mutations: []
  },
  ambiguity_audit: {
    status: "PASSED",
    score: 1.0,
    symbols_checked: 4,
    symbols_found: 4,
    missing_symbols: [],
    auto_patched: false
  },
  is_approved: true
};

export function getFallbackVerifierState(taskId: string): VerifierState {
  if (taskId === "demo-ts-jwt-auth") {
    const tsMutants: ASTMutant[] = [
      {
        mutant_id: "mut_ts_1",
        mutant_type: "comparison_invert",
        file_path: "src/auth/jwt_strategy.ts",
        line_number: 8,
        original_code_snippet: "!header.startsWith('Bearer ')",
        mutated_code_snippet: "header.startsWith('Bearer ')",
        killed: true,
        verifier_log: "FAILED test/auth/jwt_strategy.spec.ts::JwtAuthStrategy",
        description: "Invert header prefix check"
      },
      {
        mutant_id: "mut_ts_2",
        mutant_type: "return_none",
        file_path: "src/auth/jwt_strategy.ts",
        line_number: 10,
        original_code_snippet: "return token === 'valid_token' ? { userId: 'usr_123' } : null;",
        mutated_code_snippet: "return null;",
        killed: true,
        verifier_log: "FAILED test/auth/jwt_strategy.spec.ts::authenticates valid bearer token",
        description: "Always return null user"
      },
      {
        mutant_id: "mut_ts_3",
        mutant_type: "boundary_shift",
        file_path: "src/auth/jwt_strategy.ts",
        line_number: 9,
        original_code_snippet: "header.substring(7)",
        mutated_code_snippet: "header.substring(6)",
        killed: true,
        verifier_log: "FAILED test/auth/jwt_strategy.spec.ts::authenticates valid bearer token",
        description: "Off-by-one boundary shift in substring slice"
      },
      {
        mutant_id: "mut_ts_4",
        mutant_type: "statement_delete",
        file_path: "src/auth/jwt_strategy.ts",
        line_number: 10,
        original_code_snippet: "token === 'valid_token'",
        mutated_code_snippet: "token !== 'valid_token'",
        killed: true,
        verifier_log: "FAILED test/auth/jwt_strategy.spec.ts::authenticates valid bearer token",
        description: "Invert token string equality check"
      },
      {
        mutant_id: "mut_ts_5",
        mutant_type: "return_none",
        file_path: "src/auth/jwt_strategy.ts",
        line_number: 8,
        original_code_snippet: "return null;",
        mutated_code_snippet: "return { userId: 'anonymous' };",
        killed: true,
        verifier_log: "FAILED test/auth/jwt_strategy.spec.ts::rejects invalid bearer token",
        description: "Return fallback user instead of null"
      }
    ];

    return {
      task_id: taskId,
      current_gate: "EXPORTED",
      gate_history: ["BASE_GREEN", "TEST_RED", "GOLD_GREEN", "MUTANT_RED", "HITL_APPROVAL", "EXPORTED"],
      gate_audits: {
        base_green: {
          status: "PASSED",
          tests_run: 6,
          tests_passed: 6,
          tests_failed: 0,
          duration_sec: 1.15,
          reward_score: 1.0,
          log_output: "All 6 existing test suites pass on baseline HEAD."
        },
        test_red: {
          status: "PASSED",
          tests_run: 1,
          tests_passed: 0,
          tests_failed: 1,
          duration_sec: 0.94,
          reward_score: 0.0,
          log_output: "Cannot find module '../../src/auth/jwt_strategy'. Anti-vacuous gate passed."
        },
        gold_green: {
          status: "PASSED",
          tests_run: 7,
          tests_passed: 7,
          tests_failed: 0,
          duration_sec: 1.82,
          reward_score: 1.0,
          log_output: "7 passed. reward.txt = 1."
        }
      },
      mutants: tsMutants,
      mutant_audit: {
        status: "PASSED",
        total_mutants: 5,
        killed_mutants: 5,
        survived_mutants: 0,
        kill_rate: 1.0,
        mutations: tsMutants
      },
      ambiguity_audit: {
        status: "PASSED",
        score: 1.0,
        symbols_checked: 5,
        symbols_found: 5,
        missing_symbols: [],
        auto_patched: false
      },
      is_approved: true
    };
  }

  if (taskId === "demo-rust-lru-cache") {
    const rsMutants: ASTMutant[] = [
      {
        mutant_id: "mut_rs_1",
        mutant_type: "comparison_invert",
        file_path: "src/lru.rs",
        line_number: 23,
        original_code_snippet: "self.map.len() >= self.capacity",
        mutated_code_snippet: "self.map.len() < self.capacity",
        killed: true,
        verifier_log: "FAILED tests/test_lru.rs::test_lru_basic_get_put",
        description: "Invert capacity eviction condition"
      },
      {
        mutant_id: "mut_rs_2",
        mutant_type: "boundary_shift",
        file_path: "src/lru.rs",
        line_number: 25,
        original_code_snippet: "self.order.remove(0)",
        mutated_code_snippet: "self.order.remove(self.order.len() - 1)",
        killed: true,
        verifier_log: "FAILED tests/test_lru.rs::test_lru_basic_get_put - evicted MRU instead of LRU",
        description: "Evict newest element instead of oldest"
      },
      {
        mutant_id: "mut_rs_3",
        mutant_type: "return_none",
        file_path: "src/lru.rs",
        line_number: 19,
        original_code_snippet: "None",
        mutated_code_snippet: "self.map.values().next()",
        killed: true,
        verifier_log: "FAILED tests/test_lru.rs::test_lru_basic_get_put - expected None for evicted key",
        description: "Return arbitrary value on missing key"
      },
      {
        mutant_id: "mut_rs_4",
        mutant_type: "statement_delete",
        file_path: "src/lru.rs",
        line_number: 16,
        original_code_snippet: "self.order.push(k);",
        mutated_code_snippet: "// removed recency update",
        killed: true,
        verifier_log: "FAILED tests/test_lru.rs::test_lru_eviction_order",
        description: "Omit re-ordering key on cache hit"
      },
      {
        mutant_id: "mut_rs_5",
        mutant_type: "statement_delete",
        file_path: "src/lru.rs",
        line_number: 27,
        original_code_snippet: "self.map.remove(&oldest);",
        mutated_code_snippet: "// map removal skipped",
        killed: true,
        verifier_log: "FAILED tests/test_lru.rs::test_lru_basic_get_put - key not evicted",
        description: "Omit map entry eviction"
      }
    ];

    return {
      task_id: taskId,
      current_gate: "EXPORTED",
      gate_history: ["BASE_GREEN", "TEST_RED", "GOLD_GREEN", "MUTANT_RED", "HITL_APPROVAL", "EXPORTED"],
      gate_audits: {
        base_green: {
          status: "PASSED",
          tests_run: 12,
          tests_passed: 12,
          tests_failed: 0,
          duration_sec: 1.45,
          reward_score: 1.0,
          log_output: "12 passed in 0.08s at base_commit e4a1b2c."
        },
        test_red: {
          status: "PASSED",
          tests_run: 1,
          tests_passed: 0,
          tests_failed: 1,
          duration_sec: 0.88,
          reward_score: 0.0,
          log_output: "error[E0432]: unresolved import `taskforge_lru::LRUCache`. Anti-vacuous gate passed."
        },
        gold_green: {
          status: "PASSED",
          tests_run: 13,
          tests_passed: 13,
          tests_failed: 0,
          duration_sec: 2.11,
          reward_score: 1.0,
          log_output: "13 passed in 0.14s inside Harbor verifier container. reward.txt = 1."
        }
      },
      mutants: rsMutants,
      mutant_audit: {
        status: "PASSED",
        total_mutants: 5,
        killed_mutants: 5,
        survived_mutants: 0,
        kill_rate: 1.0,
        mutations: rsMutants
      },
      ambiguity_audit: {
        status: "PASSED",
        score: 1.0,
        symbols_checked: 6,
        symbols_found: 6,
        missing_symbols: [],
        auto_patched: false
      },
      is_approved: true
    };
  }

  return FALLBACK_VERIFIER_STATE;
}

