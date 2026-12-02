#!/bin/bash
set -euo pipefail

echo 'Applying TaskForge reference solution patch...'
cd /workspace

patch -p1 << 'EOF'
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -550,6 +550,17 @@
             "auto_envvar_prefix": self.auto_envvar_prefix,
         }
 
+    def record_timing(self, label: str, duration_ms: float) -> None:
+        """Record a non-negative timing metric (in ms) on this Context."""
+        if duration_ms < 0:
+            raise ValueError("duration_ms must be non-negative.")
+        timings = self.meta.setdefault("_click_timings", {})
+        timings[label] = float(duration_ms)
+
+    def get_timings(self) -> dict[str, float]:
+        """Return a shallow copy of recorded timings for this Context."""
+        return dict(self.meta.get("_click_timings", {}))
+
     def __enter__(self) -> Self:
         self._depth += 1
         push_context(self)
EOF

echo 'Reference solution successfully applied.'
