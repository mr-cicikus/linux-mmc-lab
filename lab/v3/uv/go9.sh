#!/bin/bash
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvagain; export LIMIT=200 HT=20
python3 -I run.py $R 1 uv-o2 0:100000:12000 'm=4 slow=50 gone=1 d={}' &
python3 -I run.py $R 2 uvlock-o2,uvkasan-o2 1,2,3 'm={}' 2 &
python3 -I run.py $R 2 uvlock-o2,uvkasan-o2 0:100000:20000 'm=4 slow=50 d={}' &
python3 -I run.py $R 1 uvlock-o2,uvkasan-o2 0:100000:25000 'm=4 slow=50 gone=1 d={}' &
python3 -I run.py $R 2 uvlock-o2,uvkasan-o2 0:4000:400 'm=5 d={}' &
wait
