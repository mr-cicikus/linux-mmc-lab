#!/bin/bash
# build the four variants with the lab-only pauses, then reset the kernel tree. usage: labbuild.sh
set -e; cd "$(dirname "$0")"; L=$PWD; P=$L/../patches; K=${KERNEL:?set KERNEL to your kernel source}
restore() { cd $K; git checkout -q -- .; }; [ -z "$(git -C $K status --porcelain -uno)" ] || { echo "kernel tree has local changes, stopping"; exit 1; }; trap restore EXIT
for v in base sfix v2-draft1 v2; do
  cd $K; git checkout -q -- .
  case $v in base) ;; sfix) git apply $P/shutdown-v1.diff;; *) git apply $P/shutdown-$v.diff;; esac
  patch -s -p1 -F3 --no-backup-if-mismatch < $P/lab-only-widen.diff
  patch -s -p1 -F3 --no-backup-if-mismatch < $P/lab-only-unplug.diff
  python3 -I - <<'P'
p='drivers/mmc/core/sd.c'; s=open(p).read(); a='static int mmc_sd_suspend(struct mmc_host *host)\n{\n	int err;\n\n'; assert s.count(a)==1
open(p,'w').write(s.replace(a,'static int lab_x3; core_param(lab_x3, lab_x3, int, 0644);\n'+a+'	msleep(lab_x3);\n'))
P
  (cd $L; J=10 ./build.sh u$v sdhci) || exit 1
done
