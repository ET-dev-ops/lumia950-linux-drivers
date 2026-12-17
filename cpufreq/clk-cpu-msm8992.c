// SPDX-License-Identifier: GPL-2.0-only
/*
 * clk-cpu-msm8992: CPU cluster clocks of the Qualcomm MSM8992 (Snapdragon 808, Lumia 950), the clock provider for
 * cpufreq-dt. CPU frequency scaling step 1: frequency only, at the rail voltages the UEFI left; step 2: the A57s'
 * levels at their nominal voltage, set by cpufreq-dt and the OPP core on PM8994 S11 (the A57 rail's controlling
 * phase) through the kernel's SPMI regulator driver.
 *
 * Hardware (vendor bullhead kernel clock-cpu-8994.c and clock-pll.c; this phone's boot state read by
 * lumia-cpuprobe on 2026-12-17):
 * - Each cluster has two identical integer PLLs, PLL0 at +0x00 and PLLA at +0x40 of 0xf9015000 (A53, CPU 0-3) and
 *   0xf9016000 (A57, CPU 4-5). Rate = L x 19.2 MHz (VCO 1209.6-1996.8 MHz). L and the post-divider may only change
 *   while the PLL is off. Lock is MODE bit 31.
 * - The cluster mux at GLB + 0x54 (GLB 0xf900d000 / 0xf900f000): LF select [2:1] = XO, PLLA main, PLL0 main, aux
 *   (GPLL0, 600 MHz); HF select [4:3] = LF, PLLA early, -, PLL0 early. The main output is the VCO divided by
 *   USER_CTL[9:8] (0 = /1, 1 = /2, 3 = /4); the early output is the VCO. 5 us after every mux write.
 * - The UEFI leaves both clusters on PLL0's main output (A53 1574.4 MHz / 2, A57 1536 MHz / 4) with PLLA off.
 *
 * A rate change programs the PLL the cluster is not running from (L, divider), enables it with the vendor
 * sequence, switches the mux to it only after the lock is confirmed twice, then turns the other PLL off
 * (ping-pong). A PLL that does not lock is turned off again and the cluster stays where it was (-ETIMEDOUT).
 *
 * Levels (no CPR loop runs, so the vendor's per-level voltage ceilings apply): A53 384, 600 (aux), 672, 787.2 MHz,
 * all covered by the A53 + CCI rail (PM8994 S8) at the 1000 mV the UEFI set, which nothing changes; A57 384 and
 * 633.6 MHz (ceiling 900 mV, the A57 rail's boot voltage) and 768, 864, 960 MHz (ceiling 1000 mV). Any other rate is
 * refused here, whatever the OPP table asks for. Interlock: an A57 level above 633.6 MHz is refused unless the
 * A57 rail ("vdd-apc1" in the DT) reads at least 1000 mV at that moment (the OPP core raises the voltage before
 * it changes the clock and lowers it after). PLLs with a VCO above 1593.6 MHz (864 and 960 MHz) need MX at the
 * NOMINAL corner: with "power-domains" (rpmpd MX, active only) the driver votes NOMINAL at probe and keeps it
 * (MX reads 1010 mV at boot, with CX, so NOMINAL is taken to be where it already is; a lower vote would replace
 * whatever vote the UEFI left for the CPU side); without it those levels are refused. The CCI is not touched (its
 * mux is behind TrustZone).
 *
 * No cpuidle power collapse runs on this phone (WFI only), so the vendor's idle handshakes are not needed. A
 * cluster's registers are only read or written while one of its CPUs is online (the A57 cluster may be powered
 * down when CPU 4 and 5 are both offline). Probe registers nothing unless both clusters are in a state this
 * driver knows (aux or a running PLL's main output on the LF mux at a listed rate, the vendor's CONFIG_CTL and
 * TEST_CTL_HI, no alpha). The aux input is GCC's GPLL0 (the vendor DT's "aux_clk", gpll0_ao): the driver keeps it
 * enabled through the clock framework ("aux" in the DT) and registers nothing unless it runs at 600 MHz, because
 * a glitch-free mux switched to an input that does not toggle would stop the cluster. The module cannot be
 * unloaded and the driver cannot be unbound: cpufreq holds the clocks.
 * /sys/kernel/debug/lumia-cpuclk shows the registers and counters.
 */
