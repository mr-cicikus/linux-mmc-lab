#!/bin/bash
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uv
for m in 1 2 3; do python3 -I run.py $R 1 uv-f3b $m 'm={}' 4 | sed "s/^/forced $m /" & done
python3 -I run.py $R 3 uv-r0,uv-f3b 0:12000:500 'm=5 d={}' & 
python3 -I run.py $R 2 uv-f3b 0:100000:8000 'm=4 slow=50 d={}' &
python3 -I run.py $R 1 uv-f3b 0:100000:12000 'm=4 slow=50 gone=1 d={}' &
( export HT=20 LIMIT=100 SHOW=0; TAG=redo6 python3 -I run-pt.py ~/src/mmc-spi-lab/results/v3redo 2 fast-p3 high 13,114,136 5 512M 'lab=point lab_pt_host=0 sc=6 lab_pt={}'
TAG=redo20 python3 -I run-pt.py ~/src/mmc-spi-lab/results/v3redo 2 fast-p3 high 281,299 5 512M 'lab=point lab_pt_host=0 sc=2 lab_pt={}'
TAG=redo21 python3 -I run-pt.py ~/src/mmc-spi-lab/results/v3redo 2 fast-p3 high 282,284 5 512M 'lab=point lab_pt_host=1 sc=2 lab_pt={}' ) &
wait
