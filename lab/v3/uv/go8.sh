#!/bin/bash
# the undervoltage tests of the first review again, on the new code; "gone" and lockdep/KASAN included
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvagain; export LIMIT=200
python3 -I run.py $R 2 uv-o2 1,2,3 'm={}' 4 &
python3 -I run.py $R 3 uv-o0,uv-o2 0:6000:100 'm=5 d={}' &
python3 -I run.py $R 2 uv-o2 0:100000:8000 'm=4 slow=50 d={}' &
wait
