# linux-mmc-lab

Tests behind a few Linux MMC/SD patches: scripts, patches, and the result of every VM run.

**Everything here ran in QEMU. No real hardware was tested.** Claude Code (Claude Opus 5.6) was used to write the tests,
the patches and these notes, under my direction.

| Topic | Notes | Patch on linux-mmc |
|---|---|---|
| `mmc_spi` ignores the card-detect pin on its first scan | [card-detect.md](card-detect.md) | [v1](https://lore.kernel.org/linux-mmc/20261227155922.353107-1-paris.oss@icloud.com/) |
| Shutdown hangs or crashes when a card is removed at the same time | [shutdown.md](shutdown.md) | [v1](https://lore.kernel.org/linux-mmc/20261227170911.424618-1-paris.oss@icloud.com/), v2 to come |

## What is here

- **[runs.csv](runs.csv)**: one row per VM run, including failed, incomplete and invalid ones.
- **logs/**: the full console logs, one archive per run set (`tar --zstd -xf logs/w2.tar.zst`).
- **patches/**: the tested patches. The `lab-only-*` ones force rare situations, for example with pauses. They are test tools, not fixes.
- **lab/**: the scripts, the kernel configs and the small test program that runs as PID 1 in the VM.

User and host names were replaced in the logs. Nothing else was changed.

## Columns in runs.csv

| Column | Meaning |
|---|---|
| `run_set` | folder of the run, and the name of its log archive |
| `kernel` | which patch was applied; "+ pauses" means a lab-only patch was added |
| `delay_us` | time between the event (such as removing the card) and power off |
| `result` | `ok`, `HANG` (hung task report), `OOPS` (kernel crash), `FAIL` (wrong behaviour), `incomplete` (time limit), `exited` (QEMU did not start) |
| `phantom_card` ... `deferral_tries` | counters of the card-detect test, where one VM makes many tries |
| `counts_as_evidence` | `no` for runs that did not test what they should; `note` says why |

A few logs are missing because a later run in the same set reused the file name. Their rows say so.

## Running it

Needs `qemu-system-riscv64`, `dtc`, `clang`, `lld` and a kernel tree at 7cc687aec (`next` branch of Ulf Hansson's `mmc.git`).
Use a separate clone: `labbuild.sh` resets the tree.

```
export KERNEL=/path/to/linux
cd lab && ./setup.sh
./build.sh base fast                                  # original kernel -> img/fast-base
git -C $KERNEL apply $PWD/../patches/shutdown-v2.diff
./build.sh v2 fast                                    # patched kernel  -> img/fast-v2
python3 pw.py results/test 4 fast-base,fast-v2 0:8000:400
```

The VMs have no network, and use throwaway snapshots of blank card images. `cap.sh` limits CPU and memory use.

## Licence

GPL-2.0-only, like the kernel code the patches change. See [LICENSE](LICENSE).
