#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bash native/compile.sh
cd src
for target in proof:kernel box_audit:box_audit block_audit:block_audit; do
    gcc -std=gnu11 -O3 -ffp-contract=off -fno-fast-math -fPIC -shared "${target%:*}.c" -o "${target#*:}.so" -lm
done
