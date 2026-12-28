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
