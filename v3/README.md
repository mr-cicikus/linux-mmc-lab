# Review request: shutdown fix, version 3

This folder is meant to be read on its own, by a person or by another AI. It explains the bug, what the code is meant to do,
why it is written this way, how it was tested, and what we are least sure about. **Please try to prove it wrong.**

Status: **proposal, not sent to linux-mmc yet.** The code is complete. The last two test campaigns are still running, see [RESULTS.md](RESULTS.md); their tables are partial. Everything was tested in QEMU only. Claude Code (Claude Opus 5.6) wrote the
patches, tests and these notes, under my direction.

| File | What it is |
|---|---|
| [patches/v3-1of2.patch](patches/v3-1of2.patch), [patches/v3-2of2.patch](patches/v3-2of2.patch) | the two patches with their messages |
| [patches/v2-to-v3.diff](patches/v2-to-v3.diff) | only what changed since version 2 |
| [RESULTS.md](RESULTS.md) | all result tables, generated from the result files |
| [TOOLS.md](TOOLS.md) | how the tests work and how to run them |
| [results/](results) | one line per VM (`*.jsonl`) and all console logs |

Base: 7cc687aec (`next` branch of Ulf Hansson's `mmc.git`). Affected files: `drivers/mmc/core/{core,host,bus}.c`, `core.h`, `include/linux/mmc/card.h`.

## The bugs

**1. Deadlock or crash when a card is pulled around power off** (since 87a0d90fcd31).

```
init: device_shutdown()                     kworker: mmc_rescan()
  device_lock(card)                           mmc_sd_detect(): the card is gone
  mmc_bus_shutdown()                          mmc_remove_card()
    __mmc_stop_host()                           device_del()
      cancel_delayed_work_sync()  waits for -->   device_lock(card)  waits for <-- init
```

If shutdown comes a little later, there is no deadlock, but `host->bus_ops` is already NULL when `mmc_bus_shutdown()` uses it.

**2. Crash when a whole reader is unplugged during shutdown** (since 6b086bde7124). `device_del()` drops the card's device lock
before the card leaves the list that `device_shutdown()` walks. Shutdown can still pick the card while its host is being torn down.

## What the code is meant to guarantee

| # | Guarantee | Where |
|---|---|---|
| G1 | When the reboot notifier has returned, no `mmc_rescan()` is running past its first check, and none can get past it later | `mmc_host_reboot_notify()`, `__mmc_stop_host()`, `mmc_rescan()` |
| G2 | Card detection is enabled completely (flag, interrupt, first scan) or not at all, as seen by `__mmc_stop_host()` | `mmc_start_host()` |
| G3 | A host that is added during or after the notifier never starts card detection, and its slot is powered off again | `mmc_start_host()` |
| G4 | `mmc_bus_shutdown()` never touches the host of a card once `mmc_remove_card()` has marked it | `card->removing` |
| G5 | A card that is not being removed is always shut down, also if it was only just added | `card->removing`, not `MMC_STATE_PRESENT` |
| G6 | The detect work is not pending when `__mmc_stop_host()` returns | `cancel_delayed_work_sync()` on every call |

G1 to G3 only hold if the reboot notifier runs. If another notifier fails and ends the chain first, the old calls in
`mmc_bus_shutdown()` and `mmc_host_classdev_shutdown()` still work as they do today, including the old deadlock.

## Locking

- `mmc_detect_lock` (new, one global mutex) protects `mmc_shutting_down` and `host->rescan_disable`, and makes the three steps of
  enabling card detection one step. It is global because the flag is, and starting and stopping hosts is rare. `mmc_rescan()`
  takes it only to read the flag.
- It is never held while waiting for `mmc_rescan()`: `cancel_delayed_work_sync()` is called after the unlock. Otherwise the new lock would deadlock.
- It is held during `devm_request_threaded_irq()` and `disable_irq()`. `disable_irq()` waits for a running interrupt handler.
  The handler, `mmc_gpio_cd_irqt()`, only queues work and does not take the lock.
- `card->removing` is protected by the card's device lock. `device_shutdown()` already holds that lock when it calls `mmc_bus_shutdown()`.

## Why it is written this way

| Question | Answer |
|---|---|
| Why a reboot notifier? | It runs before `device_shutdown()` takes any device lock, so waiting for a scan is safe there. |
| Why priority -1? | The scan may wait for firmware from user space. The firmware loader's notifier (priority 0) cancels that. Ours must come after it. |
| Why keep the old `__mmc_stop_host()` calls? | Fallback if our notifier is never reached. |
| Why check the flag after `mmc_power_up()`, not before? | Power up sleeps for about 20 ms. One check after it, under the same lock as the three steps, leaves no gap. The cost is that a late host is powered up and down once. |
| Why not two checks, as Bart suggested? | One is enough once `rescan_disable = 0` moves into the same locked section. Until then it keeps its initial value 1. |
| Can moving `rescan_disable = 0` lose a scan? | We think not: a scan that runs too early does nothing, and `mmc_start_host()` always queues one after clearing the flag. If one is still pending with a delay, it runs after the flag was cleared. |
| Why a new field, not a bit in `card->state`? | `card->state` is changed without a common lock, so updates can get lost. |

## Review comments on version 2, and what happened to them

From Bart Van Assche (patch 1: b8f77bb0-81ed-4599-9af7-45d416d27c6f@acm.org, patch 2: 04773e5e-9610-42ad-b06b-67f42f1b0536@acm.org)
and [Sashiko AI](https://sashiko.dev/#/patchset/20261227210328.774104-1-paris.oss@icloud.com).

| Point | Reproduced in version 2? | Version 3 |
|---|---|---|
| Notifier runs during `mmc_power_up()`: interrupt left on, scan queued after the stop, slot left powered | yes, often. The queued scan never did any work | fixed (G2, G3) |
| `rescan_disable` read without a lock | no bad effect seen | read under the lock |
| `card->state` changed under different locks, updates lost | yes, 72 in 2,800,000 aligned tries. With the update slowed to 20 us the old crash came back | fixed (G4) |
| A card that was only just added is not shut down (needs a failing notifier) | yes, 10 of 10 with a stop at that place | fixed (G5) |
| Only Sashiko: `mmc_spi` requests the interrupt itself after `mmc_add_host()`, so it stays on for a late host | yes, also in version 3 alone | gone with the separate [card-detect patch](https://lore.kernel.org/linux-mmc/20261227155922.353107-1-paris.oss@icloud.com/). `mmc_spi` is the only such driver |

We disagree on one detail: Bart names `mmc_handle_undervoltage()` as a second writer of `card->state`. `mmc_remove_card()` unregisters
that notifier and cancels its work before it marks the card, so these two should not overlap. The point holds without it.

## Where we would look first

1. Can anything wait for `mmc_detect_lock` while holding something that `mmc_gpiod_request_cd_irq()` or `disable_irq()` needs?
2. Is there a way to reach `mmc_bus_shutdown()` or the bus `->shutdown()` callbacks with `host->bus_ops` or `host->card` NULL that `removing` does not cover?
3. Does any host driver rely on scans while `mmc_start_host()` is still powering up?
4. Can the notifier now wait for a long time in some `mmc_rescan()` that does not involve firmware?
5. Patch 1 asks for a backport to `stable`. Is it small and safe enough for that?
6. Is the fallback worth keeping, given that it can still deadlock?

## Not tested

Real hardware, SDIO (as in Michael Wu's report), UHS-II, undervoltage events, other architectures. QEMU emulates RISC-V on an x86 PC,
so reordering that only weakly ordered CPUs do is not covered. KCSAN was not run: this kernel does not support it on RISC-V.
