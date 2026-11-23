#!/bin/bash
set -euo pipefail

mkdir -p /logs/verifier
REWARD_FILE="/logs/verifier/reward.txt"

echo 'TaskForge Verifier starting...'
cd /workspace

# Apply feature test patch if needed
patch -p1 << 'EOF' || true
--- a/test/auth/jwt_strategy.spec.ts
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
EOF

# Run test suite: pnpm test
if pnpm test; then
    echo "1" > "$REWARD_FILE"
    echo "Verification Passed: Reward = 1"
    exit 0
else
    echo "0" > "$REWARD_FILE"
    echo "Verification Failed: Reward = 0"
    exit 0
fi
