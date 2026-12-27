#!/bin/bash
# Creates the blank card images, the board descriptions and the test initramfs. Needs KERNEL, qemu-system-riscv64, dtc, clang, lld.
set -e; cd "$(dirname "$0")"; mkdir -p img dtb results
truncate -s 64M img/sdsc.img; truncate -s 4G img/sdhc.img
for b in "2 256M high" "3 1G high" "5 512M high" "5 512M low" "5 512M wp" "5 512M irq" "5 512M slow" "5 512M nogpio" "5 1G high"; do set -- $b; python3 mkdtb.py $1 $2 $3 dtb/s$1-m$2-$3.dtb; done
make -s -C "${KERNEL:?set KERNEL to your kernel source}" ARCH=riscv LLVM=1 O="$PWD/o/headers" INSTALL_HDR_PATH="$PWD/uapi" headers_install
./mkinit.sh
