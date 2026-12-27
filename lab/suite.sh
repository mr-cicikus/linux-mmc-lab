#!/bin/bash
# add/remove the slot repeatedly (each bind/unbind registers/unregisters the reboot notifier) under the checkers
cd "$(dirname "$0")"; I=$PWD/initrd.cpio
for i in 1 2 3; do INITRD=$I ./vm2.sh dbg-sfix 5 512M high sdsc results/r3/dbg-$i.log 170 tcg lab=suite n=15 m=6 w=300 seed=$i & done
for i in 1 2; do INITRD=$I ./vm2.sh kasan-sfix 5 1G high sdsc results/r3/kasan-$i.log 230 tcg lab=suite n=10 m=5 w=600 seed=$i & done
wait
for f in results/r3/*.log; do echo "$f $(tail -1 $f) warnings=$(grep -acE 'WARNING:|BUG:|KASAN:|ODEBUG:|possible circular|Oops' $f) $(grep -aoE '(phantom|missed-insert|lost-insert|slot-dead)=[0-9]+' $f | tr '\n' ' ')"; done
