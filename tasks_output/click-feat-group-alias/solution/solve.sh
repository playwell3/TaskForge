#!/bin/bash
set -euo pipefail

echo 'Applying TaskForge reference solution patch...'
cd /workspace

patch -p1 << 'EOF'
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -1956,11 +1956,20 @@
 
         return decorator
 
+    def add_alias(self, alias: str, target: str) -> None:
+        """Register a command alias pointing to an existing command name."""
+        if target not in self.commands:
+            raise KeyError(f"Unknown target command: {target!r}")
+        aliases = getattr(self, "_aliases", None)
+        if aliases is None:
+            aliases = {}
+            self._aliases = aliases
+        aliases[alias] = target
+
     def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
-        """Given a context and a command name, this returns a :class:`Command`
-        object if it exists or returns ``None``.
-        """
-        return self.commands.get(cmd_name)
+        aliases = getattr(self, "_aliases", {})
+        resolved = aliases.get(cmd_name, cmd_name)
+        return self.commands.get(resolved)
 
     def list_commands(self, ctx: Context) -> list[str]:
         """Returns a list of subcommand names in the order they should appear."""
EOF

echo 'Reference solution successfully applied.'
