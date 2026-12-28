#!/bin/bash
# many races per VM on the final series, 4 VMs at a time
cd "$(dirname "$0")/.."; export LIMIT=400 HT=20 SHOW=20; O=results/v3frace; r() { python3 -I v3/run.py $O "$@"; }
( TAG=race1 r 2 fast-r3 high 11:15:1 5 512M "lab=race t=1 n=20000 lo=-20000 hi=1700000 seed={}"; TAG=race1 r 1 kasan-r3,dbg-r3 high 11 5 512M "lab=race t=1 n=1500 lo=-20000 hi=6000000 seed={}" ) > $O.a.txt 2>&1 &
( TAG=race2 r 2 sdhci-r3 sdhci 11,12 5 512M "lab=race t=2 n=700000 lo=-300 hi=300 seed={}"; TAG=race3err r 2 sdhci-r3 sdhci 11,12 5 512M "lab=race t=3 err=1 n=450 lo=0 hi=60000000 seed={} lab_rmw_us=20 elo=0 espan=4000" ) > $O.b.txt 2>&1 &
wait