#include <linux/bitfield.h>
#include <linux/bits.h>
#include <linux/clk.h>
#include <linux/clk-provider.h>
#include <linux/cpumask.h>
#include <linux/debugfs.h>
#include <linux/delay.h>
#include <linux/io.h>
#include <linux/ktime.h>
#include <linux/minmax.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/pm_domain.h>
#include <linux/regulator/consumer.h>
#include <linux/seq_file.h>

#define XO_HZ		19200000UL
#define AUX_HZ		600000000UL
/* the highest PLL VCO the MX supply's LOW corner covers (vendor clock-cpu-8994.c) */
#define MX_LOW_VCO_MAX	1593600000UL
/* rpmpd performance state for MX NOMINAL (the DT's rpmpd_opp_nom, opp-level 4 = RPM corner "normal") */
#define MX_NOM		4

#define PLLA_OFFSET	0x40
#define PLL_MODE	0x00
#define PLL_L		0x04
#define PLL_ALPHA	0x08
#define PLL_USER	0x10
#define PLL_CONFIG	0x14
#define PLL_TEST_LO	0x20
#define PLL_TEST_HI	0x24

#define MODE_OUTCTRL	BIT(0)
#define MODE_BYPASSNL	BIT(1)
#define MODE_RESET_N	BIT(2)
#define MODE_TEST	BIT(3)
#define MODE_CTRL	GENMASK(3, 0)
#define MODE_RUN	(MODE_OUTCTRL | MODE_BYPASSNL | MODE_RESET_N)
#define MODE_APC_PDN	BIT(24)
#define MODE_LOCK	BIT(31)

#define USER_MAIN	BIT(0)
#define USER_EARLY	BIT(3)
#define USER_DIV	GENMASK(9, 8)

#define TEST_LO_DBG	GENMASK(7, 6)

#define CONFIG_8992	0x004d6968
#define TEST_HI_8992	0x00000001

#define GLB_MUX		0x54
#define MUX_LF		GENMASK(2, 1)
#define MUX_HF		GENMASK(4, 3)
/* the mux register's other bits as the UEFI leaves them (both clusters): kept, and required unchanged */
#define MUX_OTHER	0x80000000

/* The first four are the LF select values. */
enum src { SRC_XO, SRC_PLLA, SRC_PLL0, SRC_AUX, SRC_EARLY_PLLA, SRC_EARLY_PLL0, SRC_UNKNOWN };
static const char *const src_name[] = { "XO", "PLLA main", "PLL0 main", "aux", "PLLA early", "PLL0 early", "unknown" };

struct cpu_level {
	unsigned long rate;
	u8 l;		/* 0: aux */
	u8 div;		/* main output post-divider, 2 or 4 */
	int min_uv;	/* the cluster's rail must read at least this (0: what the boot voltage covers) */
};

/* Ascending. Vendor ceilings: A53 384 800 mV, 600 900 mV, 672 and 787.2 1000 mV; A57 384 and 633.6 900 mV, 768 to
 * 960 1000 mV. */
static const struct cpu_level a53_levels[] = {
	{ 384000000, 80, 4 },	/* 1536 MHz / 4 */
	{ 600000000, 0, 0 },	/* aux */
	{ 672000000, 70, 2 },	/* 1344 MHz / 2 */
	{ 787200000, 82, 2 },	/* 1574.4 MHz / 2, the UEFI's */
};

static const struct cpu_level a57_levels[] = {
	{ 384000000, 80, 4 },		/* 1536 MHz / 4, the UEFI's */
	{ 633600000, 66, 2 },		/* 1267.2 MHz / 2 */
	{ 768000000, 80, 2, 1000000 },	/* 1536 MHz / 2 */
	{ 864000000, 90, 2, 1000000 },	/* 1728 MHz / 2, MX NOMINAL */
	{ 960000000, 100, 2, 1000000 },	/* 1920 MHz / 2, MX NOMINAL */
};

