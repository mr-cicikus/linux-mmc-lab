# mmc_spi card-detect ordering: cause, fix and tests

Everything here ran in QEMU's `sifive_u` machine. **No real hardware was tested.**
Source: Ulf Hansson's `mmc.git`, `next` branch at 7cc687aec. Fix: `patches/card-detect-v1.diff`.

## What goes wrong

An SPI card slot can have a card-detect pin that says whether a card is inserted.
`mmc_spi_probe()` turns the slot on first and asks for that pin afterwards:

1. `mmc_add_host()` makes the slot live and immediately queues a card scan on another thread.
2. The scan asks `mmc_gpio_get_cd()` whether a card is there. The pin is not set up yet, so the
   answer is -ENOSYS (-38). `mmc_rescan()` stops only on 0 ("empty"), so it goes on and probes the slot.
3. Only then does `mmc_spi_probe()` request the pin.

Consequences, all reproduced on the unmodified kernel:

- **The pin is ignored on the first scan.** A slot marked empty is probed anyway.
- **Probe can fail with the slot already live.** If the pin's GPIO driver is not ready, probe
  returns -EPROBE_DEFER after the card, and its disk, may already have appeared. They are torn down again.
- **The slot can stay dead.** If the slot also has an `interrupts` property, that failure path never
  frees the interrupt, so every retry fails with -EBUSY. No board file in mainline has both properties.

### Trace (function_graph with return values)

| Original | Fixed |
|---|---|
| `mmc_add_host()` returns | `mmc_gpiod_request_cd()` = 0 |
| `mmc_gpio_get_cd()` = -38 (pin unknown) | `mmc_add_host()` returns |
| `mmc_attach_sd()` = 0 (card registered) | `mmc_gpio_get_cd()` = 0 (empty) |
| `mmc_gpiod_request_cd()` = 0, about 25 ms after it started | no attach |
| slot marked empty, card present | slot marked empty, no card |

## Which change caused it

| Commit | Date | Effect |
|---|---|---|
| before bf287a90ceed | | GPIOs requested in `mmc_spi_get_pdata()`, before `mmc_add_host()`: correct order |
| **bf287a90ceed** "mmc: mmc_spi: Support CD/RO GPIOs" | 2013 | moved the request after `mmc_add_host()`: **the regression** |
| d4d11449088e "mmc: don't request CD IRQ until mmc_start_host()" | 2014 | the GPIO request no longer enables the interrupt, so the late order has no benefit; its changelog says such drivers should ideally request CD first |
| 5716fb9bd9c6 | 2018 | added -EPROBE_DEFER handling, but after the slot is live |

This comes from reading the history. The 2013 kernels were not built and run.

## The fix

Request both GPIOs first, then the board interrupt, then call `mmc_add_host()`. `mmc_start_host()`
already requests the card-detect interrupt and queues the first scan, so two explicit calls go away.
A deferred probe now fails before anything is live and before any interrupt is held.

Checked by reading: the two in-tree users of board data. `mach-ecovec24` relies on its polling and
polarity flags being set before the GPIO request, and the fix keeps that order. `mpc832x_rdb` has no GPIOs.

## Setups

| Name | Kernel | Harts* | RAM | Difference |
|---|---|---|---|---|
| dbg-4cpu | lockdep, slab debug | 5 | 512M | reference |
| dbg-1cpu | same | 2 | 256M | one application CPU |
| dbg-2cpu-sdhc | same | 3 | 1G | 4 GB SDHC card |
| dbg-cpu-load | same | 5 | 512M | 6 busy processes |
| dbg-wp-pin | same | 5 | 512M | write-protect pin, checked both ways |
| dbg-irq-line | same | 5 | 512M | `interrupts` as well as `gpios` |
| fast-4cpu | PREEMPT, HZ=1000, no debug | 5 | 512M | |
| fast-1cpu | same | 2 | 256M | one application CPU |
| fast-1thread | same | 5 | 512M | QEMU on a single thread |
| fast-activelow | same | 5 | 512M | active-low pin |
| fast-5MHz-sdhc | same | 5 | 512M | 5 MHz bus, SDHC card |
| kasan-4cpu | KASAN, DEBUG_OBJECTS | 5 | 1G | |
| kasan-2cpu | same | 3 | 1G | SDHC card |
| uniproc | SMP off, HZ=100 | 2 | 256M | |

