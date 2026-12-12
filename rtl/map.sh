#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export RAYON_NUM_THREADS=2
yowasp-yosys -p 'read_verilog box_gate.v; synth_ecp5 -top box_gate -json box.json; stat' > synth.log 2>&1
yowasp-nextpnr-ecp5 --85k --package CABGA381 --speed 6 --freq 10 --seed 54 --lpf-allow-unconstrained --timing-allow-fail --json box.json --report ../results/ecp5.json --textcfg box.config > route.log 2>&1