struct cpu_cluster {
	struct clk_hw hw;
	struct device *dev;
	const char *name;
	void __iomem *glb;
	void __iomem *pll;
	const struct cpu_level *levels;
	unsigned int nlevels;
	unsigned int first_cpu, ncpus;
	unsigned long rate;	/* last rate read from or set in the hardware */
	struct regulator *supply;	/* the cluster's rail, read only (NULL: levels with min_uv refused) */
	unsigned int switches, lock_failures, transient_locks, max_lock_polls, max_start_us, refused;
	int last_error;
};

static bool mx_nom;	/* MX NOMINAL voted (levels with a VCO above MX_LOW_VCO_MAX allowed) */

#define to_cluster(_hw) container_of(_hw, struct cpu_cluster, hw)

/* set_rate and the debugfs dump; set_rate also runs under the clock framework's prepare lock */
static DEFINE_MUTEX(cpu_clk_lock);

static bool cluster_online(const struct cpu_cluster *c)
{
	unsigned int cpu;

	for (cpu = c->first_cpu; cpu < c->first_cpu + c->ncpus; cpu++)
		if (cpu_online(cpu))
			return true;
	return false;
}

static void __iomem *pll_regs(const struct cpu_cluster *c, enum src s)
{
	return c->pll + (s == SRC_PLLA || s == SRC_EARLY_PLLA ? PLLA_OFFSET : 0);
}

static bool pll_running(void __iomem *p)
{
	u32 mode = readl(p + PLL_MODE);

	return (mode & MODE_RUN) == MODE_RUN && (mode & MODE_LOCK);
}

static unsigned long pll_vco(void __iomem *p)
{
	return (readl(p + PLL_L) & 0xffff) * XO_HZ;
}

static unsigned int pll_div(void __iomem *p)
{
	static const u8 div[4] = { 1, 2, 0, 4 };

	return div[FIELD_GET(USER_DIV, readl(p + PLL_USER))];
}

static enum src mux_src(u32 mux)
{
	if ((mux & ~(MUX_LF | MUX_HF)) != MUX_OTHER)
		return SRC_UNKNOWN;
	switch (FIELD_GET(MUX_HF, mux)) {
	case 0:
		return FIELD_GET(MUX_LF, mux);
	case 1:
		return SRC_EARLY_PLLA;
	case 3:
		return SRC_EARLY_PLL0;
	default:
		return SRC_UNKNOWN;
	}
}

/* The cluster's rate as the hardware is set up now; 0 if its source is not running or not known. */
static unsigned long hw_rate(const struct cpu_cluster *c, enum src *srcp)
{
	enum src s = mux_src(readl(c->glb + GLB_MUX));
	void __iomem *p = pll_regs(c, s);
	unsigned int div;

	if (srcp)
		*srcp = s;
	switch (s) {
	case SRC_XO:
		return XO_HZ;
	case SRC_AUX:
		return AUX_HZ;
	case SRC_PLL0:
	case SRC_PLLA:
		div = pll_div(p);
		if (!pll_running(p) || !(readl(p + PLL_USER) & USER_MAIN) || !div)
			return 0;
		return pll_vco(p) / div;
	case SRC_EARLY_PLL0:
	case SRC_EARLY_PLLA:
		if (!pll_running(p) || !(readl(p + PLL_USER) & USER_EARLY))
			return 0;
		return pll_vco(p);
	default:
		return 0;
	}
}

static const struct cpu_level *find_level(const struct cpu_cluster *c, unsigned long rate)
{
	unsigned int i;

	for (i = 0; i < c->nlevels; i++)
		if (c->levels[i].rate == rate)
			return &c->levels[i];
	return NULL;
}

static void pll_off(const struct cpu_cluster *c, enum src s)
{
	void __iomem *p = pll_regs(c, s);

	writel(readl(p + PLL_MODE) & ~MODE_CTRL, p + PLL_MODE);
	readl(p + PLL_MODE);
}

