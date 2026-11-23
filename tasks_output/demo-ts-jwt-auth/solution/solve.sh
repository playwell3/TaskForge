#!/bin/bash
set -euo pipefail

echo 'Applying TaskForge reference solution patch...'
cd /workspace

patch -p1 << 'EOF'
--- a/src/auth/jwt_strategy.ts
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
EOF

echo 'Reference solution successfully applied.'
