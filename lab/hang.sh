#!/bin/bash
cd "$(dirname "$0")"
one() { ./vm2.sh fast-$1 5 512M $3 sdsc results/hang/$1-$2.log 58 tcg lab=suite n=120 m=0 w=150 seed=$2 $4 sysctl.kernel.hung_task_timeout_secs=6 sysctl.kernel.hung_task_all_cpu_backtrace=0; }
for i in 1 2 3 4; do one base $i high & one fix $i high & done; wait
