#!/bin/bash
set -euo pipefail

echo 'Applying TaskForge reference solution patch...'
cd /workspace

patch -p1 << 'EOF'
--- a/src/click/testing.py
+++ b/src/click/testing.py
@@ -290,6 +290,15 @@
         return self.output_bytes.decode(self.runner.charset, "replace").replace(
             "\r\n", "\n"
         )
+
+    def json(self) -> t.Any:
+        """Parse result.stdout as JSON, raising ValueError if empty or invalid."""
+        import json
+
+        text = self.stdout.strip()
+        if not text:
+            raise ValueError("Result stdout is empty; cannot parse JSON.")
+        return json.loads(text)
 
     @property
     def stdout(self) -> str:
EOF

echo 'Reference solution successfully applied.'
