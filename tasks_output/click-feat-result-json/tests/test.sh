#!/bin/bash
set -euo pipefail

mkdir -p /logs/verifier
REWARD_FILE="/logs/verifier/reward.txt"

echo 'TaskForge Verifier starting...'
cd /workspace

# Apply feature test patch if needed
patch -p1 << 'EOF' || true
--- a/tests/test_feat_result_json.py
+++ b/tests/test_feat_result_json.py
@@ -0,0 +1,27 @@
+import json
+import pytest
+import click
+from click.testing import CliRunner
+
+def test_result_json_parses_stdout():
+    @click.command()
+    def cmd():
+        click.echo(json.dumps({'ok': True, 'count': 4}))
+    res = CliRunner().invoke(cmd)
+    assert res.json() == {'ok': True, 'count': 4}
+
+def test_result_json_empty_raises():
+    @click.command()
+    def cmd():
+        pass
+    res = CliRunner().invoke(cmd)
+    with pytest.raises(ValueError, match='empty'):
+        res.json()
+
+def test_result_json_invalid_raises():
+    @click.command()
+    def cmd():
+        click.echo('not-json')
+    res = CliRunner().invoke(cmd)
+    with pytest.raises(ValueError):
+        res.json()
EOF

python3 - << 'PYEOF'
import json, subprocess, sys
from pathlib import Path

f2p = json.loads(Path('/tests/fail_to_pass.json').read_text(encoding='utf-8'))
p2p = json.loads(Path('/tests/pass_to_pass.json').read_text(encoding='utf-8'))
reward_file = Path('/logs/verifier/reward.txt')

if p2p:
    reg = subprocess.run(['pytest', '-q', *p2p], check=False)
    if reg.returncode != 0:
        reward_file.write_text('0.0\n', encoding='utf-8')
        print('Regression test failed: Reward = 0.0')
        sys.exit(0)

if not f2p:
    reward_file.write_text('1.0\n', encoding='utf-8')
    sys.exit(0)

passed = sum(1 for t in f2p if subprocess.run(['pytest', '-q', t], check=False).returncode == 0)
score = round(passed / len(f2p), 4)
reward_file.write_text(f'{score}\n', encoding='utf-8')
print(f'Feature tests passed: {passed}/{len(f2p)} -> Reward = {score}')
PYEOF
exit 0
