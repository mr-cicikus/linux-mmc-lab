// LAB ONLY, never part of a patch. Included at the end of drivers/mmc/core/core.c by labpatch.py.
//
// Races the real functions against each other many times per VM. Two pinned kernel threads meet at a
// spin barrier and then start at a chosen offset. Offsets are set and measured with the cycle counter,
// which QEMU (TCG, no icount) maps to the host's TSC, so the unit is below one nanosecond.
//
// echo "<test> <tries> <lo ns> <hi ns> <seed>" > /sys/module/mmc_core/parameters/lab_race
//   test 1: mmc_start_host()                      against the reboot notifier (Bart, patch 1)
//   test 2: the marking in mmc_remove_card()      against mmc_card_set_removed() (Bart, patch 2)
//   test 3: lab_arm: the next mmc_remove_card()   against one step of device_shutdown(), plus an I/O error

#include <linux/kthread.h>
#include <linux/irq.h>
#include <linux/moduleparam.h>
#include <linux/ktime.h>
#include <linux/sort.h>
#include <linux/slab.h>

extern void lab_notify(void);			/* host.c: calls mmc_host_reboot_notify() */
extern struct mmc_host *lab_host;
extern int lab_stopped, lab_scan_entered, lab_scan_passed;

static inline u64 cyc(void) { return csr_read(CSR_CYCLE); }
static u64 cyc_per_ms;
static long ns2c(long ns) { return div_s64((s64)ns * (s64)cyc_per_ms, 1000000); }
static long c2ns(s64 c) { return div64_s64(c * 1000000, (s64)cyc_per_ms); }
static void lab_calibrate(void)
{
	u64 t = ktime_get_ns(), c = cyc();

	mdelay(100);
	c = cyc() - c; t = ktime_get_ns() - t;
	cyc_per_ms = div64_u64(c * 1000000, t);
}
static u32 lab_seed = 1;
static u32 rnd32(void) { lab_seed ^= lab_seed << 13; lab_seed ^= lab_seed >> 17; lab_seed ^= lab_seed << 5; return lab_seed; }

struct side { void (*fn)(void); u64 at, began, ended; struct completion go, done; bool stop; };
static struct side A, B;
static atomic_t lab_meet; static u64 lab_t0;

static int lab_thread(void *p)
{
	struct side *s = p;

	for (;;) {
		wait_for_completion(&s->go);
		if (s->stop) { complete(&s->done); return 0; }
		preempt_disable();
		atomic_inc(&lab_meet);
		while (atomic_read(&lab_meet) < 2) cpu_relax();
		if (s == &A) smp_store_release(&lab_t0, cyc() + ns2c(3000));
		while (!smp_load_acquire(&lab_t0)) cpu_relax();
		while (cyc() < lab_t0 + s->at) ;
		s->began = cyc();
		preempt_enable();
		s->fn();
		s->ended = cyc();
		complete(&s->done);
	}
}
static void lab_open(void (*a)(void), void (*b)(void))
{
	struct task_struct *t;

	A = (struct side){ .fn = a }; B = (struct side){ .fn = b };
	init_completion(&A.go); init_completion(&A.done); init_completion(&B.go); init_completion(&B.done);
	t = kthread_create(lab_thread, &A, "lab_a"); kthread_bind(t, 1); wake_up_process(t);
	t = kthread_create(lab_thread, &B, "lab_b"); kthread_bind(t, 2); wake_up_process(t);
}
static void lab_close(void) { A.stop = B.stop = true; complete(&A.go); complete(&B.go); wait_for_completion(&A.done); wait_for_completion(&B.done); }
/* B starts off cycles after A (or before, if negative); returns the offset that was really reached */
static s64 lab_go(long off)
{
	atomic_set(&lab_meet, 0); lab_t0 = 0;
	A.at = off < 0 ? -off : 0; B.at = off > 0 ? off : 0;
	complete(&A.go); complete(&B.go);
	wait_for_completion(&A.done); wait_for_completion(&B.done);
	return (s64)(B.began - A.began);
}
static int cmp_s32(const void *a, const void *b) { s32 x = *(s32 *)a, y = *(s32 *)b; return x < y ? -1 : x > y; }
/* what was really covered: offsets reached inside the window, their median spacing and the largest hole */
static void lab_coverage(int test, s32 *o, int n, long lo, long hi)
{
	int i, j = 0; s32 worst = 0, *g;

	sort(o, n, sizeof(*o), cmp_s32, NULL);
	for (i = 0; i < n; i++) if (o[i] >= lo && o[i] <= hi) o[j++] = o[i];
	if (j < 3) { pr_info("LAB: race%d coverage: too few\n", test); return; }
	g = kvmalloc_array(j, sizeof(*g), GFP_KERNEL); if (!g) return;
	for (i = 1; i < j; i++) { g[i - 1] = o[i] - o[i - 1]; worst = max(worst, g[i - 1]); }
	sort(g, j - 1, sizeof(*g), cmp_s32, NULL);
	pr_info("LAB: race%d coverage: in window=%d of %d, window=%ld..%ld ns, median step=%d ns, 99%% step=%d ns, largest hole=%d ns\n",
		test, j, n, lo, hi, g[(j - 1) / 2], g[(j - 1) * 99L / 100], worst);
	kvfree(g);
}

