#!/bin/bash
# usage: vm.sh <image> <smp> <mem> <dtvariant> <card: sdsc|sdhc> <log> <limit s> <accel> <kernel args...>
# QEMU only: no network, throwaway snapshot of the SD image.
set -u; L=$(cd "$(dirname "$0")" && pwd)
img=$1 smp=$2 mem=$3 dt=$4 card=$5 log=$6 limit=$7 accel=$8; shift 8
: >"$log"; mon=$(mktemp -u /tmp/labmon.XXXXXX)
qemu-system-riscv64 -accel "$accel" -M sifive_u -smp "$smp" -m "$mem" -display none -serial stdio -monitor "unix:$mon,server,nowait" -nic none \
  -dtb "${DTB:-$L/dtb/s$smp-m$mem-$dt.dtb}" -kernel "$L/img/$img" -initrd "${INITRD:-$L/initrd.cpio}" \
  -drive file="$L/img/$card.img",if=sd,format=raw,snapshot=on \
  -append "earlycon console=ttySIF0 panic=-1 loglevel=7 $*" </dev/null >"$log" 2>&1 &
pid=$!; ej=0; end=$((SECONDS + limit)); why=timeout
while [ $SECONDS -lt $end ]; do
  grep -aqE 'LAB: done|reboot: Power down|Kernel panic' "$log" && { why=done; break; }
  if [ $ej = 0 ] && grep -aq 'LAB: EJECT-NOW' "$log"; then ej=1
    python3 -I -c 'import socket,sys,time
s=socket.socket(socket.AF_UNIX); s.connect(sys.argv[1]); time.sleep(.1); s.sendall(b"eject -f sd0\n"); time.sleep(.2)' "$mon"; fi
  kill -0 $pid 2>/dev/null || { why=qemu-exited; break; }
  sleep 0.2
done
sleep 0.3; kill $pid 2>/dev/null; wait $pid 2>/dev/null; rm -f "$mon"; echo "HOST: end=$why" >>"$log"
