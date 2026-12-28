#!/bin/bash
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvsweep
python3 -I run.py $R 6 uv-r0 0:6000:100 'm=5 d={}' & python3 -I run.py $R 6 uv-f3b 0:6000:100 'm=5 d={}' & wait