#if LAB_V
static void r1_start(void) { mmc_start_host(lab_host); }
static void r1_stop(void) { lab_notify(); WRITE_ONCE(lab_stopped, 1); }
static void r1_reset(struct mmc_host *h)
{
	WRITE_ONCE(lab_stopped, 0); lab_scan_entered = lab_scan_passed = 0;
	mmc_shutting_down = false; h->rescan_disable = 1;
	if (h->slot.cd_irq >= 0) devm_free_irq(h->parent, h->slot.cd_irq, h);
	h->slot.cd_irq = -EINVAL;
	cancel_delayed_work_sync(&h->detect);
	if (h->bus_ops) mmc_stop_host(h);
	mmc_claim_host(h); mmc_power_off(h); mmc_release_host(h);
	h->rescan_entered = 0; h->ios.power_delay_ms = 0;
}
static void lab_race1(int n, long lo, long hi)
{
	struct mmc_host *h = lab_host; s32 *o = kvmalloc_array(n, sizeof(*o), GFP_KERNEL); int i, irq_on = 0, queued = 0, entered = 0, passed = 0, enabled = 0, started = 0, refused = 0, powered = 0;
	u64 dur = 0; u32 delay = h->ios.power_delay_ms;

	if (!o) return;
	disable_irq(h->slot.cd_irq); r1_reset(h); lab_open(r1_start, r1_stop);
	for (i = 0; i < n; i++) {
		long want = lo + (long)div_u64((u64)(hi - lo) * i, n) + rnd32() % 64;	/* every step is a new offset */
		bool irq, w;

		o[i] = c2ns(lab_go(ns2c(want))); dur += A.ended - A.began;
		irq = h->slot.cd_irq >= 0 && !irqd_irq_disabled(irq_get_irq_data(h->slot.cd_irq));
		w = delayed_work_pending(&h->detect) || lab_scan_entered;
		flush_delayed_work(&h->detect);
		irq_on += irq; queued += w; entered += lab_scan_entered > 0; passed += lab_scan_passed > 0; enabled += !h->rescan_disable;
		if (h->slot.cd_irq >= 0) started++; else { refused++; powered += h->ios.power_mode != MMC_POWER_OFF; }
		r1_reset(h);
	}
	lab_close();
	pr_info("LAB: RESULT race1 tries=%d start-first=%d stop-first=%d | IRQ-LEFT-ON=%d QUEUED-AFTER-STOP=%d SCAN-AFTER-STOP=%d DETECTION-LEFT-ON=%d POWER-LEFT-ON=%d | mean start=%ld ns\n",
		n, started, refused, irq_on, queued, passed, enabled, powered, c2ns(div_u64(dur, n)));
	lab_coverage(1, o, n, lo, hi); kvfree(o);
	h->ios.power_delay_ms = delay; mmc_start_host(h);
}
#else
static void lab_race1(int n, long lo, long hi) { pr_info("LAB: race1 needs version 2 or later\n"); }
#endif

static struct mmc_card *lab_card;
static void lab_mark(struct mmc_card *card)
{
	device_lock(&card->dev);
#if LAB_V == 2
	mmc_card_clr_present(card);
#elif LAB_V == 3
	card->removing = true;
#endif
	device_unlock(&card->dev);
}
static bool lab_marked(struct mmc_card *card)
{
#if LAB_V == 2
	return !mmc_card_present(card);
#elif LAB_V == 3
	return card->removing;
#else
	return true;
#endif
}
static void lab_unmark(struct mmc_card *card)
{
#if LAB_V == 3
	card->removing = false;
#endif
	card->state &= ~MMC_CARD_REMOVED; mmc_card_set_present(card);
}
static void r2_remove(void) { lab_mark(lab_card); }
static void r2_error(void) { mmc_claim_host(lab_card->host); mmc_card_set_removed(lab_card); mmc_release_host(lab_card->host); }
static void lab_race2(int n, long lo, long hi)
{
	s32 *o = kvmalloc_array(n, sizeof(*o), GFP_KERNEL); int i, back = 0, lost = 0;

	lab_card = lab_host->card; if (!o || !lab_card) { pr_info("LAB: race2 no card\n"); return; }
	lab_open(r2_remove, r2_error);
	for (i = 0; i < n; i++) {
		o[i] = c2ns(lab_go(ns2c(lo + (long)(rnd32() % (u32)(hi - lo)))));
		back += !lab_marked(lab_card); lost += !mmc_card_removed(lab_card);
		lab_unmark(lab_card);
	}
	lab_close();
	pr_info("LAB: RESULT race2 tries=%d | MARK-LOST=%d REMOVED-LOST=%d\n", n, back, lost);
	lab_coverage(2, o, n, lo, hi); kvfree(o);
}

