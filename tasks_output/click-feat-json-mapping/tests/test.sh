#!/bin/bash
set -euo pipefail

mkdir -p /logs/verifier
REWARD_FILE="/logs/verifier/reward.txt"

echo 'TaskForge Verifier starting...'
cd /workspace

# Apply feature test patch if needed
patch -p1 << 'EOF' || true
--- a/tests/test_feat_json_mapping.py
+++ b/tests/test_feat_json_mapping.py
@@ -0,0 +1,28 @@
+import click
+from click.testing import CliRunner
+
+def test_json_mapping_valid_object():
+    @click.command()
+    @click.option('--cfg', type=click.types.JSON_MAPPING, required=True)
+    def cmd(cfg):
+        click.echo(f"{cfg['env']}:{cfg['retries']}")
+    res = CliRunner().invoke(cmd, ['--cfg', '{"env": "prod", "retries": 3}'])
+    assert res.exit_code == 0
+    assert res.output.strip() == 'prod:3'
+
+def test_json_mapping_rejects_list():
+    @click.command()
+    @click.option('--cfg', type=click.types.JSON_MAPPING, required=True)
+    def cmd(cfg):
+        click.echo(cfg)
+    res = CliRunner().invoke(cmd, ['--cfg', '[1, 2, 3]'])
+    assert res.exit_code == 2
+    assert 'Expected a JSON object mapping' in res.output
+
+def test_json_mapping_rejects_malformed():
+    @click.command()
+    @click.option('--cfg', type=click.types.JSON_MAPPING, required=True)
+    def cmd(cfg):
+        click.echo(cfg)
+    res = CliRunner().invoke(cmd, ['--cfg', '{bad'])
+    assert res.exit_code == 2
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
