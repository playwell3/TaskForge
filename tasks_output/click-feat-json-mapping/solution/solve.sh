#!/bin/bash
set -euo pipefail

echo 'Applying TaskForge reference solution patch...'
cd /workspace

patch -p1 << 'EOF'
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -1435,3 +1435,27 @@
     default: str
     range: str
     required: str
+
+
+class JsonMappingParamType(ParamType):
+    name = "json_mapping"
+
+    def convert(
+        self, value: t.Any, param: Parameter | None, ctx: Context | None
+    ) -> dict[str, t.Any]:
+        import json
+
+        if isinstance(value, dict):
+            return value
+        if not isinstance(value, str):
+            self.fail(f"{value!r} is not a valid JSON mapping.", param, ctx)
+        try:
+            parsed = json.loads(value)
+        except json.JSONDecodeError as exc:
+            self.fail(f"Invalid JSON mapping: {exc}", param, ctx)
+        if not isinstance(parsed, dict):
+            self.fail("Expected a JSON object mapping.", param, ctx)
+        return parsed
+
+
+JSON_MAPPING: t.Final[JsonMappingParamType] = JsonMappingParamType()
EOF

echo 'Reference solution successfully applied.'
