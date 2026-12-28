#!/bin/bash
# kernels with a possible stop at every statement: p0 (original), p2, p3
cd "$(dirname "$0")/.."; K=${KERNEL:?set KERNEL to your kernel source}; [ -z "$(git -C $K status --porcelain -uno)" ] || exit 1
trap 'cd $K; rm -f drivers/mmc/core/labrace.c; git switch -q -f mmc-shutdown-v3' EXIT
for v in 0:7cc687aec 2:mmc-shutdown-v2 3:mmc-shutdown-v3; do
  git -C $K checkout -q -f --detach ${v#*:}; python3 -I v3/labpatch.py $K ${v%%:*} && python3 -I v3/points.py $K > v3/points-r${v%%:*}.txt || exit 1
  J=4 ./build.sh p${v%%:*} fast & J=4 ./build.sh p${v%%:*} sdhci & wait
done
