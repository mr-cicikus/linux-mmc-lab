/* PID 1 of the undervoltage lab. m = 1..3 see uvlab.c; m=4: event and driver unbind at once; m=5: event d us after the scan began, no holds
 * All markers go through /dev/kmsg, one write per line, so other output can't break them. */
static char buf[4096], cl[2048];
#define Q "/sys/module/mmc_core/parameters/"
static int rd(const char *p) { int f = open(p, O_RDONLY), n; if (f < 0) return -1; n = read(f, buf, sizeof(buf) - 1); close(f); buf[n < 0 ? 0 : n] = 0; return n; }
static int wr(const char *p, const char *v) { int f = open(p, O_WRONLY), n; if (f < 0) return -1; n = write(f, v, strlen(v)); close(f); return n; }
static void say(const char *s) { char b[128]; snprintf(b, sizeof(b), "<6>LAB: %s\n", s); wr("/dev/kmsg", b); }
static int arg(const char *k, int d) { char *s = strstr(cl, k); return s ? atoi(s + strlen(k)) : d; }
static int is(const char *p, int ms) { for (; ms > 0; ms -= 5) { if (rd(p) > 0 && buf[0] == '1') return 1; usleep(5000); } return 0; }
int main(void) {
	int i, m, f; char b[32];
	mkdir("/proc", 0755); mkdir("/sys", 0755); mkdir("/dev", 0755); mount("proc", "/proc", "proc", 0, 0); mount("sysfs", "/sys", "sysfs", 0, 0); mount("d", "/dev", "devtmpfs", 0, 0);
	rd("/proc/cmdline"); strcpy(cl, buf); m = arg(" m=", 1);
	for (i = 0; i < 1600; i++) { f = open("/sys/block/mmcblk0/size", O_RDONLY); if (f >= 0) { close(f); break; } usleep(5000); }
	say(f >= 0 ? "start state ok=yes" : "start state ok=no"); usleep(500000);
	if (m <= 3) { snprintf(b, sizeof(b), "%d", m); wr(Q "lab_uv", b); say("EJECT-NOW"); say(is(Q "lab_gone", 10000) ? "removal seen" : "NO REMOVAL"); }
	if (m == 4) { snprintf(b, sizeof(b), "%d", arg(" slow=", 50)); wr(Q "lab_slow", b); if (arg(" gone=", 0)) { snprintf(b, sizeof(b), "%d", 0); wr(Q "lab_d", b); say("EJECT-NOW"); is(Q "lab_gone", 10000); } else wr(Q "lab_uv", "9");
		usleep(arg(" d=", 0)); say("unbinding"); wr("/sys/bus/pci/drivers/sdhci-pci/unbind", "0000:00:01.0"); say("unbound"); usleep(400000); }
	if (m == 5) { snprintf(b, sizeof(b), "%d", arg(" d=", 0)); wr(Q "lab_d", b); say("EJECT-NOW"); say(is(Q "lab_gone", 10000) ? "removal seen" : "NO REMOVAL"); }
	if (m == 1 || m == 5) { say(is(Q "lab_done", 60000) ? "removal finished" : "REMOVAL NEVER FINISHED"); usleep(300000); }
	if (m == 6 || m == 8) { /* undervoltage during a host unbind, card in place: 6 at position pos with a held suspend, 8 without holds, d us after the stop began */
		snprintf(b, sizeof(b), "%d", arg(" hold=", 0)); wr(Q "lab_hold", b); if (m == 6) { snprintf(b, sizeof(b), "%d", arg(" pos=", 1)); wr(Q "lab_pos", b); } else { snprintf(b, sizeof(b), "%d", arg(" d=", 0)); wr(Q "lab_ud", b); }
		say("unbinding"); wr("/sys/bus/pci/drivers/sdhci-pci/unbind", "0000:00:01.0"); say("unbound"); usleep(500000); }
	if (m == 7) { /* the scan removes the card and finds it again, the event arrives in between */
		wr(Q "lab_uv", "1"); wr(Q "lab_lost", "1"); say(is(Q "lab_done", 30000) ? "removal finished" : "REMOVAL NEVER FINISHED"); usleep(1500000);
		f = open("/dev/mmcblk0", O_RDONLY); i = f >= 0 ? read(f, buf, 512) : -1; say(f < 0 ? "no block device" : i == 512 ? "read works" : "read fails"); if (f >= 0) close(f); }
	say("poweroff now"); reboot(LINUX_REBOOT_CMD_POWER_OFF); for (;;) sleep(1);
}