*QEMU's count; one is the board's small management core, which does not run Linux.

Per VM: 40 empty-slot tries each followed by an insert, 40 inserts at a random moment during probe
(0 to 60 ms), 10 deferrals (GPIO provider unbound, then bound again).

## Results, all completed VMs

Main matrix (incomplete VMs replaced by their identical rerun), plus the extra runs and the two stall tests:

| | Original | Fixed |
|---|---|---|
| VMs | 84 | 112 |
| Card appears in a slot marked empty | 1865/3360 | **0/4480** |
| Missed inserts | 0/3360 | 0/4480 |
| Insert lost during probe | 0/3360 | 0/4480 |
| Slot dead after deferral | 10/840 (all in dbg-irq-line, 10/10) | **0/1120** (dbg-irq-line 0/30) |
| Wrong write-protect state / kernel warnings | 0 / 0 | 0 / 0 |

Zero in 4480 tries puts the 95% upper bound near 0.07% per try, pooled over setups. Most of those tries are in the
fast 4-CPU setups; each other setup has only 120 fixed-kernel tries, so its own bound is about 2.5%.

Two result lines in stall2 (VM 40 race, VM 56 deferral, both original kernel) were split twice and read from the logs by hand.

## Results, main matrix

| Setup | Kernel | VMs | Phantom card in empty slot | Missed inserts | Lost insert during probe | Slot dead after deferral | WP wrong | Kernel warnings | Incomplete |
|---|---|---|---|---|---|---|---|---|---|
| dbg-2cpu-sdhc | base | 1 | 40/40 | 0/40 | 0/40 | 0/0 | 0 | 0 | 1 |
| dbg-2cpu-sdhc | fix | 3 | 0/120 | 0/120 | 0/80 | 0/20 | 0 | 0 | 1 |
| dbg-1cpu | base | 1 | 40/40 | 0/40 | 0/0 | 0/0 | 0 | 0 | 1 |
| dbg-1cpu | fix | 3 | 0/120 | 0/120 | 0/0 | 0/0 | 0 | 0 | 3 |
| dbg-4cpu | base | 1 | 31/40 | 0/40 | 0/0 | 0/0 | 0 | 0 | 1 |
| dbg-4cpu | fix | 3 | 0/120 | 0/120 | 0/80 | 0/20 | 0 | 0 | 1 |
| fast-4cpu | base | 1 | 23/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| fast-4cpu | fix | 3 | 0/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 2 |
| dbg-cpu-load | base | 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0 | 0 | 1 |
| dbg-cpu-load | fix | 3 | 0/80 | 0/80 | 0/0 | 0/0 | 0 | 0 | 3 |
| fast-1cpu | base | 1 | 28/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| fast-1cpu | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| fast-activelow | base | 1 | 0/0 | 0/0 | 0/0 | 0/0 | 0 | 0 | 1 |
| fast-activelow | fix | 3 | 0/80 | 0/80 | 0/80 | 0/20 | 0 | 0 | 1 |
| fast-1thread | base | 1 | 32/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| fast-1thread | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| dbg-irq-line | base | 1 | 40/40 | 0/40 | 0/40 | 10/10 | 0 | 0 | 0 |
| dbg-irq-line | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| fast-5MHz-sdhc | base | 1 | 31/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| fast-5MHz-sdhc | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| dbg-wp-pin | base | 1 | 40/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| dbg-wp-pin | fix | 3 | 0/120 | 0/120 | 0/120 | 0/20 | 0 | 0 | 1 |
| uniproc | base | 1 | 40/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| uniproc | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| kasan-2cpu | base | 1 | 40/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| kasan-2cpu | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| kasan-4cpu | base | 1 | 40/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| kasan-4cpu | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| **total** | base | 14 | 425/480 | 0/480 | 0/400 | 10/90 | 0 | 0 | 5 |
| **total** | fix | 42 | 0/1520 | 0/1520 | 0/1240 | 0/300 | 0 | 0 | 12 |

