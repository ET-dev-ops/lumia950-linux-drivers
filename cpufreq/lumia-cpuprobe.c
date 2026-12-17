// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-cpuprobe: read-only probe of the MSM8992 CPU clock and voltage hardware (Lumia 950, CPU frequency
 * scaling step 0). lumia-cpu-probe loads it once per part (module parameter "part") and unloads it again, saving
 * the log in between, so a read that hangs the phone still leaves everything read before it on disk.
 *
 * Nothing is written to the hardware: every access is a readl() of a mapping made with ioremap() (no
 * request_mem_region, so the apcs mailbox driver keeps its claim on 0xf900d000). Each cluster's registers are read
 * on a CPU of that cluster (work_on_cpu with the CPU hotplug lock held), so the cluster is powered while they
 * are read; an A57 part with CPU 4 and 5 both offline reads nothing.
 *
 * Addresses and offsets are from the Nexus 5X (bullhead, MSM8992) vendor kernel: clock-cpu-8994.c, clock-pll.c,
 * clock-alpha-pll.c, msm8992.dtsi and msm8992-regulator.dtsi (PLLs, muxes, efuse, CPR blocks and fuses), spm.c
 * (SAW2 v2.1 / v3.0 registers), and upstream drivers/pmdomain/qcom/cpr.c (RBCPR registers). Windows' own CPU
 * driver (qcpep8992) uses the same PLLs, SAWs and CPR blocks from the OS, and the DSDT gives the OS the QFPROM
 * range 0xfc4b8000-0xfc4befff.
 *
 * Parts:
 *   fuse     QFPROM: row 22 raw and corrected (speed bins), corrected rows 26-27 (TSENS calibration) and
 *            139-141 (CPR open-loop voltage fuses for apc0 / apc1), decoded.
 *   a53      cluster 0 (CPU 0-3) on CPU 0: ALIAS0 GLB 0xf900d000 (L2 power control, mux, RBCPR clock select) and
 *            its two PLLs at 0xf9015000 (+0x00 PLL0, +0x40 PLLA); decoded to the clock source and rate.
 *   a57      cluster 1 (CPU 4-5) on CPU 4 (or 5): ALIAS1 GLB 0xf900f000 and the PLLs at 0xf9016000.
 *   cci      the CCI's alpha PLL at 0xf9011000 (its mux and divider are behind TrustZone and are not read).
 *   saw-cci  the "system-cci" SAW at 0xf9065000 (drives PM8994 S8 = VDD_APC0, A53 and CCI), on CPU 0.
 *   saw-a57  the "a57-l2" SAW at 0xf9013000 (drives PM8994 S11, leader of S9-S11 = VDD_APC1, A57), on CPU 4.
 *   cpr-a53  the apc0 RBCPR block at 0xf9019000, on CPU 0.
 *   cpr-a57  the apc1 RBCPR block at 0xf901a000, on CPU 4.
 */
#include <linux/cpu.h>
#include <linux/cpumask.h>
#include <linux/errno.h>
#include <linux/io.h>
#include <linux/kernel.h>
#include <linux/math64.h>
#include <linux/module.h>
#include <linux/moduleparam.h>
#include <linux/sizes.h>
#include <linux/string.h>
#include <linux/workqueue.h>

static char *part = "";
module_param(part, charp, 0444);
MODULE_PARM_DESC(part, "fuse, a53, a57, cci, saw-cci, saw-a57, cpr-a53 or cpr-a57");

#define TAG "lumia-cpuprobe: "
#define XO_KHZ 19200
#define AUX_KHZ 600000	/* GPLL0 main, the clusters' "aux" input */
#define MAXREG 48

struct block {
	phys_addr_t base;
	const u16 *off;
	unsigned int n;
	u32 val[MAXREG];
	int cpu;	/* the CPU the reads ran on */
};

static long read_block(void *arg)
{
	struct block *b = arg;
	void __iomem *p;
	unsigned int i;

	p = ioremap(b->base, SZ_4K);
	if (!p)
		return -ENOMEM;
	b->cpu = raw_smp_processor_id();
	for (i = 0; i < b->n; i++)
		b->val[i] = readl(p + b->off[i]);
	iounmap(p);
	return 0;
}

