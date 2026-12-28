#!/bin/bash
# every kernel of the final campaign; the configurations of one source state are built at the same time
cd "$(dirname "$0")/.."; for c in fast sdhci dbg kasan sdchk; do J=2 ./build.sh v3final $c & done; wait
v3/build.sh "fast sdhci dbg kasan sdchk" 3; CD=1 v3/build.sh fast 3; v3/buildp3.sh
