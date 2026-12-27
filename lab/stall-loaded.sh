#!/bin/bash
# stall.py next to 3 heavy VMs, everything capped by the caller's scope
cd "$(dirname "$0")"; mkdir -p results/stall2; pids=()
for i in 1 2 3; do ./vm.sh dbg-base 5 512M high sdsc results/stall2/heavy-$i.log 540 tcg load=6 w=600 lab=suite n=400 m=10 seed=$i & pids+=($!); done
python3 stall.py results/stall2 6 60
kill -0 "${pids[0]}" 2>/dev/null && echo "heavy VMs ran the whole time" || echo "heavy VMs ended early"
echo "waiting for the heavy VMs to reach their limit"; wait; echo LOADED STALL TEST FINISHED
