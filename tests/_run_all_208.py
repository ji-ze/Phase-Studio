"""Run every Phase Studio regression script and tally results."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
tests = sorted((ROOT / 'tests').glob('test_*.py'))
passed = failed = 0
failures = []
for test in tests:
    result = subprocess.run([PY, str(test)], cwd=str(ROOT / 'tests'),
                            capture_output=True, text=True, timeout=1200)
    ok = result.returncode == 0
    if ok:
        passed += 1
    else:
        failed += 1
        failures.append((test.name, result.stdout[-400:], result.stderr[-400:]))
    print(('PASS ' if ok else 'FAIL ') + test.name, flush=True)
print(f'--- {passed} passed, {failed} failed of {len(tests)} ---')
for name, out, err in failures:
    print('=' * 20, name)
    print(out)
    print(err)
sys.exit(1 if failures else 0)
