#!/bin/bash
# usage: build.sh <tag: base|fix> <config>...   Builds in O=o/<config>, copies to img/<config>-<tag>
set -u; L=$(cd "$(dirname "$0")" && pwd); K=${KERNEL:?set KERNEL to your kernel source}; . "$L/guard.sh"; tag=$1; shift
export ARCH=riscv LLVM=1; cd "$K"
for c in "$@"; do
  NOWAIT=1 guard || exit 3
  o=$L/o/$c; mkdir -p "$o"
  if [ ! -e "$o/.config" ]; then cat "$L/lab.config" "$L/cfg-$c.config" > "$o/all.config"; make -s O="$o" KCONFIG_ALLCONFIG="$o/all.config" allnoconfig >/dev/null 2>"$o/conf.err"; fi
  if nice make -s -j"${J:-10}" O="$o" Image >"$o/build.log" 2>&1; then cp "$o/arch/riscv/boot/Image" "$L/img/$c-$tag"; echo "built $c-$tag $(grep -c 'mmc_spi.*warning' "$o/build.log") mmc_spi warnings"; else echo "FAILED $c-$tag"; tail -5 "$o/build.log"; fi
done
