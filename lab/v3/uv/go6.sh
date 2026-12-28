#!/bin/bash
# second review: natural window (no holds) during an unbind
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvordersweep
for i in uv-o0 uv-o1 uv-o2; do python3 -I run.py $R 2 $i 0:600:10 'm=8 d={}' & done; wait
