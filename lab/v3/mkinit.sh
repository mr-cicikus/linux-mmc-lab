#!/bin/bash
# Rebuild the initramfs from init.c using the kernel's nolibc.
set -e
L=$(cd "$(dirname "$0")/.." && pwd); K=${KERNEL:?set KERNEL to your kernel source}
clang --target=riscv64-linux-gnu -march=rv64gc -mabi=lp64d -Os -static -nostdlib -ffreestanding \
  -fno-stack-protector -fuse-ld=lld -I"$L/uapi/include" -include "$K/tools/include/nolibc/nolibc.h" "$L/v3/init.c" -o "$L/v3/init"
mkdir -p "$L"/v3/root/{proc,sys,dev}; cp "$L/v3/init" "$L/v3/root/init"
(cd "$L/v3/root" && find . | cpio -o -H newc --quiet -R 0:0) > "$L/v3/initrd.cpio"
