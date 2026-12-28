#!/bin/bash
# usage: build.sh <config> <tag:commit>...   own worktree ~/src/linux-mmc-uv, 2 threads
set -eu; L=~/src/mmc-spi-lab; W=~/src/linux-mmc-uv; c=$1; shift; o=$L/o/uv$c; mkdir -p $o; export ARCH=riscv LLVM=1
[ -d $W ] || git -C ~/src/linux-mmc-spi worktree add -q --detach $W 7cc687aec
for x in "$@"; do
  cd $W; rm -f drivers/mmc/core/uvlab.c; git checkout -q -f --detach ${x#*:}; python3 -I $L/v3/uv/uvpatch.py $W
  if [ ! -e $o/.config ]; then e=; [ "$c" = kasan ] && e="$L/cfg-kasan.config"; [ "$c" = lock ] && e="$L/v3/uv/cfg-lock.config"; cat $L/lab.config $L/cfg-sdhci.config $L/v3/uv/cfg-reg.config $e > $o/all.config; make -s O=$o KCONFIG_ALLCONFIG=$o/all.config allnoconfig >/dev/null; fi
  nice make -s -j${J:-5} O=$o Image > $o/build.log 2>&1 || { tail -20 $o/build.log; exit 1; }
  cp $o/arch/riscv/boot/Image $L/img/uv$c-${x%%:*}; echo built uv$c-${x%%:*}
done