/* Read a block on the first online CPU of @cpus (in order); -ENODEV if none is online. */
static int read_on(struct block *b, const int *cpus, unsigned int ncpus)
{
	unsigned int i;
	long ret = -ENODEV;

	if (WARN_ON(b->n > MAXREG))
		return -EINVAL;
	cpus_read_lock();
	for (i = 0; i < ncpus; i++) {
		if ((unsigned int)cpus[i] < nr_cpu_ids && cpu_online(cpus[i])) {
			ret = work_on_cpu(cpus[i], read_block, b);
			break;
		}
	}
	cpus_read_unlock();
	return ret;
}

static const int cpu_a53[] = { 0, 1, 2, 3 };
static const int cpu_a57[] = { 4, 5 };

/* Log a block as "name off=val" pairs, a few per line. */
static void dump(const char *p, const char *name, const struct block *b)
{
	char line[256];
	unsigned int i, len = 0;

	for (i = 0; i < b->n; i++) {
		len += scnprintf(line + len, sizeof(line) - len, " %03x=%08x", b->off[i], b->val[i]);
		if ((i % 8) == 7 || i == b->n - 1) {
			pr_info(TAG "%s %s %pa (CPU %d):%s\n", p, name, &b->base, b->cpu, line);
			len = 0;
		}
	}
}

/* ---- QFPROM ---- */

static const u16 off_row22[] = { 0x0b0, 0x0b4 };
static const u16 off_corr[] = { 0x0b0, 0x0b4, 0x0d0, 0x0d4, 0x0d8, 0x0dc,
				0x458, 0x45c, 0x460, 0x464, 0x468, 0x46c };

static u64 row64(const struct block *b, unsigned int idx)
{
	return b->val[idx] | ((u64)b->val[idx + 1] << 32);
}

/* One open-loop fuse corner: ref + sign * steps * 10 mV (6-bit field, MSB = sign), up to 5 mV, clamped. */
static void fuse_corner(const char *rail, int corner, u64 row, int bit, int ref, int lo, int hi)
{
	unsigned int f = (row >> bit) & 0x3f;
	int steps = (f & 0x20) ? -(int)(f & 0x1f) : (int)(f & 0x1f);
	int mv = ref + steps * 10;
	int cl = clamp(mv, lo, hi);

	pr_info(TAG "fuse %s fuse corner %d: bits [%d:%d] = 0x%02x = %+d steps -> %d mV open loop (ref %d), %d mV within floor %d / ceiling %d\n",
		rail, corner, bit + 5, bit, f, steps, mv, ref, cl, lo, hi);
}

static int part_fuse(void)
{
	struct block raw = { .base = 0xfc4b8000, .off = off_row22, .n = ARRAY_SIZE(off_row22) };
	struct block cor = { .base = 0xfc4bc000, .off = off_corr, .n = ARRAY_SIZE(off_corr) };
	static const int ref[4] = { 900, 900, 1000, 1230 };
	static const int a0_floor[4] = { 640, 700, 800, 850 }, a1_floor[4] = { 640, 640, 745, 850 };
	static const int ceiling[4] = { 900, 900, 1000, 1180 };
	static const int a0_bit[4] = { 46, 46, 40, 52 }, a1_bit[4] = { 48, 48, 42, 54 };
	u64 r22, c22, r139, r140;
	int ret, i;

	ret = read_on(&raw, cpu_a53, ARRAY_SIZE(cpu_a53));
	if (ret)
		return ret;
	dump("fuse", "qfprom-raw", &raw);
	ret = read_on(&cor, cpu_a53, ARRAY_SIZE(cpu_a53));
	if (ret)
		return ret;
	dump("fuse", "qfprom-corrected", &cor);

	r22 = row64(&raw, 0);
	c22 = row64(&cor, 0);
	r139 = row64(&cor, 6);
	r140 = row64(&cor, 8);
	pr_info(TAG "fuse row 22 raw %016llx corrected %016llx%s: A53 speed bin %llu (bits 57:56), A57 speed bin %llu (bits 2:0)\n",
		r22, c22, r22 == c22 ? "" : " (DIFFERENT)", (r22 >> 56) & 3, r22 & 7);
	pr_info(TAG "fuse row 26-27 (TSENS calibration) %016llx %016llx, row 139 %016llx, row 140 %016llx, row 141 %016llx\n",
		row64(&cor, 2), row64(&cor, 4), r139, r140, row64(&cor, 10));
	for (i = 0; i < 4; i++)
		fuse_corner("apc0 (A53)", i + 1, r139, a0_bit[i], ref[i], a0_floor[i], ceiling[i]);
	for (i = 0; i < 4; i++)
		fuse_corner("apc1 (A57)", i + 1, r140, a1_bit[i], ref[i], a1_floor[i], ceiling[i]);
	pr_info(TAG "fuse note: open-loop values before the vendor's per-revision adjustments\n");
	return 0;
}

