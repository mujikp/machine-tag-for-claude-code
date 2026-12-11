#!/bin/bash
# Runs task_ledger.py with the first Python 3 found. Does nothing if there is none.
dir=$(dirname "$0")
for py in python3 python py; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)' >/dev/null 2>&1; then
    exec "$py" "$dir/task_ledger.py"
  fi
done
cat >/dev/null
exit 0
