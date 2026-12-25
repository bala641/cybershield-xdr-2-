#!/usr/bin/env python
"""Simple test runner to capture results."""
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=no"],
    capture_output=True,
    text=True
)

print(result.stdout)
print(result.stderr)

# Find summary line
for line in result.stdout.split('\n'):
    if 'passed' in line or 'failed' in line or 'skipped' in line:
        print(f"\n==> {line}")

print(f"\nExit code: {result.returncode}")
sys.exit(result.returncode)
