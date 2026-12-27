# Shutdown racing with card removal

## The bug

`device_shutdown()` holds the device lock of the card while `mmc_bus_shutdown()` waits for a running `mmc_rescan()`.
If that scan has just noticed that the card is gone, it needs the same lock to remove the card: the system hangs.
Slightly later there is no deadlock, but `host->bus_ops` is already NULL: the kernel crashes.
This came with 87a0d90fcd31 (November 2024). Michael Wu reported it in October 2025.

## The patches

- **v1** stopped card detection from one reboot notifier per host, an idea from Adrian Hunter.
- Bart Van Assche's review showed that v1 misses a host that is added late, and a host that is unplugged during shutdown.
- **v2, patch 1** uses one notifier for all hosts, plus a flag that keeps late hosts from starting card detection (Bart's design).
- **v2, patch 2** makes shutdown skip a card that is already being removed. This is an older, separate bug.

## Results without changes to the timing

One shutdown per VM, card removed at varying times around power off. Run sets s1, s2, s3, v1, w4 and w5.

| | Original | Michael Wu's 2025 patch | v1 | v2 |
|---|---|---|---|---|
| SD, `mmc_spi` | 32 hung, 34 crashed of 108 | 29 crashed of 108 | 0 of 108 | 0 of 108 |
| SD, `sdhci-pci` | 2 hung, 9 crashed of 60 | not tested | 0 of 60 | 0 of 60 |
| eMMC, `sdhci-pci` | 4 hung, 1 crashed of 60 | not tested | 0 of 60 | 0 of 60 |
| Two SD readers, `sdhci-pci` | 5 hung, 8 crashed of 60 | not tested | not tested | 0 of 60 |

v2 was also run with restart, a card left in, a card inserted, reads during shutdown, one CPU, lockdep and KASAN
(w4, w5, w6, u4, u5): no failures or kernel warnings in 275 runs, apart from one false alarm, see below.
Unplugging a reader or adding one late never failed on any kernel without the pauses (u1, u4), so those races are rare.

## Results with lab-only pauses

The pauses make the race windows wider. They show that a failure is possible, not how often it happens.

| Case | Original | v1 | v2 patch 1 only* | v2 |
|---|---|---|---|---|
| Reader unplugged during shutdown (u2, u4) | 10 of 22 | 10 of 22 | 5 of 22 | 0 of 66 |
| Reader added late, card then removed (u2, u4) | 12 of 14 | 11 of 14 | 0 of 14 | 0 of 28 |
| Slot without a card-detect pin (v2, w3, w4) | 17 of 48 | 0 of 24 | not tested | 0 of 24 |

*An early draft (`shutdown-v2-draft1.diff`).

## Two problems in our own drafts of v2

**Waiting for firmware (fw1, fw2).** The notifier waits for a running card scan. If that scan probes a card whose driver
waits for missing firmware, shutdown waits too. Fixed by running after the notifier of the firmware loader.
Tested with an SD card that asks for a missing file (`lab-only-firmware.diff`), not with a real Wi-Fi card.

| Original | v2 draft 2 | v2 draft 3 | v2 |
|---|---|---|---|
| 0 of 3 stuck | 3 of 3 stuck | 0 of 3 | 0 of 10 |

**A notifier that never runs (cut1, cut2).** Another notifier can fail and end the chain first, like the one of a watchdog
that can't be stopped. Tested with one that always fails (`lab-only-chain-cut.diff`).

| Original | v2 draft 3 | v2 |
|---|---|---|
| 23 of 40 failed | 0 of 40 | 8 of 40 hung |

v2 keeps the older calls that draft 3 had removed, although draft 3 did better here. Those calls came from fixes for real
hardware (66c915d09b94, 87a0d90fcd31), which QEMU can't reproduce. So in this rare case the hang is still possible, as it is today.

## Limits and mistakes

- QEMU only. SDIO, as in Michael Wu's report, and UHS-II were not tested.
- `shut*-weak` are invalid: a leftover scan had usually removed the card long before shutdown.
- The polling runs in r2, w1 and w2 did not race. Sets v2, w3 and w4 replace them.
- In s5 one pause was in the wrong place. s6 repeats it correctly.
- The first 85 runs with two readers (w4) never started, because of a wrong QEMU option. w5 repeats them.
- Too many slow checker VMs at once (w4, u4): 14 hit the 90 s limit, and one was reported as hung by the 5 s alarm. All 15 cases
  passed when repeated with fewer VMs, a 60 s alarm and a 300 s limit (w6, u5). The first report stays in the table as `HANG`.
- w1, w2, u1, u2 and u3 tested earlier drafts of v2 (`shutdown-v2-draft*.diff`), w4, w5, w6, u4, u5 and fw2 the final one.
