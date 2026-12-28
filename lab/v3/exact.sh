#!/bin/bash
# one real shutdown per VM, started by the kernel at a chosen time after the scan that finds the card gone has begun
# first 12 ms (scan, detection, marking): 10 us steps; 12 to 60 ms (removal, detach): 50 us steps. The original on every 20th step
cd "$(dirname "$0")/.."; export HT=12 LIMIT=150 TAG=exact SHOW=0; P=${P:-5}; r() { python3 -I v3/run.py results/v3exact $P "$@"; }
part() { r $1-r3 $2 0:12000000:10000 5 512M "lab=exact d={}"; r $1-r3 $2 12000000:60000000:50000 5 512M "lab=exact d={}"; }
part sdhci sdhci & part fast high & part sdhci emmc &
( P=2; r sdhci-r0 sdhci 0:12000000:200000 5 512M "lab=exact d={}"; r fast-r0 high 0:12000000:200000 5 512M "lab=exact d={}"; r sdhci-r0 emmc 0:12000000:200000 5 512M "lab=exact d={}"
  for x in "sdhci sdhci" "fast high" "sdhci emmc"; do set -- $x; r $1-r0 $2 12000000:60000000:1000000 5 512M "lab=exact d={}"; done ) & wait; echo EXACT DONE