/* ---- cluster PLLs and muxes ---- */

/* GLB: L2_PWR_CTL_OVERRIDE 0x0c, L2_PWR_CTL 0x14, mux 0x54, RBCPR clock select 0x64 */
static const u16 off_glb[] = { 0x00c, 0x014, 0x054, 0x064 };
/* PLL0 then PLLA: MODE, L, ALPHA, USER_CTL, CONFIG_CTL, STATUS, TEST_CTL_LO, TEST_CTL_HI */
static const u16 off_pll[] = { 0x00, 0x04, 0x08, 0x10, 0x14, 0x1c, 0x20, 0x24,
			       0x40, 0x44, 0x48, 0x50, 0x54, 0x5c, 0x60, 0x64 };
enum { P_MODE, P_L, P_ALPHA, P_USER, P_CONFIG, P_STATUS, P_TLO, P_THI, P_N };

struct pllstate {
	u32 vco_khz, main_khz;
	bool running, main_on, early_on;
};

static void pll_decode(const char *p, const char *name, const u32 *r, struct pllstate *s)
{
	static const int divs[4] = { 1, 2, 0, 4 };	/* USER_CTL[9:8]: 0 = /1, 1 = /2, 3 = /4; 2 unknown */
	int div = divs[(r[P_USER] >> 8) & 3];

	s->vco_khz = (r[P_L] & 0xffff) * XO_KHZ;
	s->main_khz = div ? s->vco_khz / div : 0;
	/* MODE: OUTCTRL bit 0, BYPASSNL bit 1, RESET_N bit 2; lock bit 31 */
	s->running = (r[P_MODE] & 0x7) == 0x7 && (r[P_MODE] & BIT(31));
	s->main_on = r[P_USER] & BIT(0);
	s->early_on = r[P_USER] & BIT(3);
	pr_info(TAG "%s %s: MODE %08x (%s%s), L %u -> VCO %u kHz, USER_CTL %08x (main %s, early %s, post-div %s%d) -> main %u kHz, CONFIG %08x, STATUS %08x, TEST %08x %08x\n",
		p, name, r[P_MODE], (r[P_MODE] & 0x7) == 0x7 ? "on" : "off",
		(r[P_MODE] & BIT(31)) ? ", locked" : ", not locked", r[P_L] & 0xffff, s->vco_khz, r[P_USER],
		s->main_on ? "on" : "off", s->early_on ? "on" : "off", div ? "/" : "unknown ", div ? div : (int)((r[P_USER] >> 8) & 3),
		s->main_khz, r[P_CONFIG], r[P_STATUS], r[P_TLO], r[P_THI]);
}

static int part_cluster(const char *p, phys_addr_t glb, phys_addr_t pll, const int *cpus, unsigned int ncpus)
{
	struct block g = { .base = glb, .off = off_glb, .n = ARRAY_SIZE(off_glb) };
	struct block b = { .base = pll, .off = off_pll, .n = ARRAY_SIZE(off_pll) };
	struct pllstate p0, pa;
	u32 mux, lf, hf, khz = 0;
	const char *src;
	bool ok = true;
	int ret;

	ret = read_on(&g, cpus, ncpus);
	if (ret == -ENODEV) {
		pr_info(TAG "%s: no CPU of this cluster is online: nothing read\n", p);
		return 0;
	}
	if (ret)
		return ret;
	dump(p, "glb", &g);
	ret = read_on(&b, cpus, ncpus);
	if (ret)
		return ret;
	dump(p, "pll", &b);

	pll_decode(p, "pll0", &b.val[0], &p0);
	pll_decode(p, "plla", &b.val[P_N], &pa);

	mux = g.val[2];
	lf = (mux >> 1) & 3;
	hf = (mux >> 3) & 3;
	switch (hf) {
	case 0:
		switch (lf) {
		case 0: src = "LF: XO"; khz = XO_KHZ; break;
		case 1: src = "LF: PLLA main"; khz = pa.main_khz; ok = pa.running && pa.main_on; break;
		case 2: src = "LF: PLL0 main"; khz = p0.main_khz; ok = p0.running && p0.main_on; break;
		default: src = "LF: aux (GPLL0, taken as 600 MHz)"; khz = AUX_KHZ; break;
		}
		break;
	case 1: src = "HF: PLLA early (full VCO)"; khz = pa.vco_khz; ok = pa.running && pa.early_on; break;
	case 3: src = "HF: PLL0 early (full VCO)"; khz = p0.vco_khz; ok = p0.running && p0.early_on; break;
	default: src = "HF select 2 (not in the vendor driver)"; ok = false; break;
	}
	pr_info(TAG "%s: mux %08x (HF %u, LF %u) = %s -> %u kHz%s; L2_PWR_CTL %08x, override %08x, RBCPR clock select %08x\n",
		p, mux, hf, lf, src, khz, ok ? "" : " (SOURCE NOT RUNNING OR UNKNOWN)", g.val[1], g.val[0], g.val[3]);
	return 0;
}

