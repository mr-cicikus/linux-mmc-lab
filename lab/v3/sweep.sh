#!/bin/bash
# one shutdown per VM, card pulled at a delay that grows in steps 100 times finer than before; the original on every 10th step as control
# usage: sweep.sh <part of 4: 0..3>   parts can run one after the other or side by side. Existing results are kept.
cd "$(dirname "$0")/.."; O=results/v3sweep; export SHOW=0; P=${P:-4}; r() { python3 -I v3/run.py $O $P "$@"; }
case $1 in
0) TAG=pull r fast-r3 high 0:8000:2 5 512M "lab=poweroff d={}"; TAG=pull r fast-r0 high 0:8000:20 5 512M "lab=poweroff d={}";;
1) TAG=pull r fast-r3 high 30000:90000:15 5 512M "lab=poweroff d={}"; TAG=pull r fast-r0 high 30000:90000:150 5 512M "lab=poweroff d={}";;
2) TAG=pull r sdhci-r3 sdhci 180000:480000:50 5 512M "lab=poweroff d={}"; TAG=pull r sdhci-r0 sdhci 180000:480000:500 5 512M "lab=poweroff d={}";;
3) TAG=pull r sdhci-r3 emmc 180000:480000:50 5 512M "lab=poweroff d={}"; TAG=pull r sdhci-r0 emmc 180000:480000:500 5 512M "lab=poweroff d={}";;
esac
