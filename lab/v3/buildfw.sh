#!/bin/bash
# plain version 3 plus the lab-only firmware request in the card driver
cd "$(dirname "$0")/.."; L=$PWD; K=${KERNEL:?set KERNEL to your kernel source}; [ -z "$(git -C $K status --porcelain -uno)" ] || exit 1; trap 'git -C $K switch -q -f mmc-shutdown-v3' EXIT
git -C $K switch -q mmc-shutdown-v3; cd $K; patch -s -p1 -F3 --no-backup-if-mismatch < $L/../patches/lab-only-firmware.diff
grep -q linux/firmware.h drivers/mmc/core/block.c || sed -i '0,/#include <linux\/kernel.h>/s//&\n#include <linux\/firmware.h>/' drivers/mmc/core/block.c
cd $L; J=6 ./build.sh fwtv3c fw
