#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
gcc -std=gnu11 -O3 -march=native -ffp-contract=off -fno-fast-math -Idaqp/csrc/include core.c daqp/csrc/src/{api,avi,auxiliary,bnb,daqp,daqp_prox,eq_elim,factorization,hierarchical,presolve,utils}.c -o core -lm
gcc -std=gnu11 -O3 -march=native -ffp-contract=off -fno-fast-math -Idaqp/csrc/include blocks.c daqp/csrc/src/{api,avi,auxiliary,bnb,daqp,daqp_prox,eq_elim,factorization,hierarchical,presolve,utils}.c -o blocks -lm
