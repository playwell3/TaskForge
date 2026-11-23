#!/bin/bash
set -euo pipefail

mkdir -p /logs/verifier
REWARD_FILE="/logs/verifier/reward.txt"

echo 'TaskForge Verifier starting...'
cd /workspace

# Apply feature test patch if needed
patch -p1 << 'EOF' || true
--- a/tests/test_lru.rs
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
EOF

# Run test suite: cargo test
if cargo test; then
    echo "1" > "$REWARD_FILE"
    echo "Verification Passed: Reward = 1"
    exit 0
else
    echo "0" > "$REWARD_FILE"
    echo "Verification Failed: Reward = 0"
    exit 0
fi
