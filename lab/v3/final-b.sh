#!/bin/bash
# the other campaigns on the final series: late reader, just-added card, exact timing, plain kernels, checkers
cd "$(dirname "$0")/.."; X=results/v3fb.txt; : > $X
( export TAG=late SHOW=0 HT=12; python3 -I v3/run.py results/v3flate 2 fast-r3,fast-r3cd high 20000:320000:20000 5 512M "lab=unplug mode=2 d=0 b={} lab_p1=300"
  p=$(grep -F 'mmc_add_card | mmc_card_set_present(card);' v3/points-r3.txt | cut -d' ' -f1); for m in sdhci emmc; do TAG=added-$m python3 -I v3/run.py results/v3fadded 2 sdhci-p3 $m 1000:8000:700 5 512M "lab=point sc=5 lab_cut=1 lab_pt=$p d={}"; done ) >> $X 2>&1 &
( export HT=12 LIMIT=150 TAG=exact SHOW=0; for x in "sdhci sdhci" "fast high" "sdhci emmc"; do set -- $x; python3 -I v3/run.py results/v3fexact 2 $1-r3 $2 0:60000000:500000 5 512M "lab=exact d={}"; done ) >> $X 2>&1 &
( export HT=12 LIMIT=150; for d in sdhci emmc sdhci2; do python3 -I pw.py results/v3fmatrix 1 sdhci-v3final 180000:480000:20000 $d; done; python3 -I pw.py results/v3fmatrix 1 fast-v3final 0:300000:10000
  for m in 0 1 2; do python3 -I pwu.py results/v3fmatrixu 1 sdhci-v3final 0:48000:4000 sdhci 5 512M "mode=$m"; done ) >> $X 2>&1 &
( export HT=60 LIMIT=300; python3 -I pw.py results/v3fmatrix 1 dbg-v3final,kasan-v3final 0,2000,8000,40000; python3 -I pw.py results/v3fmatrix 1 sdchk-v3final 180000:480000:60000 emmc 5 1G; python3 -I pwu.py results/v3fmatrixu 1 sdchk-v3final 0:48000:16000 sdhci 5 1G mode=0 ) >> $X 2>&1 &
wait; echo B DONE >> $X
