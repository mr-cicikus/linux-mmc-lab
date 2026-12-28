/* LAB ONLY. A simulated VMMC regulator, a real undervoltage event, and holds that fix the order of events. */
#include <linux/module.h>
#include <linux/kthread.h>
#include <linux/delay.h>
#include <linux/regulator/fixed.h>
#include <linux/regulator/machine.h>
#include <linux/regulator/driver.h>
#include "../../regulator/internal.h"
struct mmc_host *lab_uv_host;
static int lab_uv, lab_gone, lab_done, lab_go, lab_uvrun, lab_slow, lab_d = -1;
module_param(lab_gone, int, 0444); module_param(lab_done, int, 0444); module_param(lab_uvrun, int, 0444);
module_param(lab_slow, int, 0644);	/* ms the undervoltage work waits before it starts, to widen a window */
module_param(lab_d, int, 0644);		/* no holds: fire the event this many us after the next scan began */
static struct regulator_consumer_supply lab_sup[] = { REGULATOR_SUPPLY("vmmc", "0000:00:01.0") };
static int __init lab_reg(void) { regulator_register_always_on(0, "lab-vmmc", lab_sup, 1, 3300000); return 0; }
subsys_initcall(lab_reg);
static void lab_fire(void)
{
	pr_info("LAB: undervoltage event\n");
	regulator_notifier_call_chain(lab_uv_host->supply.vmmc->rdev, REGULATOR_EVENT_UNDER_VOLTAGE, NULL);
}
/* 1 event while the scan is about to remove the card; 2 same, but shutdown disabled scans first; 3 like 2 without event */
static int lab_thread(void *u)
{
	while (!READ_ONCE(lab_gone)) usleep_range(500, 1000);
	if (lab_uv > 1) while (!READ_ONCE(lab_uv_host->rescan_disable)) usleep_range(500, 1000);
	if (lab_uv > 1) pr_info("LAB: shutdown disabled card detection\n");
	if (lab_uv < 3) lab_fire();
	msleep(200); pr_info("LAB: scan continues, undervoltage work running=%d\n", READ_ONCE(lab_uvrun)); WRITE_ONCE(lab_go, 1);
	return 0;
}
static int lab_set(const char *v, const struct kernel_param *kp)
{
	int r = param_set_int(v, kp);

	if (r) return r;
	if (lab_uv == 9) lab_fire(); else if (lab_uv) kthread_run(lab_thread, NULL, "lab_uv");
	return 0;
}
static const struct kernel_param_ops lab_ops = { .set = lab_set, .get = param_get_int };
module_param_cb(lab_uv, &lab_ops, &lab_uv, 0644);
static int lab_fire_fn(void *u) { u64 t = ktime_get_ns() + lab_d * 1000ull; while (ktime_get_ns() < t) cpu_relax(); lab_fire(); return 0; }
static struct task_struct *lab_ft;
void lab_uv_scan(void) { static bool f; if (lab_d >= 0 && !f) { f = true; lab_ft = kthread_run(lab_fire_fn, NULL, "lab_fire"); } }
void lab_uv_gone(void)
{
	int i;

	WRITE_ONCE(lab_gone, 1); pr_info("LAB: the scan found the card gone\n");
	if (lab_uv >= 1 && lab_uv <= 3) for (i = 0; i < 8000 && !READ_ONCE(lab_go); i++) usleep_range(1000, 1100);
}
void lab_uv_done(void) { WRITE_ONCE(lab_done, 1); pr_info("LAB: card removal finished\n"); }
void lab_uv_work(int on) { WRITE_ONCE(lab_uvrun, on); pr_info("LAB: undervoltage work %s\n", on ? "begins" : "ends"); if (on && lab_slow) msleep(lab_slow); }

/* Second review: does the undervoltage work overlap the teardown of the card when the whole host is removed?
 * lab_pos 1: event right after card detection was stopped, 2: event right before bus_ops->remove(). The hook waits until the work is inside
 * the emergency suspend, or 200 ms. lab_hold: ms the emergency suspend is held with the host claimed. lab_ud: no holds, event this many us
 * after mmc_stop_host() began. lab_lost: the next scan believes once that the card is gone, although it is still there. */
static int lab_pos, lab_hold, lab_ud = -1, lab_lost, lab_insus;
module_param(lab_pos, int, 0644); module_param(lab_hold, int, 0644); module_param(lab_ud, int, 0644);
static int lab_lost_set(const char *v, const struct kernel_param *kp) { int r = param_set_int(v, kp); if (!r && lab_lost) mmc_detect_change(lab_uv_host, 0); return r; }
static const struct kernel_param_ops lab_lost_ops = { .set = lab_lost_set, .get = param_get_int };
module_param_cb(lab_lost, &lab_lost_ops, &lab_lost, 0644);
static int lab_ufire_fn(void *u) { u64 t = *(u64 *)u + lab_ud * 1000ull; while (ktime_get_ns() < t) cpu_relax(); lab_fire(); return 0; }
void lab_uv_stop(int pos)
{
	static u64 t0; int i;

	if (pos == 0 && lab_ud >= 0) { struct task_struct *t = kthread_run(lab_ufire_fn, &t0, "lab_ufire"); t0 = ktime_get_ns() + 2000000; (void)t; while (ktime_get_ns() < t0) cpu_relax(); }
	if (!pos || pos != lab_pos) return;
	pr_info("LAB: position %d reached\n", pos); lab_fire();
	for (i = 0; i < 200 && !READ_ONCE(lab_insus); i++) usleep_range(1000, 1100);
	pr_info("LAB: teardown continues, emergency suspend running=%d\n", READ_ONCE(lab_insus));
}
void lab_uv_sus(int on) { WRITE_ONCE(lab_insus, on); pr_info("LAB: emergency suspend %s\n", on ? "begins" : "ends"); if (on && lab_hold) msleep(lab_hold); }
void lab_uv_chk(const char *w) { if (READ_ONCE(lab_insus)) pr_info("LAB: OVERLAP emergency suspend with %s\n", w); else if (READ_ONCE(lab_uvrun)) pr_info("LAB: OVERLAP undervoltage work with %s\n", w); }
int lab_uv_lost(int err) { if (lab_lost) { lab_lost = 0; pr_info("LAB: pretending the card is gone\n"); return 1; } return err; }
