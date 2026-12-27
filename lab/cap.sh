#!/bin/bash
# run a command with the lab's safety limits: 12 of 16 CPU threads, 14 GB, no swap
exec systemd-run --user --scope --quiet -p CPUQuota=1200% -p MemoryMax=14G -p MemorySwapMax=0 "$@"
