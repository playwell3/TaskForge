#!/bin/bash
set -euo pipefail

mkdir -p /logs/verifier
REWARD_FILE="/logs/verifier/reward.txt"

echo 'TaskForge Verifier starting...'
cd /workspace

# Apply feature test patch if needed
patch -p1 << 'EOF' || true
--- a/tests/test_rate_limiter.py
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
EOF

# Run test suite: pytest tests/test_rate_limiter.py -v
if pytest tests/test_rate_limiter.py -v; then
    echo "1" > "$REWARD_FILE"
    echo "Verification Passed: Reward = 1"
    exit 0
else
    echo "0" > "$REWARD_FILE"
    echo "Verification Failed: Reward = 0"
    exit 0
fi
