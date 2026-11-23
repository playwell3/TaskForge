"""Precomputed offline demo dataset and mock telemetry fixtures.

Enforces Invariant 6 (Fail-Safe Demo Resilience): enables the complete
TaskForge system to run and demonstrate 100% offline without live Docker,
git repositories, or external LLM API keys.
"""
from __future__ import annotations

import datetime
from typing import List

from app.schemas.repo import (
    ASTDiff,
    ASTSymbol,
    ASTSymbolType,
    EnvironmentFingerprint,
    FrontierSeam,
    HistoricalCommitCandidate,
    SeamType,
    SupportedLanguage,
)
from app.schemas.task import (
    AmbiguityAudit,
    GateAudit,
    GateStatus,
    HarborLintAudit,
    MutantAudit,
    TaskCandidate,
    TaskDifficulty,
    TaskTrack,
    ValidationEvidence,
)
from app.schemas.verifier import ASTMutant, MutantType, VerifierGate, VerifierState


def get_demo_tasks() -> List[TaskCandidate]:
    """Return pre-calculated, verified task candidates across languages and tracks."""
    # 1. Track A: Python Token Bucket Rate Limiter
    fp_python = EnvironmentFingerprint(
        language=SupportedLanguage.PYTHON,
        runtime_version="3.11",
        package_manager="poetry",
        base_docker_image="python:3.11.8-slim-bookworm@sha256:d19ae46a81b22e11e3b6eb43e18a8039dfdfbc576a927a4e6ff1b37b0eb3c46d",
        install_command="poetry install --no-interaction",
        test_command="pytest tests/test_rate_limiter.py -v",
        environment_variables={"REDIS_URL": "redis://localhost:6379/0"},
    )

    task_1 = TaskCandidate(
        task_id="demo-py-rate-limiter",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.PYTHON,
        title="Token Bucket Rate Limiter Middleware",
        description="Implement an in-memory token bucket rate limiting algorithm with burst capacity and refill rate controls.",
        difficulty=TaskDifficulty.MEDIUM,
        difficulty_explanation="Requires thread-safe token refill calculation and sliding window boundary checks.",
        tags=["python", "rate-limiting", "middleware", "concurrency"],
        base_commit="7f8b9a1",
        target_commit="c3e4d5f",
        affected_files=["app/middleware/rate_limiter.py", "tests/test_rate_limiter.py"],
        reference_patch="""--- a/app/middleware/rate_limiter.py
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
+        return False
""",
        test_patch="""--- a/tests/test_rate_limiter.py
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
+    assert limiter.acquire(1) is True
""",
        environment_fingerprint=fp_python,
        instruction_markdown=r"""# Task: Token Bucket Rate Limiter Middleware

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
""",
    )

    # 2. Track B: TypeScript Express JWT Auth Frontier Seam
    fp_node = EnvironmentFingerprint(
        language=SupportedLanguage.TYPESCRIPT,
        runtime_version="20.11",
        package_manager="pnpm",
        base_docker_image="node:20.11.1-bookworm-slim@sha256:72c499c086ebc0c7a82c40c6c4c5a31a9805903b44b82fb8f1d35503b0c618dc",
        install_command="pnpm install --frozen-lockfile",
        test_command="pnpm test",
    )

    task_2 = TaskCandidate(
        task_id="demo-ts-jwt-auth",
        track=TaskTrack.TRACK_B_AST_FRONTIER_SEAM,
        language=SupportedLanguage.TYPESCRIPT,
        title="JWT Bearer Authentication Strategy",
        description="Implement the abstract IAuthStrategy interface for validating Bearer tokens in incoming Express requests.",
        difficulty=TaskDifficulty.MEDIUM,
        difficulty_explanation="Requires header token extraction, signature verification, and HTTP 401 error handling.",
        tags=["typescript", "express", "jwt", "auth"],
        base_commit="HEAD",
        affected_files=["src/auth/jwt_strategy.ts", "test/auth/jwt_strategy.spec.ts"],
        reference_patch="""--- a/src/auth/jwt_strategy.ts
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
+}
""",
        test_patch="""--- a/test/auth/jwt_strategy.spec.ts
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
+});
""",
        environment_fingerprint=fp_node,
        instruction_markdown="""# Task: JWT Bearer Authentication Strategy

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
""",
    )

    # 3. Track A: Rust Algorithmic CLI Tool: Concurrent LRU Cache
    fp_rust = EnvironmentFingerprint(
        language=SupportedLanguage.RUST,
        runtime_version="1.76",
        package_manager="cargo",
        base_docker_image="rust:1.76.0-slim-bookworm@sha256:cb2e59df0e318f72c3d5260aa7b049684346e27a6fcae33bb5d81bc9ebaa3c02",
        install_command="cargo build",
        test_command="cargo test",
    )

    task_3 = TaskCandidate(
        task_id="demo-rust-lru-cache",
        track=TaskTrack.TRACK_A_GIT_TIME_TRAVEL,
        language=SupportedLanguage.RUST,
        title="Bounded LRU Cache with Capacity Eviction",
        description="Implement an algorithmic Least Recently Used (LRU) cache supporting O(1) get/put operations and eviction on capacity overflow.",
        difficulty=TaskDifficulty.HARD,
        difficulty_explanation="Requires hash map + doubly linked list coordination with constant-time eviction ordering.",
        tags=["rust", "algorithms", "caching", "data-structures", "cli"],
        base_commit="e4a1b2c",
        target_commit="f5b2c3d",
        affected_files=["src/lru.rs", "tests/test_lru.rs"],
        reference_patch="""--- a/src/lru.rs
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
+}
""",
        test_patch="""--- a/tests/test_lru.rs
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
+}
""",
        environment_fingerprint=fp_rust,
        instruction_markdown="""# Task: Bounded LRU Cache with Capacity Eviction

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
""",
    )

    return [task_1, task_2, task_3]