/* The vendor enable sequence (clock-pll.c variable_rate_pll_clk_enable); the PLL is off on entry. */
static int pll_on(struct cpu_cluster *c, enum src s)
{
	void __iomem *p = pll_regs(c, s);
	u32 mode = readl(p + PLL_MODE) & ~MODE_CTRL;
	unsigned int i, transient = 0, us;
	ktime_t t0;

	/* test_ctl debug on, as the vendor driver does before every enable */
	mode |= MODE_TEST;
	writel(mode, p + PLL_MODE);
	writel(readl(p + PLL_TEST_LO) | TEST_LO_DBG, p + PLL_TEST_LO);
	readl(p + PLL_TEST_LO);
	/* bypass off, 10 us (5 us required), reset released */
	mode |= MODE_BYPASSNL;
	writel(mode, p + PLL_MODE);
	readl(p + PLL_MODE);
	udelay(10);
	mode |= MODE_RESET_N;
	writel(mode, p + PLL_MODE);
	readl(p + PLL_MODE);
	t0 = ktime_get();
	/* 200 us (5 us required): past the transient false lock these PLLs show about 16 us in */
	udelay(200);
	for (i = 0; i < 200; i++) {
		if (readl(p + PLL_MODE) & MODE_LOCK) {
			udelay(1);
			if (readl(p + PLL_MODE) & MODE_LOCK)
				break;
			transient++;
		}
		udelay(1);
	}
	us = ktime_us_delta(ktime_get(), t0);
	c->transient_locks += transient;
	c->max_lock_polls = max(c->max_lock_polls, i);
	c->max_start_us = max(c->max_start_us, us);
	if (!(readl(p + PLL_MODE) & MODE_LOCK)) {
		c->lock_failures++;
		c->last_error = -ETIMEDOUT;
		dev_err(c->dev, "%s: %s did not lock in %u us (L %u, USER_CTL %08x, MODE %08x): turned off, the cluster stays where it was\n",
			c->name, s == SRC_PLLA ? "PLLA" : "PLL0", us, readl(p + PLL_L), readl(p + PLL_USER),
			readl(p + PLL_MODE));
		pll_off(c, s);
		writel(readl(p + PLL_TEST_LO) & ~TEST_LO_DBG, p + PLL_TEST_LO);
		return -ETIMEDOUT;
	}
	mode |= MODE_OUTCTRL;
	writel(mode, p + PLL_MODE);
	readl(p + PLL_MODE);
	return 0;
}

static unsigned long cpu_clk_recalc_rate(struct clk_hw *hw, unsigned long parent_rate)
{
	struct cpu_cluster *c = to_cluster(hw);

	if (cluster_online(c))
		c->rate = hw_rate(c, NULL);
	return c->rate;
}

/* The highest listed rate not above the request (the lowest if all are above it). */
static int cpu_clk_determine_rate(struct clk_hw *hw, struct clk_rate_request *req)
{
	struct cpu_cluster *c = to_cluster(hw);
	unsigned long best = c->levels[0].rate;
	unsigned int i;

	for (i = 0; i < c->nlevels; i++)
		if (c->levels[i].rate <= req->rate)
			best = c->levels[i].rate;
	req->rate = best;
	return 0;
}

