#!/bin/bash
# second review: checker kernels
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvorderchk; export LIMIT=200 HT=20
for p in 1 2; do python3 -I run.py $R 2 uvlock-o1,uvlock-o2,uvkasan-o1,uvkasan-o2 $p 'm=6 hold=300 pos={}' 2 & done
python3 -I run.py $R 2 uvlock-o2,uvkasan-o2 7 'm={}' 3 & wait
