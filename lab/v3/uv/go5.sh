#!/bin/bash
# second review: forced positions, natural window during an unbind, card found again by the same scan
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvorder
( for p in 1 2; do python3 -I run.py $R 2 uv-o0,uv-o1,uv-o2 $p 'm=6 hold=300 pos={}' 5; done ) &
python3 -I run.py $R 1 uv-o0,uv-o1,uv-o2 7 'm={}' 4 &
wait