static int cpu_clk_set_rate(struct clk_hw *hw, unsigned long rate, unsigned long parent_rate)
{
	struct cpu_cluster *c = to_cluster(hw);
	const struct cpu_level *lv = find_level(c, rate);
	enum src old, new;
	void __iomem *p;
	u32 mux, user;
	int ret = 0;

	if (!lv)
		return -EINVAL;
	mutex_lock(&cpu_clk_lock);
	if (!cluster_online(c)) {
		ret = -EBUSY;
		goto out;
	}
	if (lv->l && (unsigned long)lv->l * XO_HZ > MX_LOW_VCO_MAX && !mx_nom) {
		dev_err(c->dev, "%s: %lu Hz needs MX NOMINAL, which is not voted (no power-domains): refused\n",
			c->name, rate);
		c->refused++;
		ret = -EPERM;
		goto out;
	}
	if (lv->min_uv) {
		int uv = c->supply ? regulator_get_voltage(c->supply) : -ENODEV;

		if (uv < lv->min_uv) {
			dev_err(c->dev, "%s: %lu Hz needs the rail at %d uV or more, it reads %d: refused\n",
				c->name, rate, lv->min_uv, uv);
			c->refused++;
			ret = -EPERM;
			goto out;
		}
	}
	mux = readl(c->glb + GLB_MUX);
	old = mux_src(mux);
	if (old > SRC_AUX) {
		dev_err(c->dev, "%s: mux %08x (%s) is not a state this driver sets up: not changed\n",
			c->name, mux, src_name[old]);
		ret = -EIO;
		goto out;
	}

	if (!lv->l) {
		new = SRC_AUX;
	} else {
		/* the PLL the cluster does not run from; from aux or XO, one that is off (PLL0 if both are) */
		if (old == SRC_PLL0)
			new = SRC_PLLA;
		else if (old == SRC_PLLA)
			new = SRC_PLL0;
		else
			new = pll_running(pll_regs(c, SRC_PLL0)) ? SRC_PLLA : SRC_PLL0;
		p = pll_regs(c, new);
		/* the vendor setup the UEFI left must still be there (it may not survive a cluster power-down) */
		if (readl(p + PLL_CONFIG) != CONFIG_8992 || readl(p + PLL_TEST_HI) != TEST_HI_8992 ||
		    readl(p + PLL_ALPHA)) {
			dev_err(c->dev, "%s: %s not set up as expected (CONFIG_CTL %08x TEST_CTL_HI %08x ALPHA %08x): not changed\n",
				c->name, new == SRC_PLLA ? "PLLA" : "PLL0", readl(p + PLL_CONFIG),
				readl(p + PLL_TEST_HI), readl(p + PLL_ALPHA));
			ret = -EIO;
			goto out;
		}
		pll_off(c, new);
		writel(lv->l, p + PLL_L);
		user = readl(p + PLL_USER) & ~USER_DIV;
		user |= FIELD_PREP(USER_DIV, lv->div == 4 ? 3 : 1) | USER_MAIN;
		writel(user, p + PLL_USER);
		ret = pll_on(c, new);
		if (ret)
			goto out;
	}

	mux = (mux & ~(MUX_LF | MUX_HF)) | FIELD_PREP(MUX_LF, new);
	writel(mux, c->glb + GLB_MUX);
	readl(c->glb + GLB_MUX);
	udelay(5);
	/* every PLL the cluster no longer runs from goes off */
	if (new != SRC_PLL0)
		pll_off(c, SRC_PLL0);
	if (new != SRC_PLLA)
		pll_off(c, SRC_PLLA);
	c->switches++;
	c->rate = lv->rate;
out:
	if (ret)
		c->last_error = ret;
	mutex_unlock(&cpu_clk_lock);
	return ret;
}

static const struct clk_ops cpu_clk_ops = {
	.recalc_rate = cpu_clk_recalc_rate,
	.determine_rate = cpu_clk_determine_rate,
	.set_rate = cpu_clk_set_rate,
};

static int cluster_check(struct cpu_cluster *c)
{
	unsigned long rate;
	enum src s;
	int i;

	if (!cluster_online(c))
		return dev_err_probe(c->dev, -EBUSY, "%s: no CPU of the cluster is online\n", c->name);
	for (i = 0; i < 2; i++) {
		void __iomem *p = c->pll + i * PLLA_OFFSET;
		u32 mode = readl(p + PLL_MODE), cfg = readl(p + PLL_CONFIG);
		u32 thi = readl(p + PLL_TEST_HI), alpha = readl(p + PLL_ALPHA);

		if (cfg != CONFIG_8992 || thi != TEST_HI_8992 || alpha || (mode & MODE_APC_PDN))
			return dev_err_probe(c->dev, -ENODEV,
					     "%s: %s not set up as expected (MODE %08x CONFIG_CTL %08x TEST_CTL_HI %08x ALPHA %08x): nothing registered\n",
					     c->name, i ? "PLLA" : "PLL0", mode, cfg, thi, alpha);
	}
	rate = hw_rate(c, &s);
	if (s == SRC_XO || s > SRC_AUX || !find_level(c, rate))
		return dev_err_probe(c->dev, -ENODEV,
				     "%s: runs from %s at %lu Hz (mux %08x), not a state this driver knows: nothing registered\n",
				     c->name, src_name[s], rate, readl(c->glb + GLB_MUX));
	c->rate = rate;
	dev_info(c->dev, "%s: %lu kHz from %s (mux %08x, PLL0 MODE %08x, PLLA MODE %08x)\n", c->name, rate / 1000,
		 src_name[s], readl(c->glb + GLB_MUX), readl(c->pll + PLL_MODE), readl(c->pll + PLLA_OFFSET + PLL_MODE));
	return 0;
}

