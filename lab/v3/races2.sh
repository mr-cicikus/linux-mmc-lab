#!/bin/bash
# the part of races.sh that was still open when the PC was switched off
cd "$(dirname "$0")/.."; export LIMIT=400 HT=20 SHOW=20; O=results/v3race; r() { python3 -I v3/run.py $O "$@"; }
( TAG=race1 r 2 fast-r3 high 3:9:1 5 512M "lab=race t=1 n=20000 lo=-20000 hi=1700000 seed={}"
  TAG=race1card r 2 fast-r3 high 1,2 5 512M "lab=race t=1 card=1 n=60 lo=-20000 hi=1700000 seed={}"
  TAG=race1 r 1 kasan-r3,dbg-r3 high 1 5 512M "lab=race t=1 n=1500 lo=-20000 hi=6000000 seed={}" ) > $O.c.txt 2>&1 &
( TAG=race3 r 2 sdhci-r0 sdhci 1:4:1 5 512M "lab=race t=3 n=450 lo=0 hi=60000000 seed={}"
  TAG=race3 r 2 sdhci-r2,sdhci-r3 sdhci 1:5:1 5 512M "lab=race t=3 n=450 lo=0 hi=60000000 seed={}"
  TAG=race3err r 2 sdhci-r2,sdhci-r3 sdhci 1:5:1 5 512M "lab=race t=3 err=1 n=450 lo=0 hi=60000000 seed={} lab_rmw_us=20 elo=0 espan=4000"
  TAG=race2 r 2 sdhci-r2,sdhci-r3 sdhci 4 5 512M "lab=race t=2 n=700000 lo=-300 hi=300 seed={}"
  TAG=race23 r 1 sdchk-r3 sdhci 1 5 1G "lab=race t=2 n=30000 lo=-3000 hi=3000 seed={}"; TAG=race23 r 1 sdchk-r3 sdhci 1 5 1G "lab=race t=3 err=1 n=40 lo=0 hi=400000000 seed={}" ) > $O.d.txt 2>&1 &
wait; echo RACES DONE