/* test 3: a thread waits for the next mmc_remove_card() and then does what device_shutdown() does with the card */
static u64 lab_rm_at; static int lab_armed, lab_with_err; static long lab_off_c, lab_err_c; static DECLARE_COMPLETION(lab_sd_done); static DECLARE_COMPLETION(lab_err_done);
static struct device *lab_parent; static struct mmc_card *lab_held; static int lab_rmw_us; core_param(lab_rmw_us, lab_rmw_us, int, 0644);
static int lab_n_shut, lab_n_late; static s64 lab_off_real;
void lab_remove_hook(struct mmc_card *card)	/* called right before mmc_remove_card() marks the card */
{
	if (!READ_ONCE(lab_armed)) return;
	lab_card = card; smp_store_release(&lab_rm_at, cyc());
	if (lab_with_err) udelay(5);	/* so that the I/O error can begin before the marking */
}
static int lab_shut_thread(void *x)
{
	struct device *dev; u64 t;

	while (!(t = smp_load_acquire(&lab_rm_at))) cpu_relax();
	dev = &lab_card->dev;
	while ((s64)(cyc() - t) < lab_off_c) ;
	lab_off_real = cyc() - t;
	/* device_shutdown() only finds devices that are still on the list */
	if (list_empty(&dev->kobj.entry)) { lab_n_late++; complete(&lab_sd_done); return 0; }
	device_lock(lab_parent); device_lock(dev);
	if (dev->bus && dev->bus->shutdown) dev->bus->shutdown(dev);
	device_unlock(dev); device_unlock(lab_parent);
	lab_n_shut++; complete(&lab_sd_done); return 0;
}
static int lab_err_thread(void *x)	/* an I/O error at the same time, as in mmc_blk_mq_complete_prev_req() */
{
	u64 t;

	while (!(t = smp_load_acquire(&lab_rm_at))) cpu_relax();
	while ((s64)(cyc() - t) < lab_err_c) ;
	if (!lab_rmw_us) {
		mmc_card_set_removed(lab_card);
	} else {	/* the same read-modify-write, only slower */
		unsigned int s = READ_ONCE(lab_card->state);

		udelay(lab_rmw_us); WRITE_ONCE(lab_card->state, s | MMC_CARD_REMOVED);
	}
	complete(&lab_err_done); return 0;
}
static void lab_race3_arm(int with_err, long off, long err)
{
	struct task_struct *t;

	if (!lab_host->card) { pr_info("LAB: race3 no card\n"); return; }
	lab_held = lab_host->card; get_device(&lab_held->dev); lab_parent = get_device(lab_held->dev.parent);
	lab_with_err = with_err; lab_rm_at = 0; lab_off_c = ns2c(off); lab_err_c = ns2c(err); WRITE_ONCE(lab_armed, 1);
	t = kthread_create(lab_shut_thread, NULL, "lab_shut"); kthread_bind(t, 2); wake_up_process(t);
	if (with_err) { t = kthread_create(lab_err_thread, NULL, "lab_err"); kthread_bind(t, 3); wake_up_process(t); }
}

/* test 6: a real power off, off ns after the next mmc_rescan() got past its first check. Runs in the task that writes the parameter, like reboot() */
static int lab_anchor;
static void lab_scan_hook(void) { if (READ_ONCE(lab_anchor) && !lab_rm_at) smp_store_release(&lab_rm_at, cyc()); }
static void lab_power_off_at(long off)
{
	extern void kernel_power_off(void); u64 t, end = cyc() + ns2c(3000000000L);

	lab_rm_at = 0; WRITE_ONCE(lab_anchor, 1); pr_info("LAB: EJECT-NOW\n");
	while (!(t = smp_load_acquire(&lab_rm_at)) && cyc() < end) cond_resched();
	if (!t) { pr_info("LAB: no scan came\n"); return; }
	while ((s64)(cyc() - t) < ns2c(off)) cpu_relax();
	kernel_power_off();
}

static int lab_race_set(const char *v, const struct kernel_param *kp)
{
	int test, n; long lo, hi; u32 seed;

	if (sscanf(v, "%d %d %ld %ld %u", &test, &n, &lo, &hi, &seed) != 5 || (test < 4 && !lab_host)) return -EINVAL;
	if (!cyc_per_ms) { lab_calibrate(); pr_info("LAB: cycle counter runs at %llu per ms\n", cyc_per_ms); }
	if (test != 3) lab_seed = seed | 1;
	if (test == 1) lab_race1(n, lo, hi);
	if (test == 2) lab_race2(n, lo, hi);
	if (test == 3) lab_race3_arm(n, lo, hi);
	if (test == 4) {	/* wait for test 3 to finish */
		wait_for_completion(&lab_sd_done); if (n) wait_for_completion(&lab_err_done);
		WRITE_ONCE(lab_armed, 0);
		put_device(&lab_held->dev); put_device(lab_parent); pr_debug("LAB: off %ld\n", c2ns(lab_off_real));
	}
	if (test == 6) lab_power_off_at(lo);
	if (test == 5) pr_info("LAB: RESULT race3 shutdown-steps=%d too-late=%d\n", lab_n_shut, lab_n_late);
	return 0;
}
static const struct kernel_param_ops lab_race_ops = { .set = lab_race_set };
core_param_cb(lab_race, &lab_race_ops, NULL, 0200);