static int state_show(struct seq_file *sf, void *unused)
{
	struct cpu_cluster *cl = sf->private;
	unsigned long rate;
	enum src s;
	int i;

	mutex_lock(&cpu_clk_lock);
	for (i = 0; i < 2; i++) {
		struct cpu_cluster *c = &cl[i];
		void __iomem *p0 = c->pll, *pa = c->pll + PLLA_OFFSET;

		if (!cluster_online(c)) {
			seq_printf(sf, "%s: no CPU online, registers not read; last rate %lu kHz;", c->name, c->rate / 1000);
		} else {
			rate = hw_rate(c, &s);
			seq_printf(sf, "%s: %lu kHz from %s (mux %08x); PLL0 MODE %08x L %u USER %08x TEST_LO %08x; PLLA MODE %08x L %u USER %08x TEST_LO %08x;",
				   c->name, rate / 1000, src_name[s], readl(c->glb + GLB_MUX),
				   readl(p0 + PLL_MODE), readl(p0 + PLL_L), readl(p0 + PLL_USER), readl(p0 + PLL_TEST_LO),
				   readl(pa + PLL_MODE), readl(pa + PLL_L), readl(pa + PLL_USER), readl(pa + PLL_TEST_LO));
		}
		/* lock polls: 1 us polls after the 200 us wait (0: locked at the first look); the start time is wall
		 * time from reset release to lock and includes any preemption */
		seq_printf(sf, " switches %u, lock failures %u, transient locks %u, most lock polls %u, longest PLL start %u us, refused %u, last error %d",
			   c->switches, c->lock_failures, c->transient_locks, c->max_lock_polls, c->max_start_us,
			   c->refused, c->last_error);
		if (c->supply)
			seq_printf(sf, "; rail %d uV", regulator_get_voltage(c->supply));
		seq_puts(sf, "\n");
	}
	seq_printf(sf, "MX: %s\n", mx_nom ? "NOMINAL voted" : "no vote (levels with a VCO above 1593.6 MHz refused)");
	mutex_unlock(&cpu_clk_lock);
	return 0;
}
DEFINE_SHOW_ATTRIBUTE(state);

static void remove_debugfs(void *dentry)
{
	debugfs_remove(dentry);
}