Zero failures in 1520 tries: 95% upper bound on the per-try failure rate is about 0.20% (rule of three).

First round, with the original time limits. "Incomplete" means the VM hit its limit; its finished phases are
counted. Three result lines (one here, two in the rerun) were split by kernel messages and recovered with `recount.py`.

## The incomplete VMs, and the rerun

| Setup | Kernel | VMs | Phantom card in empty slot | Missed inserts | Lost insert during probe | Slot dead after deferral | WP wrong | Kernel warnings | Incomplete |
|---|---|---|---|---|---|---|---|---|---|
| fast-activelow | base | 11 | 211/440 | 0/440 | 0/440 | 0/110 | 0 | 0 | 0 |
| fast-activelow | fix | 11 | 0/440 | 0/440 | 0/440 | 0/110 | 0 | 0 | 0 |
| dbg-2cpu-sdhc | base | 1 | 40/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| dbg-2cpu-sdhc | fix | 1 | 0/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| dbg-4cpu | base | 1 | 40/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| dbg-4cpu | fix | 1 | 0/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| fast-4cpu | base | 10 | 208/400 | 0/400 | 0/400 | 0/100 | 0 | 0 | 0 |
| fast-4cpu | fix | 12 | 0/480 | 0/480 | 0/480 | 0/120 | 0 | 0 | 0 |
| dbg-1cpu | base | 1 | 40/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| dbg-1cpu | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| dbg-cpu-load | base | 1 | 40/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| dbg-cpu-load | fix | 3 | 0/120 | 0/120 | 0/120 | 0/30 | 0 | 0 | 0 |
| dbg-wp-pin | fix | 1 | 0/40 | 0/40 | 0/40 | 0/10 | 0 | 0 | 0 |
| **total** | base | 25 | 579/1000 | 0/1000 | 0/1000 | 0/250 | 0 | 0 | 0 |
| **total** | fix | 32 | 0/1280 | 0/1280 | 0/1280 | 0/320 | 0 | 0 | 0 |

Zero failures in 1280 tries: 95% upper bound on the per-try failure rate is about 0.23% (rule of three).

17 matrix VMs did not finish: 13 were just slow, 4 had frozen. All 17 were repeated with the same kernel, board, seed
and tries but a 560 s limit, plus 40 extra fast 4-CPU VMs. All 57 finished.

**The freezes are a QEMU problem, not a kernel one.** Controls:

- `results/stall`: 40 VMs without extra load. No stall, so no information.
- `results/stall2`: 60 VMs next to 3 heavily loaded ones. 16 stalls in 12 VMs, 6 per kernel. Each was left alone for
  40 s and none recovered. Each resumed about 0.35 s after `info version` on QEMU's monitor (0.3 s of that is the
  script's own wait). That command only prints QEMU's version and gives the guest no input.
- Register dumps of an earlier stall showed an idle CPU with an enabled timer interrupt already pending, which must
  wake it. The likely mechanism is a wake-up lost in QEMU's multi-threaded emulation. The exact QEMU bug was not found.

## Limits

- QEMU only. Timing on real boards differs.
- The empty-slot test depends on QEMU's card still answering while the pin says "empty". On a real
  empty slot nothing answers, so the visible effect there is a wasted probe, not a phantom card.
  The deferral test does not depend on this.
- Deferral was forced by unbinding the GPIO provider and binding by hand. In a normal device-tree boot,
  fw_devlink usually holds the driver back until the provider is ready, which hides the problem.
- Zero failures is a bound, not proof: see the rate under the tables.
