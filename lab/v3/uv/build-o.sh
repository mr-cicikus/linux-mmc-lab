#!/bin/bash
# second review, checker kernels: o0 original, o1 the reviewed series, o2 the series with the wait before the teardown.
# KASAN and lockdep are built at the same time from the same patched source, in separate output directories.
set -e; cd "$(dirname "$0")"; L=~/src/mmc-spi-lab; W=~/src/linux-mmc-uv; export ARCH=riscv LLVM=1
for x in o0:7cc687aec o1:7647ce3d3 o2:69fddf357; do
  cd $W; rm -f drivers/mmc/core/uvlab.c; git checkout -q -f --detach ${x#*:}; python3 -I $L/v3/uv/uvpatch.py $W; p=
  for c in kasan lock; do ( o=$L/o/uv$c; nice make -s -j4 O=$o Image > $o/build.log 2>&1 || { tail -n 20 $o/build.log; exit 1; }; cp $o/arch/riscv/boot/Image $L/img/uv$c-${x%%:*}; echo built uv$c-${x%%:*} ) & p="$p $!"; done
  for q in $p; do wait $q; done
done
