#!/bin/bash
# statement stops on the final three-patch series, every eject confirmed by QEMU
cd "$(dirname "$0")/.."; export HT=12 LIMIT=100 SHOW=0; python3 -I v3/pointrun-final.py reach > results/v3fpoint.txt 2>&1; P=2 python3 -I v3/pointrun-final.py run >> results/v3fpoint.txt 2>&1; echo A DONE >> results/v3fpoint.txt
