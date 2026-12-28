#!/bin/bash
# Creates the branches the version 3 scripts use, in the clone at $KERNEL, and the test initramfs. Run lab/setup.sh first.
set -e; cd "$(dirname "$0")/.."; P=$PWD/..; cd "${KERNEL:?set KERNEL to your kernel source}"; [ -z "$(git status --porcelain -uno)" ] || { echo "kernel tree has local changes, stopping"; exit 1; }
for b in mmc-spi-cd-order:patches/card-detect-v1.diff mmc-shutdown-v2:patches/shutdown-v2.diff mmc-shutdown-v3:v3/patches/v3.diff; do
  git switch -q -c ${b%%:*} 7cc687aec; git apply "$P/${b#*:}"; git -c user.name=lab -c user.email=lab@localhost commit -q -a -m "${b%%:*}"
done
cd "$P/lab"; v3/mkinit.sh
