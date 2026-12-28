#!/bin/bash
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvchk; export LIMIT=150
python3 -I run.py $R 3 uvlock-r0 1 'm={}' 3 &
python3 -I run.py $R 2 uvlock-f3b,uvkasan-f3b 1,2,3 'm={}' 2 &
python3 -I run.py $R 3 uvlock-f3b,uvkasan-f3b 0:100000:20000 'm=4 slow=50 d={}' &
python3 -I run.py $R 2 uvlock-f3b,uvkasan-f3b 0:100000:25000 'm=4 slow=50 gone=1 d={}' &
python3 -I run.py $R 3 uvlock-f3b,uvkasan-f3b 0:4000:400 'm=5 d={}' &
wait
