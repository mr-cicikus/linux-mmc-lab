# Review request: shutdown fix, version 3

This folder is meant to be read on its own, by a person or by another AI. It explains the bug, what the code is meant to do,
why it is written this way, how it was tested, and what we are least sure about. **Please try to prove it wrong.**

Status: **proposal, not sent to linux-mmc yet.** The code and all planned tests are complete. Everything was tested in QEMU only. Claude Code (Claude Opus 5.6) wrote the
patches, tests and these notes, under my direction. GPT Astra reviewed three earlier states of this branch. [Its first review](#first-outside-review-gpt-astra) led to patch 1, [its second](#second-outside-review-gpt-astra) found a mistake in that patch.

| File | What it is |
|---|---|
| [1of3](patches/v3-1of3.patch), [2of3](patches/v3-2of3.patch), [3of3](patches/v3-3of3.patch) | the three patches with their messages |
| [patches/two-patch-v3-to-v3.diff](patches/two-patch-v3-to-v3.diff) | only what changed since the first review |
| [patches/review2-to-v3.diff](patches/review2-to-v3.diff) | only what changed since the second review |
| [patches/v2-to-v3.diff](patches/v2-to-v3.diff) | only what changed since version 2 |
| [RESULTS.md](RESULTS.md) | all result tables, generated from the result files |
| [TOOLS.md](TOOLS.md) | how the tests work and how to run them |
| [results/](results) | one line per VM (`*.jsonl`) and all console logs |

Base: 7cc687aec (`next` branch of Ulf Hansson's `mmc.git`). Affected files: `drivers/mmc/core/{core,host,bus,mmc,regulator}.c`, `core.h`, `include/linux/mmc/card.h`.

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

**3. Deadlock between undervoltage and card removal** (since 3202d6ed9368, no shutdown needed). Patch 1.

```
kworker: mmc_rescan()                       kworker: mmc_undervoltage_workfn()
  mmc_detect(): the card is gone              __mmc_stop_host()
  mmc_remove_card()                             cancel_delayed_work_sync()  waits for mmc_rescan()
    cancel_work_sync()  waits for the undervoltage work
```

It needs an eMMC with power-off notification on a host that treats it as removable, and a regulator that reports undervoltage. We don't know how common that is.

## What the code is meant to guarantee

| # | Guarantee | Where |
|---|---|---|
| G1 | When the reboot notifier has returned, no `mmc_rescan()` is running past its first check, and none can get past it later | `mmc_host_reboot_notify()`, `__mmc_stop_host()`, `mmc_rescan()` |
| G2 | Card detection is enabled completely (flag, interrupt, first scan) or not at all, as seen by `__mmc_stop_host()` | `mmc_start_host()` |
| G3 | A host that is added during or after the notifier never starts card detection. Its slot is not powered up, or powered off again if the notifier ran during power up | `mmc_start_host()` |
| G4 | `mmc_bus_shutdown()` never touches the host of a card once `mmc_remove_card()` has marked it | `card->removing` |
| G5 | A card that is not being removed is always shut down, also if it was only just added | `card->removing`, not `MMC_STATE_PRESENT` |
| G6 | Every call to `__mmc_stop_host()` waits for a running scan. A host driver may queue another one later (`dw_mmc`, `mtk-sd` and `tmio` do, from their own interrupt), which returns without touching the card. Drivers must stop their interrupt before they free the host, as today | `cancel_delayed_work_sync()` on every call |
| G7 | Card detection never waits for the undervoltage work. The undervoltage work always waits for a running scan before it looks at the card | `mmc_regulator_unregister_undervoltage_notifier()`, `__mmc_stop_host()` |
| G8 | When a host is removed, the undervoltage work is finished, and can't be queued again, before anything of the card is torn down. This is the order the original code had | `mmc_stop_host()` |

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
| Why check the flag twice in `mmc_start_host()`? | As Bart suggested. The first check avoids powering up a slot for nothing, the second closes the race, as power up sleeps for about 20 ms. |
| Why may `mmc_remove_card()` skip waiting for the undervoltage work? | From a scan: the work waits for the scan first, and then sees no card or a new one. From a host removal: `mmc_stop_host()` has already waited. |
| Why does `mmc_stop_host()` unregister the notifier, which `mmc_remove_card()` does as well? | Waiting is only final once no new event can arrive. `mmc_remove_card()` still needs its own call for a scan. Unregistering twice is harmless: the second call finds nothing and returns -ENOENT, as it already does for every eMMC without the notifier. |
| What if the waiting work finds a new card? | It suspends that card and marks it removed. We think that is right: the event is about the supply, not about one card, the new card is on the same supply, and `host->undervoltage` lets each host handle only one event, so nothing else would protect it. |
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

On `mmc_handle_undervoltage()` as a second writer of `card->state`, which Bart named: `card->removing` is a separate field, so it can't be affected.

## First outside review (GPT Astra)

It reviewed commit f402184 of this branch, which had two patches. We checked each point before changing anything.

| Finding | Checked how | Result |
|---|---|---|
| Scan and undervoltage work can wait for each other | Reproduced: 3 of 3 with a forced order. Without any pause 18 of 60 VMs of the **original** kernel hung, and 20 of 180 in a second round. lockdep names the same cycle | **real**, older than this series, and version 2 and the two-patch version 3 have it too. Fixed by patch 1 |
| G6 claimed too much | read the drivers | right, reworded. No code change |
| A scan that registers a reboot notifier would deadlock with ours | searched `drivers/mmc`, `drivers/bluetooth`, `drivers/net/wireless` for direct calls | no case found, also not by the reviewer. A driver outside the tree could do it |
| 69 SPI timing tests had no card removal | counted | right. In the complete campaign it is 523 of 2,160. Now counted separately |
| 7 statement stops never ejected the card, as the marker was broken up on the console | counted | right. All stops were repeated on the final series, with a marker that can't be broken up and with QEMU confirming each eject |
| "ok" was decided by the power-off message | - | right. In the undervoltage tests "ok" means that the VM switched itself off. In the others it still means the message |
| Only one flag check, unlike Bart's suggestion | read Bart's mail | right. The first check is back |

## Second outside review (GPT Astra)

It reviewed commit 95afed9 of this branch, the first form of the three patches.

| Finding | Checked how | Result |
|---|---|---|
| In a host removal, patch 1 waited for the undervoltage work only after the card was torn down. The emergency suspend could run during `device_del()` and `cqe_disable()` | Event forced into the gap: overlap in 5 of 5 VMs. Without any pause the work was still running at `device_del()` in 28 of 60 VMs, in 21 of them inside the emergency suspend. The original kernel: 0 | **real, and a mistake of our patch**: the original waits before the teardown. Fixed in `mmc_stop_host()`: 0 of 5 and 0 of 60. We saw no crash from it, also not with KASAN. QEMU has no CQE, so that part was only checked by position |
| The work can act on a card that the same scan found after removing the old one | Reproduced by making one scan believe that the card is gone | happens, and we think it is right, see the table above. The original deadlocks at that point. Not starting a card while the supply is failing would be a separate change |
| Our reader-unplug tests missed the gap | read the logs | right. New tests `m=6` and `m=8` |

All campaigns were repeated on the final series after this change.

A third look at commit 6fb5907 recounted the results from the logs and found no new problem in the code. It corrected the texts: two of the
"statement stops" of the original kernel crashed before they reached the stop, and Bart, not only Sashiko, had asked for reading `rescan_disable` under the lock.

## Where we would look first

1. Can anything wait for `mmc_detect_lock` while holding something that `mmc_gpiod_request_cd_irq()` or `disable_irq()` needs?
2. Is there a way to reach `mmc_bus_shutdown()` or the bus `->shutdown()` callbacks with `host->bus_ops` or `host->card` NULL that `removing` does not cover?
3. Does any host driver rely on scans while `mmc_start_host()` is still powering up?
4. Can the notifier now wait for a long time in some `mmc_rescan()` that does not involve firmware?
5. Patches 1 and 2 ask for a backport to `stable`. Are they small and safe enough for that?
6. Is the fallback worth keeping, given that it can still deadlock?
7. Can the undervoltage work still meet a card or host that is being torn down, on any path that G7 and G8 miss?

## Not tested

Real hardware, SDIO (as in Michael Wu's report), UHS-II, a real regulator, an eMMC that really has power-off notification (the test kernel only assumes it), command queueing (CQE), other architectures. QEMU emulates RISC-V on an x86 PC,
so reordering that only weakly ordered CPUs do is not covered. KCSAN was not run: this kernel does not support it on RISC-V.
