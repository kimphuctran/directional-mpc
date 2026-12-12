#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
mode="${1:-smoke}"
case "$mode" in
    smoke)
        tmpdir=$(mktemp -d)
        trap 'rm -f "$tmpdir/box_test"; rmdir "$tmpdir"' EXIT
        gcc -std=gnu11 -O3 -ffp-contract=off -fno-fast-math tests/box_test.c -o "$tmpdir/box_test" -lm
        "$tmpdir/box_test"
        exit 0
        ;;
    check|figures|study|audit|blocks|all|hardware) ;;
    *) echo "Usage: bash reproduce.sh [smoke|study|blocks|hardware|all|check|figures|audit]" >&2
       exit 2 ;;
esac
mkdir -p results article
if [[ $mode == audit || $mode == figures ]] && [[ ! -f results/freeze.json ]]; then
    echo "Run bash reproduce.sh study first." >&2
    exit 2
fi
if [[ $mode == check ]]; then
    python src/check.py
    exit 0
fi
if [[ $mode == figures ]]; then
    python src/figures.py
    exit 0
fi
bash build.sh
if [[ $mode == audit ]]; then
    python src/block_audit.py
    python src/box_audit.py
    python src/audit.py
    exit 0
fi
if [[ $mode == hardware || $mode == all ]]; then
    python src/rtl_data.py
    python rtl/engine.py
    bash rtl/map.sh
    if [[ $mode == hardware ]]; then exit 0; fi
fi
if [[ $mode == blocks || $mode == all || $mode == study ]]; then
    python src/blocks.py
    python src/blocks_control.py
    python src/block_stats.py
    python src/block_audit.py
    if [[ $mode == blocks ]]; then exit 0; fi
fi
if [[ $mode == study || $mode == all ]]; then
    for target in learn trials explain box_audit slew roadset stress govern sensitivity tires geometry native; do
        python "src/$target.py"
    done
    python src/native.py repeat
    python src/audit.py
    python src/figures.py
    python src/check.py
fi
