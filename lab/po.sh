#!/bin/bash
cd "$(dirname "$0")"; export -f 2>/dev/null
seq 0 3 42 | xargs -P 4 -I{} sh -c './vm2.sh fast-base 5 512M high sdsc results/poweroff2/{}.log 24 tcg lab=poweroff d={}000 sysctl.kernel.hung_task_timeout_secs=6'
