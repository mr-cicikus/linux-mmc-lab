# How the tests work

Everything runs in QEMU (RISC-V, TCG, 5 CPUs). Instruments are added to the original, version 2 and version 3 by the same script, so all
versions are measured the same way. They are **lab only** and not part of the patches. The scripts are in [../lab/v3](../lab/v3).

| File | Purpose |
|---|---|
| `setup.sh` | creates the branches the scripts expect in your kernel clone, and builds the test initramfs |
| `labpatch.py` | adds time stamps, optional pauses, an optional failing notifier and an end-state report |
| `labrace.c` | races two pieces of the real code many times per VM |
| `points.py` | puts a possible stop in front of nearly every statement of 30 or so functions |
| `init.c` | the program that runs in the VM: pulls the card, unplugs the reader, powers off |
| `run.py` | starts the VMs and records one line per VM |
| `buildall.sh`, `build.sh`, `buildp.sh`, `buildfw.sh` | build the kernels: plain, instrumented, with stops, with a firmware request |
| `races.sh`, `races2.sh`, `pointrun.py`, `late.sh`, `added.sh`, `exact.sh`, `matrix.sh` | the campaigns |
| `mktables.py` | computes RESULTS.md |

## 1. Many races per VM

Two pinned kernel threads meet at a barrier and start at a chosen offset. The offset is set and measured with the CPU cycle counter, which
QEMU maps to the host's time stamp counter (about 0.5 ns per tick). What counts is the **measured** offset: "median step" and "largest hole"
in the tables say how densely the window was covered in one VM.

- race1: `mmc_start_host()` against the reboot notifier. `power_delay_ms` is 0, so the 20 ms sleep does not hide the interesting part.
- race2: marking the card in `mmc_remove_card()` against `mmc_card_set_removed()`. These are the same statements as in the patches, in a loop, without a real removal.
- race3: a real unplug (sysfs unbind) against one step of `device_shutdown()` for the card. The step copies the locks of `device_shutdown()`, because a real shutdown works only once per VM.
- race3err: race3 plus a simulated I/O error, whose update of `card->state` is slowed to 20 us.

## 2. A stop at nearly every statement

`points.py` inserts `lab_point(N)` before the statements of the scan, removal, start, stop and shutdown code. One VM per number and scenario:
the first task that reaches the chosen stop sleeps for 0.6 s, and meanwhile the card is pulled, the reader is unplugged, or the shutdown starts.
A first pass records which stops a scenario reaches, and only those are run.

Not covered: statements below an `if` without braces (the stop is in front of the `if`), and code that holds a spinlock.
Only the first time a statement is reached is tested, and only one task is held at a time.

## 3. One real shutdown per VM

`exact.sh`: the kernel itself starts a real power off, a chosen time after the scan that finds the card gone has begun. Steps: 10 us for the
first 12 ms, 50 us up to 60 ms. The version 2 tests used 200 us to 5 ms, started from user space. The offset actually reached differs from the
chosen one because the PC is busy, so the tables show the **measured** spacing.

## 4. The old matrix again

`matrix.sh`: the scenarios of the version 2 tests on version 3 **without** any instruments: SPI, PCI, eMMC and two readers, card pulled, inserted or left
in, restart, reads during shutdown, one CPU, unplugged and late readers, missing firmware, KASAN and lockdep.

## Limits of the tools

- QEMU aborts by itself (`sd.c: sd_mode: code should not be reached`) when an eMMC reader is unbound and bound again. Those VMs are listed as `exited`.
- An early version of race3 did not wait for its own threads. All its results were thrown away and the test was repeated.
- Stops and pauses show that a failure is possible, not how often it happens.

## Running it

See the main [README](../README.md) for what is needed. The scripts create branches and switch between them: use a kernel clone you can spare.

```
export KERNEL=/path/to/linux
cd lab && ./setup.sh && v3/setup.sh
./cap.sh v3/buildall.sh && ./cap.sh v3/buildp.sh
./cap.sh v3/races.sh
./cap.sh python3 -I v3/pointrun.py reach && ./cap.sh python3 -I v3/pointrun.py run
python3 -I v3/mktables.py
```

## Undervoltage tests (`lab/v3/uv/`)

- `uvpatch.py` adds `uvlab.c` to any version of the code: a fixed regulator as VMMC of the PCI reader, and an event sent with
  `regulator_notifier_call_chain()`, so the normal notifier and work run. QEMU's eMMC is too old for power-off notification, so the flag is set by hand.
- `init.c` modes: 1 to 3 force an order of events with pauses, 4 unplugs the reader during the undervoltage work, 5 has no pauses,
  6 and 8 send the event while the reader is being removed (forced position, or a time without pauses), 7 makes one scan believe once that the card is gone.
- In the logs, "OVERLAP undervoltage work" after a scan is only the work waiting for that scan. "OVERLAP emergency suspend" is the real thing.
- `run.py` ejects through QMP and checks that the card is gone. "ok" means that QEMU exited by itself after `reboot: Power down`.
- `run-pt.py` and `init-pt.c` are the statement stops with a marker written to `/dev/kmsg` in one piece, and with a confirmed eject.
- `build.sh <"" | kasan | lock> <tag:commit>` and `build-o.sh` build. Tags: `o0` original, `o1` three patches in their first form, `o2` final series. `go*.sh`, `final-*.sh` are the campaigns, `mkfinal.py` prints the tables.
- The paths at the top of these scripts are those of my lab (`L`, `W`). Adjust them.
