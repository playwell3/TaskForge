#!/bin/bash
set -euo pipefail

echo 'Applying TaskForge reference solution patch...'
cd /workspace

patch -p1 << 'EOF'
--- a/src/click/formatting.py
+++ b/src/click/formatting.py
@@ -294,6 +294,15 @@
         finally:
             self.dedent()
 
+    def write_key_values(self, pairs: cabc.Iterable[tuple[str, str]], sep: str = ": ") -> None:
+        """Write aligned key-value pairs indented in the current section."""
+        items = list(pairs)
+        if not items:
+            return
+        max_k = max(len(k) for k, _ in items)
+        for key, val in items:
+            self.write_text(f"{key.ljust(max_k)}{sep}{val}")
+
     def getvalue(self) -> str:
         """Returns the buffer contents."""
         return "".join(self.buffer)
EOF

echo 'Reference solution successfully applied.'
