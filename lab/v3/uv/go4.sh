#!/bin/bash
cd "$(dirname "$0")"; R=~/src/mmc-spi-lab/results/v3uvlock20; export HT=20 LIMIT=200
python3 -I run.py $R 4 uvlock-f3b 0,400 'm=5 d={}' 4
