#!/bin/bash
# the version 2 test matrix, repeated on plain version 3 kernels (tag v3c). light: normal kernels, heavy: KASAN and lockdep, 3 VMs
cd "$(dirname "$0")/.."; O=results/v3matrix; U=results/v3matrixu; p() { python3 -I pw.py $O "$@"; }; u() { python3 -I pwu.py $U "$@"; }
light() { P=4; export HT=12 LIMIT=150
 for d in sdhci emmc sdhci2; do p $P sdhci-v3c 180000:480000:10000 $d; done; p $P fast-v3c 0:300000:5000
 for e in how=1 how=2 rst=1 "how=2 rst=1"; do p $P fast-v3c 0,1000,5000,40000,200000 high 5 512M "$e"; done
 for d in sdhci emmc sdhci2; do p $P sdhci-v3c 0,1000,5000,40000,200000 $d 5 512M how=1; p $P sdhci-v3c 180000:480000:20000 $d 5 512M rd=1; done
 p $P fast-v3c 0:80000:8000 high 5 512M rd=1; p $P up-v3c 0,1000,3000,5000,20000,40000,60000,80000,100000,200000
 p $P fast-v3c 100000:1300000:50000 nogpio 5 512M now=1
 for m in 0 1 2; do u $P sdhci-v3c 0:48000:2000 sdhci 5 512M "mode=$m"; done
 p $P fw-fwtv3c 0:50000:5000 sdhci 5 512M how=3
 TAG=cut SHOW=0 python3 -I v3/run.py results/v3cut $P fast-r0,fast-r2,fast-r3 high 0:80000:2000 5 512M "lab=poweroff lab_cut=1 d={}"; }
heavy() { export HT=60 LIMIT=300
 p 3 dbg-v3c,kasan-v3c 0,1000,2000,4000,8000,20000,40000,80000; for d in sdhci emmc sdhci2; do p 3 sdchk-v3c 180000:480000:30000 $d 5 1G; done
 u 3 sdchk-v3c 0:48000:8000 sdhci 5 1G mode=0; u 3 sdchk-v3c 0:48000:16000 sdhci 5 1G mode=2; u 3 dbg-v3c,kasan-v3c 0:40000:10000 high 5 512M mode=0; }
$1
