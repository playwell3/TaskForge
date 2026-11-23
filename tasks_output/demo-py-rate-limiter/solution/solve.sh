#!/bin/bash
set -euo pipefail

echo 'Applying TaskForge reference solution patch...'
cd /workspace

patch -p1 << 'EOF'
--- a/app/middleware/rate_limiter.py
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
EOF

echo 'Reference solution successfully applied.'
