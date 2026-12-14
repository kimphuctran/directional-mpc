#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# -lt 3 || $# -gt 4 ]]; then
    echo "Usage: bash verify.sh quick|full|full-hardware /path/to/clean/upstream /path/to/new/output [timeout_seconds]" >&2
    exit 2
fi
exec python3 verify/run.py --mode "$1" --source "$2" --out "$3" --timeout-seconds "${4:-18000}"
