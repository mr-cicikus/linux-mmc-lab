#!/bin/bash
# Rebuild the initramfs from init.c using the kernel's nolibc.
set -e
L=$(cd "$(dirname "$0")" && pwd); K=${KERNEL:?set KERNEL to your kernel source}
clang --target=riscv64-linux-gnu -march=rv64gc -mabi=lp64d -Os -static -nostdlib -ffreestanding \
  -fno-stack-protector -fuse-ld=lld -I"$L/uapi/include" -include "$K/tools/include/nolibc/nolibc.h" "$L/init.c" -o "$L/init"
mkdir -p "$L"/root/{proc,sys,dev}; cp "$L/init" "$L/root/init"
(cd "$L/root" && find . | cpio -o -H newc --quiet -R 0:0) > "$L/initrd.cpio"
