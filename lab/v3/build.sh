#!/bin/bash
# instrumented kernels r0 (original), r2 (version 2), r3 (version 3). usage: v3/build.sh "<configs>" "<versions>"
cd "$(dirname "$0")/.."; L=$PWD; K=${KERNEL:?set KERNEL to your kernel source}; [ -z "$(git -C $K status --porcelain -uno)" ] || { echo "kernel tree not clean"; exit 1; }
trap 'cd $K; rm -f drivers/mmc/core/labrace.c; git switch -q -f mmc-shutdown-v3' EXIT
for v in ${2:-0 2 3}; do
  case $v in 0) r=7cc687aec;; 2) r=mmc-shutdown-v2;; 3) r=mmc-shutdown-v3;; esac
  git -C $K checkout -q -f --detach $r && python3 -I v3/labpatch.py $K $v || exit 1
  [ -n "${CD:-}" ] && git -C $K diff mmc-spi-cd-order~ mmc-spi-cd-order | git -C $K apply
  p=(); for c in ${1:-fast sdhci}; do J=6 ./build.sh r$v${CD:+cd} $c & p+=($!); done; wait
done
