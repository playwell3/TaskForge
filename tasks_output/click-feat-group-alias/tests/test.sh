#!/bin/bash
set -euo pipefail

mkdir -p /logs/verifier
REWARD_FILE="/logs/verifier/reward.txt"

echo 'TaskForge Verifier starting...'
cd /workspace

# Apply feature test patch if needed
patch -p1 << 'EOF' || true
--- a/tests/test_feat_group_alias.py
+++ b/tests/test_feat_group_alias.py
@@ -0,0 +1,22 @@
+import pytest
+import click
+from click.testing import CliRunner
+
+def test_group_alias_invokes_target_command():
+    @click.group()
+    def cli():
+        pass
+    @cli.command()
+    def status():
+        click.echo('all-green')
+    cli.add_alias('st', 'status')
+    res = CliRunner().invoke(cli, ['st'])
+    assert res.exit_code == 0
+    assert res.output.strip() == 'all-green'
+
+def test_group_alias_unknown_target_raises():
+    @click.group()
+    def cli():
+        pass
+    with pytest.raises(KeyError, match='missing'):
+        cli.add_alias('m', 'missing')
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