/* ---- CCI PLL ---- */

/* alpha PLL: MODE, L, ALPHA, ALPHA_U, USER_CTL, USER_CTL_U, CONFIG_CTL, TEST_CTL, TEST_CTL_U, STATUS */
static const u16 off_cci[] = { 0x00, 0x04, 0x08, 0x0c, 0x10, 0x14, 0x18, 0x1c, 0x20, 0x24 };

static int part_cci(void)
{
	struct block b = { .base = 0xf9011000, .off = off_cci, .n = ARRAY_SIZE(off_cci) };
	u64 alpha, vco;
	u32 user;
	int ret;

	ret = read_on(&b, cpu_a53, ARRAY_SIZE(cpu_a53));
	if (ret)
		return ret;
	dump("cci", "pll", &b);
	user = b.val[4];
	alpha = ((u64)(b.val[3] & 0xff) << 32) | b.val[2];	/* 40-bit alpha */
	vco = (u64)(b.val[1] & 0xffff) * XO_KHZ;
	if (user & BIT(24))	/* alpha_en */
		vco += mul_u64_u64_shr(alpha, XO_KHZ, 40);
	pr_info(TAG "cci: MODE %08x (%s%s), L %u, alpha %010llx (%s) -> VCO %llu kHz; USER_CTL %08x (outputs 0x%x, post-div field %u, VCO select %u); the CCI's mux/divider is behind TrustZone (not read)\n",
		b.val[0], (b.val[0] & 0x7) == 0x7 ? "on" : "off", (b.val[0] & BIT(31)) ? ", locked" : ", not locked",
		b.val[1] & 0xffff, alpha, (user & BIT(24)) ? "used" : "not enabled", vco, user, user & 0xf,
		(user >> 8) & 0xf, (user >> 20) & 3);
	return 0;
}

/* ---- SAW2 ---- */

/* SECURE, ID, CFG, SPM_STS, AVS_STS, PMIC_STS, VCTL, AVS_CTL, AVS_LIMIT, AVS_DLY, AVS_HYSTERESIS, SPM_CTL,
 * SPM_DLY, PMIC_DATA_0..7, VERSION (RST 0x18 is left alone) */
static const u16 off_saw[] = { 0x000, 0x004, 0x008, 0x00c, 0x010, 0x014, 0x01c, 0x020, 0x024, 0x028, 0x02c,
			       0x030, 0x034, 0x040, 0x044, 0x048, 0x04c, 0x050, 0x054, 0x058, 0x05c, 0xfd0 };

static int part_saw(const char *p, phys_addr_t base, const int *cpus, unsigned int ncpus, const char *rail)
{
	struct block b = { .base = base, .off = off_saw, .n = ARRAY_SIZE(off_saw) };
	u32 vctl, sts;
	int ret;

	ret = read_on(&b, cpus, ncpus);
	if (ret == -ENODEV) {
		pr_info(TAG "%s: no CPU of this cluster is online: nothing read\n", p);
		return 0;
	}
	if (ret)
		return ret;
	dump(p, "saw", &b);
	vctl = b.val[6] & 0xff;
	sts = b.val[5] & 0xff;
	pr_info(TAG "%s: %s; VERSION %08x, ID %08x (PMIC arbiter %s), SPM_CTL %08x (SPM %s), AVS_CTL %08x (AVS %s)\n",
		p, rail, b.val[21], b.val[1], (b.val[1] & BIT(2)) ? "present" : "absent", b.val[11],
		(b.val[11] & BIT(0)) ? "on" : "off", b.val[7], (b.val[7] & BIT(27)) ? "on" : "off");
	pr_info(TAG "%s: VCTL %08x (vlevel 0x%02x = %u mV if FTS2 range 0, %u mV if FTS2.5 range 0), PMIC_STS %08x (vlevel 0x%02x), PMIC_DATA_0 %08x, PMIC_DATA_1 %08x\n",
		p, b.val[6], vctl, vctl * 5, 80 + vctl * 5, b.val[5], sts, b.val[13], b.val[14]);
	return 0;
}