def get_demo_verifier_state(task_id: str = "demo-py-rate-limiter") -> VerifierState:
    """Return simulated complete 4-gate verification state with full evidence audit."""
    tasks = {t.task_id: t for t in get_demo_tasks()}
    candidate = tasks.get(task_id, get_demo_tasks()[0])

    if task_id == "demo-ts-jwt-auth":
        mutants = [
            ASTMutant(
                mutant_id="mut_ts_1",
                file_path="src/auth/jwt_strategy.ts",
                line_number=8,
                mutant_type=MutantType.COMPARISON_INVERT,
                original_code_snippet="!header.startsWith('Bearer ')",
                mutated_code_snippet="header.startsWith('Bearer ')",
                killed=True,
                verifier_log="FAILED test/auth/jwt_strategy.spec.ts::JwtAuthStrategy",
                description="Invert header prefix check",
            ),
            ASTMutant(
                mutant_id="mut_ts_2",
                file_path="src/auth/jwt_strategy.ts",
                line_number=10,
                mutant_type=MutantType.RETURN_NONE,
                original_code_snippet="return token === 'valid_token' ? { userId: 'usr_123' } : null;",
                mutated_code_snippet="return null;",
                killed=True,
                verifier_log="FAILED test/auth/jwt_strategy.spec.ts::authenticates valid bearer token",
                description="Always return null user",
            ),
            ASTMutant(
                mutant_id="mut_ts_3",
                file_path="src/auth/jwt_strategy.ts",
                line_number=9,
                mutant_type=MutantType.BOUNDARY_SHIFT,
                original_code_snippet="header.substring(7)",
                mutated_code_snippet="header.substring(6)",
                killed=True,
                verifier_log="FAILED test/auth/jwt_strategy.spec.ts::authenticates valid bearer token",
                description="Off-by-one boundary shift in substring slice",
            ),
            ASTMutant(
                mutant_id="mut_ts_4",
                file_path="src/auth/jwt_strategy.ts",
                line_number=10,
                mutant_type=MutantType.STATEMENT_DELETE,
                original_code_snippet="token === 'valid_token'",
                mutated_code_snippet="token !== 'valid_token'",
                killed=True,
                verifier_log="FAILED test/auth/jwt_strategy.spec.ts::authenticates valid bearer token",
                description="Invert token string equality check",
            ),
            ASTMutant(
                mutant_id="mut_ts_5",
                file_path="src/auth/jwt_strategy.ts",
                line_number=8,
                mutant_type=MutantType.RETURN_NONE,
                original_code_snippet="return null;",
                mutated_code_snippet="return { userId: 'anonymous' };",
                killed=True,
                verifier_log="FAILED test/auth/jwt_strategy.spec.ts::rejects invalid bearer token",
                description="Return fallback user instead of null",
            ),
        ]
    elif task_id == "demo-rust-lru-cache":
        mutants = [
            ASTMutant(
                mutant_id="mut_rs_1",
                file_path="src/lru.rs",
                line_number=23,
                mutant_type=MutantType.COMPARISON_INVERT,
                original_code_snippet="self.map.len() >= self.capacity",
                mutated_code_snippet="self.map.len() < self.capacity",
                killed=True,
                verifier_log="FAILED tests/test_lru.rs::test_lru_basic_get_put",
                description="Invert capacity eviction condition",
            ),
            ASTMutant(
                mutant_id="mut_rs_2",
                file_path="src/lru.rs",
                line_number=25,
                mutant_type=MutantType.BOUNDARY_SHIFT,
                original_code_snippet="self.order.remove(0)",
                mutated_code_snippet="self.order.remove(self.order.len() - 1)",
                killed=True,
                verifier_log="FAILED tests/test_lru.rs::test_lru_basic_get_put - evicted MRU instead of LRU",
                description="Evict newest element instead of oldest",
            ),
            ASTMutant(
                mutant_id="mut_rs_3",
                file_path="src/lru.rs",
                line_number=19,
                mutant_type=MutantType.RETURN_NONE,
                original_code_snippet="None",
                mutated_code_snippet="self.map.values().next()",
                killed=True,
                verifier_log="FAILED tests/test_lru.rs::test_lru_basic_get_put - expected None for evicted key",
                description="Return arbitrary value on missing key",
            ),
            ASTMutant(
                mutant_id="mut_rs_4",
                file_path="src/lru.rs",
                line_number=16,
                mutant_type=MutantType.STATEMENT_DELETE,
                original_code_snippet="self.order.push(k);",
                mutated_code_snippet="// removed recency update",
                killed=True,
                verifier_log="FAILED tests/test_lru.rs::test_lru_eviction_order",
                description="Omit re-ordering key on cache hit",
            ),
            ASTMutant(
                mutant_id="mut_rs_5",
                file_path="src/lru.rs",
                line_number=27,
                mutant_type=MutantType.STATEMENT_DELETE,
                original_code_snippet="self.map.remove(&oldest);",
                mutated_code_snippet="// map removal skipped",
                killed=True,
                verifier_log="FAILED tests/test_lru.rs::test_lru_basic_get_put - key not evicted",
                description="Omit map entry eviction",
            ),
        ]
    else:
        mutants = [
            ASTMutant(
                mutant_id="mut_1",
                file_path="app/middleware/rate_limiter.py",
                line_number=14,
                mutant_type=MutantType.COMPARISON_INVERT,
                original_code_snippet="self.tokens >= tokens",
                mutated_code_snippet="self.tokens < tokens",
                killed=True,
                verifier_log="FAILED tests/test_rate_limiter.py::test_token_bucket_initial_capacity",
                description="Invert capacity comparison operator",
            ),
            ASTMutant(
                mutant_id="mut_2",
                file_path="app/middleware/rate_limiter.py",
                line_number=17,
                mutant_type=MutantType.RETURN_NONE,
                original_code_snippet="return True",
                mutated_code_snippet="return None",
                killed=True,
                verifier_log="FAILED tests/test_rate_limiter.py::test_token_bucket_initial_capacity - assert None is True",
                description="Erase return True to None",
            ),
            ASTMutant(
                mutant_id="mut_3",
                file_path="app/middleware/rate_limiter.py",
                line_number=18,
                mutant_type=MutantType.RETURN_NONE,
                original_code_snippet="return False",
                mutated_code_snippet="return None",
                killed=True,
                verifier_log="FAILED tests/test_rate_limiter.py::test_token_bucket_initial_capacity - assert None is False",
                description="Erase return False to None",
            ),
            ASTMutant(
                mutant_id="mut_4",
                file_path="app/middleware/rate_limiter.py",
                line_number=12,
                mutant_type=MutantType.BOUNDARY_SHIFT,
                original_code_snippet="self.tokens + elapsed * self.refill_rate",
                mutated_code_snippet="self.tokens + elapsed * self.refill_rate + 1",
                killed=True,
                verifier_log="FAILED tests/test_rate_limiter.py::test_token_bucket_refill",
                description="Shift boundary value by +1",
            ),
            ASTMutant(
                mutant_id="mut_5",
                file_path="app/middleware/rate_limiter.py",
                line_number=15,
                mutant_type=MutantType.BOUNDARY_SHIFT,
                original_code_snippet="self.tokens -= tokens",
                mutated_code_snippet="self.tokens -= (tokens + 1)",
                killed=True,
                verifier_log="FAILED tests/test_rate_limiter.py::test_token_bucket_refill",
                description="Shift decrement boundary by +1",
            ),
        ]

    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    gate_audits = {
        "base_green": GateAudit(
            status=GateStatus.PASSED,
            tests_run=8,
            tests_passed=8,
            tests_failed=0,
            duration_sec=2.14,
            reward_score=1.0,
            log_output="8 passed in 0.12s\nClean baseline confirmed at base_commit.",
        ),
        "test_red": GateAudit(
            status=GateStatus.PASSED,
            tests_run=2,
            tests_passed=0,
            tests_failed=2,
            duration_sec=1.89,
            reward_score=0.0,
            log_output="ImportError: cannot import name 'TokenBucketRateLimiter'\nAnti-vacuous gate passed.",
        ),
        "gold_green": GateAudit(
            status=GateStatus.PASSED,
            tests_run=10,
            tests_passed=10,
            tests_failed=0,
            duration_sec=3.05,
            reward_score=1.0,
            log_output="10 passed in 0.28s\nReward output: 1.0 (Harbor spec met).",
        ),
    }

    mutant_audit = MutantAudit(
        status=GateStatus.PASSED,
        total_mutants=5,
        killed_mutants=5,
        survived_mutants=0,
        kill_rate=1.0,
        mutations=[m.model_dump() for m in mutants],
    )

    ambiguity_audit = AmbiguityAudit(
        status=GateStatus.PASSED,
        score=1.0,
        symbols_checked=4,
        symbols_found=4,
        missing_symbols=[],
        auto_patched=False,
    )

    harbor_lint = HarborLintAudit(
        status=GateStatus.PASSED,
        errors_count=0,
        warnings_count=0,
        findings=[],
    )

    evidence = ValidationEvidence(
        task_id=task_id,
        generated_at=now,
        specification_version="1.4",
        provenance={
            "track": candidate.track.value,
            "base_commit": candidate.base_commit,
            "target_commit": candidate.target_commit,
        },
        verification_audit={
            "gate_1_base_green": gate_audits["base_green"].model_dump(),
            "gate_2_test_red": gate_audits["test_red"].model_dump(),
            "gate_3_gold_green": gate_audits["gold_green"].model_dump(),
            "gate_4_mutant_red": mutant_audit.model_dump(),
        },
        ambiguity_audit=ambiguity_audit,
        harbor_lint=harbor_lint,
    )

    return VerifierState(
        task_id=task_id,
        candidate=candidate,
        current_gate=VerifierGate.EXPORTED,
        gate_history=[
            VerifierGate.BASE_GREEN,
            VerifierGate.TEST_RED,
            VerifierGate.GOLD_GREEN,
            VerifierGate.MUTANT_RED,
            VerifierGate.HITL_APPROVAL,
            VerifierGate.EXPORTED,
        ],
        gate_audits=gate_audits,
        mutants=mutants,
        mutant_audit=mutant_audit,
        ambiguity_audit=ambiguity_audit,
        harbor_lint_audit=harbor_lint,
        validation_evidence=evidence,
        is_approved=True,
    )


if __name__ == "__main__":
    from pathlib import Path
    from app.services.task_packager import TaskPackager

    packager = TaskPackager()
    output_base = Path(__file__).resolve().parent.parent.parent.parent / "tasks_output"
    output_base.mkdir(parents=True, exist_ok=True)

    demo_tasks = get_demo_tasks()
    print(f"[*] Packaging {len(demo_tasks)} demo benchmark tasks to {output_base}...")
    for candidate in demo_tasks:
        pkg = packager.package_task(candidate, output_dir=str(output_base))
        print(f"  [✓] Packaged Harbor task: {candidate.task_id} -> {pkg.task_dir}")
    print("[*] Demo task export complete.")