static int cpu_clk_probe(struct platform_device *pdev)
{
	static const char *const reg_names[4] = { "c0-pll", "c1-pll", "c0-glb", "c1-glb" };
	struct device *dev = &pdev->dev;
	struct clk_hw_onecell_data *data;
	struct cpu_cluster *cl;
	unsigned long aux_rate;
	struct clk *aux;
	void __iomem *regs[4];
	struct dentry *d;
	int i, ret;

	for (i = 0; i < 4; i++) {
		struct resource *res = platform_get_resource_byname(pdev, IORESOURCE_MEM, reg_names[i]);

		if (!res)
			return dev_err_probe(dev, -EINVAL, "no \"%s\" register range\n", reg_names[i]);
		/* devm_ioremap, not devm_ioremap_resource: c0-glb lies inside the apcs mailbox's range */
		regs[i] = devm_ioremap(dev, res->start, resource_size(res));
		if (!regs[i])
			return -ENOMEM;
	}

	aux = devm_clk_get_enabled(dev, "aux");
	if (IS_ERR(aux))
		return dev_err_probe(dev, PTR_ERR(aux), "no aux clock (GCC GPLL0)\n");
	aux_rate = clk_get_rate(aux);
	if (aux_rate != AUX_HZ)
		return dev_err_probe(dev, -ENODEV, "aux clock (GCC GPLL0) at %lu Hz, not %lu: nothing registered\n",
				     aux_rate, AUX_HZ);

	cl = devm_kcalloc(dev, 2, sizeof(*cl), GFP_KERNEL);
	data = devm_kzalloc(dev, struct_size(data, hws, 2), GFP_KERNEL);
	if (!cl || !data)
		return -ENOMEM;
	data->num = 2;
	cl[0] = (struct cpu_cluster){ .dev = dev, .name = "a53", .pll = regs[0], .glb = regs[2],
				      .levels = a53_levels, .nlevels = ARRAY_SIZE(a53_levels),
				      .first_cpu = 0, .ncpus = 4 };
	cl[1] = (struct cpu_cluster){ .dev = dev, .name = "a57", .pll = regs[1], .glb = regs[3],
				      .levels = a57_levels, .nlevels = ARRAY_SIZE(a57_levels),
				      .first_cpu = 4, .ncpus = 2 };

	for (i = 0; i < 2; i++) {
		ret = cluster_check(&cl[i]);
		if (ret)
			return ret;
	}
	/* the A57 rail, only read here (cpufreq-dt and the OPP core set it); none: A57 above 633.6 MHz refused */
	cl[1].supply = devm_regulator_get_optional(dev, "vdd-apc1");
	if (IS_ERR(cl[1].supply)) {
		ret = PTR_ERR(cl[1].supply);
		cl[1].supply = NULL;
		if (ret != -ENODEV)
			return dev_err_probe(dev, ret, "getting the A57 rail (vdd-apc1)\n");
	}
	/* MX: the last step before registering, so a failed probe never leaves a vote behind */
	if (of_property_present(dev->of_node, "power-domains")) {
		ret = dev_pm_genpd_set_performance_state(dev, MX_NOM);
		if (ret)
			return dev_err_probe(dev, ret, "voting MX NOMINAL: nothing registered\n");
		mx_nom = true;
	}
	for (i = 0; i < 2; i++) {
		struct clk_init_data init = {
			.name = i ? "a57_cluster_clk" : "a53_cluster_clk",
			.ops = &cpu_clk_ops,
			.flags = CLK_GET_RATE_NOCACHE,
		};

		cl[i].hw.init = &init;
		ret = devm_clk_hw_register(dev, &cl[i].hw);
		if (ret)
			return dev_err_probe(dev, ret, "registering %s\n", init.name);
		data->hws[i] = &cl[i].hw;
	}
	ret = devm_of_clk_add_hw_provider(dev, of_clk_hw_onecell_get, data);
	if (ret)
		return dev_err_probe(dev, ret, "adding the clock provider\n");

	d = debugfs_create_file("lumia-cpuclk", 0444, NULL, cl, &state_fops);
	ret = devm_add_action_or_reset(dev, remove_debugfs, d);
	if (ret)
		return ret;
	dev_info(dev, "CPU cluster clocks registered (aux %lu kHz; A53 384/600/672/787.2 MHz; A57 384/633.6 MHz, 768 MHz with the rail at 1000 mV (%s), 864/960 MHz also with MX NOMINAL (%s))\n",
		 aux_rate / 1000, cl[1].supply ? "rail found" : "no rail: refused",
		 mx_nom ? "voted" : "no power-domains: refused");
	return 0;
}

static const struct of_device_id cpu_clk_match[] = {
	{ .compatible = "lumia,msm8992-cpu-clock" },
	{ }
};
MODULE_DEVICE_TABLE(of, cpu_clk_match);

static struct platform_driver cpu_clk_driver = {
	.probe = cpu_clk_probe,
	.driver = {
		.name = "lumia-msm8992-cpu-clk",
		.of_match_table = cpu_clk_match,
		.suppress_bind_attrs = true,
	},
};

/* No module_exit: cpufreq-dt holds the clocks once it has bound, so the module stays. */
static int __init cpu_clk_init(void)
{
	return platform_driver_register(&cpu_clk_driver);
}
module_init(cpu_clk_init);

MODULE_DESCRIPTION("Lumia 950 (MSM8992) CPU cluster clocks");
MODULE_LICENSE("GPL");