/* ---- RBCPR ---- */

/* VERSION, TIMER_INTERVAL, LIMIT, TIMER_ADJUST, GCNT_TARGET(0-7), STEP_QUOT, CTL, SW_VLEVEL, RESULT_0, RESULT_1,
 * IRQ_EN(0), IRQ_STATUS (the ACK/NACK command and IRQ_CLEAR registers are left alone) */
static const u16 off_cpr[] = { 0x000, 0x044, 0x048, 0x04c, 0x060, 0x064, 0x068, 0x06c, 0x070, 0x074, 0x078,
			       0x07c, 0x080, 0x090, 0x094, 0x0a0, 0x0a4, 0x100, 0x114 };

static int part_cpr(const char *p, phys_addr_t base, const int *cpus, unsigned int ncpus)
{
	struct block b = { .base = base, .off = off_cpr, .n = ARRAY_SIZE(off_cpr) };
	u32 ctl;
	int ret;

	ret = read_on(&b, cpus, ncpus);
	if (ret == -ENODEV) {
		pr_info(TAG "%s: no CPU of this cluster is online: nothing read\n", p);
		return 0;
	}
	if (ret)
		return ret;
	dump(p, "rbcpr", &b);
	ctl = b.val[13];
	pr_info(TAG "%s: VERSION %08x, CTL %08x (loop %s, timer %s, bit 4 %u), SW_VLEVEL %08x, RESULT_0 %08x, IRQ_EN %08x, IRQ_STATUS %08x\n",
		p, b.val[0], ctl, (ctl & BIT(0)) ? "ON" : "off", (ctl & BIT(3)) ? "on" : "off", (ctl >> 4) & 1,
		b.val[14], b.val[15], b.val[17], b.val[18]);
	return 0;
}

static int __init cpuprobe_init(void)
{
	int ret;

	pr_info(TAG "%s start\n", part);
	if (!strcmp(part, "fuse"))
		ret = part_fuse();
	else if (!strcmp(part, "a53"))
		ret = part_cluster("a53", 0xf900d000, 0xf9015000, cpu_a53, ARRAY_SIZE(cpu_a53));
	else if (!strcmp(part, "a57"))
		ret = part_cluster("a57", 0xf900f000, 0xf9016000, cpu_a57, ARRAY_SIZE(cpu_a57));
	else if (!strcmp(part, "cci"))
		ret = part_cci();
	else if (!strcmp(part, "saw-cci"))
		ret = part_saw("saw-cci", 0xf9065000, cpu_a53, ARRAY_SIZE(cpu_a53), "system-cci SAW, PM8994 S8 (VDD_APC0: A53 + CCI)");
	else if (!strcmp(part, "saw-a57"))
		ret = part_saw("saw-a57", 0xf9013000, cpu_a57, ARRAY_SIZE(cpu_a57), "a57-l2 SAW, PM8994 S11 (VDD_APC1: A57)");
	else if (!strcmp(part, "cpr-a53"))
		ret = part_cpr("cpr-a53", 0xf9019000, cpu_a53, ARRAY_SIZE(cpu_a53));
	else if (!strcmp(part, "cpr-a57"))
		ret = part_cpr("cpr-a57", 0xf901a000, cpu_a57, ARRAY_SIZE(cpu_a57));
	else
		return pr_err(TAG "unknown part \"%s\"\n", part), -EINVAL;
	pr_info(TAG "%s done (%d)\n", part, ret);
	return ret;
}

static void __exit cpuprobe_exit(void)
{
}

module_init(cpuprobe_init);
module_exit(cpuprobe_exit);
MODULE_DESCRIPTION("Lumia 950 (MSM8992) read-only CPU clock and voltage probe");
MODULE_LICENSE("GPL");
