#!/bin/bash
# original against the new series, like for like: same times, same load, 2 rounds
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvsweep2
python3 -I run.py $R 3 uv-o0 0:6000:100 'm=5 d={}' 2 & python3 -I run.py $R 3 uv-o2 0:6000:100 'm=5 d={}' 2 & wait
