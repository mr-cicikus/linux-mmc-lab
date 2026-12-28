#!/bin/bash
# all kernels of the version 3 campaign, one source state after the other, all configurations of a state in parallel
cd "$(dirname "$0")/.."; K=${KERNEL:?set KERNEL to your kernel source}; [ -z "$(git -C $K status --porcelain -uno)" ] || exit 1
git -C $K switch -q mmc-shutdown-v3; for c in fast sdhci dbg kasan sdchk up; do J=3 ./build.sh v3c $c & done; wait
v3/build.sh "fast sdhci" "0 2"; v3/build.sh "fast sdhci dbg kasan sdchk" 3; CD=1 v3/build.sh "fast" "2 3"
