// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-usbc-pinclk: the UC120 (Lattice iCE5LP-2K USB-C / PD PHY) answer test with SPI10 set up as Windows sets it.
 * USB plan, after the ACPI study (USBC-DESIGN.md "Power, clock and pins under Windows"): Windows' PEP muxes SPI10's
 * gpio53 (MOSI) and gpio54 (MISO) to function 2, where the kernel's msm8994 table (also used for the msm8992) has
 * blsp_spi10 on function 3, and it switches on PM8994's DIV_CLK_3 output whenever SPI10 is in D0.
 * lumia-usbc-probe loads it once on a usbcpinclk.flag boot, after lumia-usbc-spi bound the SPI controller without
 * DMA, and unloads it again. Everything it changes is put back before it returns.
 *
 *  1. Reads PM8994 DIV_CLK_1-3 (SPMI slave 0, 0x5b00 / 0x5c00 / 0x5d00): TYPE (+0x04), SUBTYPE (+0x05), DIV_CTL1
 *     (+0x43), EN_CTL (+0x46, bit 7 = on; the kernel's clk-spmi-pmic-div.c layout) through the PMIC's regmap.
 *  2. gpio53 and gpio54 to function 2 (only the function bits of their TLMM CFG registers change).
 *  3. Reads UC120 registers with MISO's pull as found, then with a pull-up (0xFF = MISO not driven).
 *  4. Only with clk_on=1, and only if DIV_CLK_3 is off and the three DIV_CLK peripherals look alike and are not a
 *     regulator, GPIO or MPP type: DIV_CLK_3 on (EN_CTL bit 7; the one PMIC write), 5 ms, reads again.
 *  5. Windows' D0 entry (register 4 = 0x06, 5 = 0x88, 0x0D = 0x02) and read-backs, as lumia-usbc-init does.
 *  6. Puts back: the three UC120 registers (value before the writes if its reads are real, else 0x00), MISO's pull,
 *     gpio53/54's function, DIV_CLK_3's EN_CTL as found. A result line.
 *
 * The UC120's SPI protocol (both Windows builds decoded): a write is [(reg << 3) | 1, data]; a read sends
 * [(reg << 3)] and clocks on, data from the third byte (the second is a turnaround byte). Reads go through
 * uc120_read, which refuses the FIFOs 0x10, 0x11 and the command register 0x00; writes go through uc120_write, to
 * the registers in write_regs[] only. TLMM CFG writes go through tlmm_cfg_set (gpio53/54 only, function and, on
 * gpio54, pull bits only); the PMIC write through clkdiv3_en_set (DIV_CLK_3's EN_CTL only, bit 7 only).
 */
#include <linux/bits.h>
#include <linux/delay.h>
#include <linux/device.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/spi/spi.h>

#define PFX "lumia-usbc-pinclk: "
#define TLMM_COMPAT "qcom,msm8992-pinctrl"
#define TLMM_BASE 0xfd510000
#define TLMM_CFG_PAGE 0x1000			/* GPIO_CFGn = 0x1000 + 0x10 * n */
#define TLMM_CFG(n) (0x10 * (n))		/* offset inside the mapped page */
#define TLMM_IN(n) (0x10 * (n) + 4)		/* GPIO_IN_OUTn: bit 0 = the pad's input level */
#define MOSI_LINE 53
#define MISO_LINE 54
#define FUNC_MASK 0x3cu				/* CFG bits 5:2 */
#define PULL_MASK 0x3u				/* CFG bits 1:0 */
#define PULL_UP 0x3u
#define WIN_FUNC 2				/* blsp_spi10 on gpio53-56 in Windows' PEP */
#define PM8994_GPIO_COMPAT "qcom,pm8994-gpio"
#define CLKDIV_BASE(n) (0x5b00 + 0x100 * ((n) - 1))
#define CLKDIV3_EN_CTL (CLKDIV_BASE(3) + 0x46)
#define CLKDIV_EN BIT(7)
#define SPI_PARENT "f9966000.spi"
#define UC120_NODE "/soc@0/spi@f9966000/ice5lp2k@0"
#define UC120_MAX_HZ 5000000			/* ACPI and the boot DT: 5 MHz */
#define UC120_CMD 0x00				/* command / TX length: writing it sends; never touched */
#define UC120_TX_FIFO 0x10
#define UC120_RX_FIFO 0x11			/* reading it pops data */

static bool clk_on;
module_param(clk_on, bool, 0444);
MODULE_PARM_DESC(clk_on, "switch PM8994 DIV_CLK_3 on for the test if it is off (a PMIC write; put back afterwards)");

static const struct {
	unsigned int line;
	const char *role;
	unsigned int spi_func;			/* blsp_spi10 per Windows; 0 = not an SPI10 pin */
} pins[] = {
	{ 53, "MOSI", 2 },
	{ 54, "MISO", 2 },
	{ 55, "CS0", 2 },
	{ 56, "CLK", 2 },
	{ 67, "blsp_spi10_cs1 (DT: gpio, unused)", 0 },
};

/* Registers read in every pass: Windows reads 1, 2, 5, 7; 4 and 0x0D to see whether they read back. */
static const u8 read_regs[] = { 0x01, 0x02, 0x04, 0x05, 0x07, 0x0d };
#define NREAD ARRAY_SIZE(read_regs)
/* The only registers ever written, and Windows' D0 entry values for them, in its order. */
static const u8 write_regs[] = { 0x04, 0x05, 0x0d };
static const u8 init_vals[] = { 0x06, 0x88, 0x02 };
/* PMIC peripheral types that must not be behind the DIV_CLK addresses: regulators, GPIO, MPP. */
static const unsigned int not_clk_types[] = { 0x03, 0x04, 0x05, 0x10, 0x11, 0x1b, 0x1c, 0x1f, 0x21, 0x22 };

static const char *const pulls[] = { "no pull", "pull down", "keeper", "pull up" };

static void __iomem *tlmm_cfg;			/* the mapped TLMM CFG page */
static u32 mosi_orig, miso_orig;		/* gpio53/54's CFG as found */
static struct regmap *pm8994;
static unsigned int clkdiv3_en_orig;

static int map_and_check_pins(void)
{
	struct device_node *np;
	struct resource res = {};
	unsigned int i;
	int ok = 1, ret;

	np = of_find_compatible_node(NULL, NULL, TLMM_COMPAT);
	if (!np) {
		pr_info(PFX "pins: no %s node\n", TLMM_COMPAT);
		return -ENODEV;
	}
	ret = of_address_to_resource(np, 0, &res);
	of_node_put(np);
	if (ret || res.start != TLMM_BASE || resource_size(&res) < TLMM_CFG_PAGE + 0x1000) {
		pr_info(PFX "pins: TLMM resource %pR (%d) is not the expected 0x%x region\n", &res, ret, TLMM_BASE);
		return -ENODEV;
	}
	tlmm_cfg = ioremap(res.start + TLMM_CFG_PAGE, 0x1000);
	if (!tlmm_cfg) {
		pr_info(PFX "pins: cannot map the TLMM CFG page\n");
		return -ENOMEM;
	}
	for (i = 0; i < ARRAY_SIZE(pins); i++) {
		u32 v = readl(tlmm_cfg + TLMM_CFG(pins[i].line));
		unsigned int func = (v >> 2) & 0xf;

		pr_info(PFX "pins as found: gpio%u (%s): CFG 0x%03x: function %u, %s, %u mA, output enable %s, input level %u\n",
			pins[i].line, pins[i].role, v, func, pulls[v & 3], (((v >> 6) & 7) + 1) * 2,
			v & BIT(9) ? "on" : "off", readl(tlmm_cfg + TLMM_IN(pins[i].line)) & 1);
		if (pins[i].line == MOSI_LINE)
			mosi_orig = v;
		else if (pins[i].line == MISO_LINE)
			miso_orig = v;
		else if (pins[i].spi_func && func != pins[i].spi_func)
			ok = 0;
	}
	/* 53/54: the DT's blsp_spi10 (kernel table: function 3) or already Windows' function 2. */
	for (i = 0; i < 2; i++) {
		unsigned int func = (((i ? miso_orig : mosi_orig)) >> 2) & 0xf;

		if (func != 3 && func != WIN_FUNC)
			ok = 0;
	}
	return ok;
}

/* gpio53/54's CFG only; only the function bits (and on gpio54 the pull bits) may differ from the value found, and
 * the function must be Windows' 2 unless the whole value is the one found. Returns 0 if the value reads back. */
static int tlmm_cfg_set(unsigned int line, u32 v)
{
	u32 orig = line == MOSI_LINE ? mosi_orig : miso_orig, back;

	if ((line != MOSI_LINE && line != MISO_LINE) || ((v ^ orig) & ~(FUNC_MASK | PULL_MASK)) ||
	    (line == MOSI_LINE && ((v ^ orig) & PULL_MASK)) || (v != orig && ((v >> 2) & 0xf) != WIN_FUNC)) {
		pr_info(PFX "gpio%u CFG 0x%03x refused (found 0x%03x)\n", line, v, orig);
		return -EINVAL;
	}
	writel(v, tlmm_cfg + TLMM_CFG(line));
	back = readl(tlmm_cfg + TLMM_CFG(line));
	pr_info(PFX "gpio%u CFG written 0x%03x (function %u, %s), reads back 0x%03x, input level %u\n", line, v,
		(v >> 2) & 0xf, pulls[v & 3], back, readl(tlmm_cfg + TLMM_IN(line)) & 1);
	return back == v ? 0 : -EIO;
}

static void log_miso_level(const char *when)
{
	pr_info(PFX "gpio54 (MISO) input level %s: %u\n", when, readl(tlmm_cfg + TLMM_IN(MISO_LINE)) & 1);
}

static void log_irq_lines(const char *when)
{
	static const unsigned int lines[] = { 95, 22 };
	struct device_node *np;
	struct gpio_device *gdev;
	struct gpio_chip *gc;
	unsigned int i;

	np = of_find_compatible_node(NULL, NULL, TLMM_COMPAT);
	if (!np)
		return;
	gdev = gpio_device_find_by_fwnode(of_fwnode_handle(np));
	of_node_put(np);
	if (!gdev) {
		pr_info(PFX "TLMM 95/22 %s: no gpio device: not read\n", when);
		return;
	}
	gc = gpio_device_get_chip(gdev);
	for (i = 0; gc && i < ARRAY_SIZE(lines); i++) {
		struct gpio_desc *desc;

		if (lines[i] >= gc->ngpio || !gpiochip_line_is_valid(gc, lines[i]))
			continue;
		desc = gpio_device_get_desc(gdev, lines[i]);
		if (!IS_ERR(desc))
			pr_info(PFX "TLMM %u %s: level %d%s\n", lines[i], when, gpiod_get_raw_value(desc),
				lines[i] == 95 ? " (UC120 interrupt, active low)" : "");
	}
	gpio_device_put(gdev);
}

/* PM8994's regmap (SPMI slave 0), through its GPIO block's device. Returns 0 and sets pm8994. */
static int find_pm8994(void)
{
	struct device_node *np, *parent;
	struct platform_device *pdev;
	u32 sid = ~0u;

	np = of_find_compatible_node(NULL, NULL, PM8994_GPIO_COMPAT);
	if (!np) {
		pr_info(PFX "pmic: no %s node\n", PM8994_GPIO_COMPAT);
		return -ENODEV;
	}
	parent = of_get_parent(np);
	if (!parent || of_property_read_u32_index(parent, "reg", 0, &sid) || sid != 0 ||
	    !of_device_is_compatible(parent, "qcom,pm8994")) {
		pr_info(PFX "pmic: the GPIO block's parent is not PM8994 on SPMI slave 0 (sid %u)\n", sid);
		of_node_put(parent);
		of_node_put(np);
		return -ENODEV;
	}
	of_node_put(parent);
	pdev = of_find_device_by_node(np);
	of_node_put(np);
	if (!pdev || !pdev->dev.driver || !pdev->dev.parent) {
		pr_info(PFX "pmic: the PM8994 GPIO device is missing or not bound\n");
		if (pdev)
			put_device(&pdev->dev);
		return -ENODEV;
	}
	pm8994 = dev_get_regmap(pdev->dev.parent, NULL);
	pr_info(PFX "pmic: PM8994 regmap of %s: %s\n", dev_name(pdev->dev.parent), pm8994 ? "found" : "missing");
	put_device(&pdev->dev);
	return pm8994 ? 0 : -ENODEV;
}

/* Read DIV_CLK_1-3. Returns 1 if DIV_CLK_3 may be switched (the three look alike, not a regulator/GPIO/MPP type,
 * EN_CTL has no bit but 7 set), 0 if not, < 0 on a read error. Sets clkdiv3_en_orig. */
static int read_clkdivs(void)
{
	unsigned int n, i, type[4] = { 0 }, sub[4] = { 0 }, div, en;
	int ret, ok = 1;

	for (n = 1; n <= 3; n++) {
		unsigned int b = CLKDIV_BASE(n);

		ret = regmap_read(pm8994, b + 0x04, &type[n]);
		ret = ret ?: regmap_read(pm8994, b + 0x05, &sub[n]);
		ret = ret ?: regmap_read(pm8994, b + 0x43, &div);
		ret = ret ?: regmap_read(pm8994, b + 0x46, &en);
		if (ret) {
			pr_info(PFX "PM8994 DIV_CLK_%u (0x%04x): read error %d\n", n, b, ret);
			return ret;
		}
		pr_info(PFX "PM8994 DIV_CLK_%u (0x%04x): TYPE 0x%02x SUBTYPE 0x%02x DIV_CTL1 0x%02x (divider index %u) EN_CTL 0x%02x (%s)\n",
			n, b, type[n], sub[n], div, div & 7, en, en & CLKDIV_EN ? "on" : "off");
		if (n == 3)
			clkdiv3_en_orig = en;
	}
	if (type[1] != type[3] || type[2] != type[3] || sub[1] != sub[3] || sub[2] != sub[3] || !type[3] ||
	    type[3] == 0xff)
		ok = 0;
	for (i = 0; i < ARRAY_SIZE(not_clk_types); i++)
		if (type[3] == not_clk_types[i])
			ok = 0;
	if (clkdiv3_en_orig & ~CLKDIV_EN)
		ok = 0;
	pr_info(PFX "DIV_CLK_3 %s be switched by this test\n", ok ? "may" : "may NOT (peripherals unlike, a non-clock type, or EN_CTL has other bits)");
	return ok;
}

/* DIV_CLK_3's EN_CTL only: the value found, or the value found with bit 7 set. */
static int clkdiv3_en_set(unsigned int v)
{
	unsigned int back = 0;
	int ret;

	if (v != clkdiv3_en_orig && v != (clkdiv3_en_orig | CLKDIV_EN)) {
		pr_info(PFX "DIV_CLK_3 EN_CTL 0x%02x refused (found 0x%02x)\n", v, clkdiv3_en_orig);
		return -EINVAL;
	}
	ret = regmap_write(pm8994, CLKDIV3_EN_CTL, v);
	if (!ret)
		ret = regmap_read(pm8994, CLKDIV3_EN_CTL, &back);
	pr_info(PFX "DIV_CLK_3 EN_CTL written 0x%02x, reads back 0x%02x, ret %d\n", v, back, ret);
	if (ret)
		return ret;
	return (back & CLKDIV_EN) == (v & CLKDIV_EN) ? 0 : -EIO;
}

/* Find the UC120's SPI device and check it. Returns it with a reference, or NULL. */
static struct spi_device *find_uc120(void)
{
	struct device_node *np;
	struct device *dev;
	struct spi_device *spi;

	np = of_find_node_by_path(UC120_NODE);
	if (!np) {
		pr_info(PFX "no %s node\n", UC120_NODE);
		return NULL;
	}
	dev = bus_find_device_by_of_node(&spi_bus_type, np);
	of_node_put(np);
	if (!dev) {
		pr_info(PFX "no SPI device for %s: the SPI controller is not bound (lumia-usbc-spi first)\n", UC120_NODE);
		return NULL;
	}
	spi = to_spi_device(dev);
	pr_info(PFX "SPI device %s: controller parent %s, driver %s, chip select %u, mode 0x%x, %u bits, max %u Hz\n",
		dev_name(dev), spi->controller->dev.parent ? dev_name(spi->controller->dev.parent) : "-",
		dev->driver ? dev->driver->name : "none", spi_get_chipselect(spi, 0), spi->mode, spi->bits_per_word,
		spi->max_speed_hz);
	if (!spi->controller->dev.parent || strcmp(dev_name(spi->controller->dev.parent), SPI_PARENT) ||
	    dev->driver || spi_get_chipselect(spi, 0) != 0 || (spi->mode & (SPI_CPOL | SPI_CPHA)) ||
	    spi->bits_per_word != 8 || !spi->max_speed_hz || spi->max_speed_hz > UC120_MAX_HZ) {
		pr_info(PFX "the SPI device is not as expected (controller %s, no driver, CS 0, mode 0, 8 bits, <= %u Hz)\n",
			SPI_PARENT, UC120_MAX_HZ);
		put_device(dev);
		return NULL;
	}
	return spi;
}

/* One register read: data in *val, the turnaround byte in *ta. */
static int uc120_read(struct spi_device *spi, u8 reg, u8 *val, u8 *ta)
{
	u8 cmd = reg << 3, rx[2] = { 0xa5, 0xa5 };
	int ret;

	if (reg > 0x1f || reg == UC120_CMD || reg == UC120_TX_FIFO || reg == UC120_RX_FIFO || (cmd & 1)) {
		pr_info(PFX "read of register 0x%02x refused\n", reg);
		return -EINVAL;
	}
	ret = spi_write_then_read(spi, &cmd, 1, rx, sizeof(rx));
	*ta = rx[0];
	*val = rx[1];
	return ret;
}

/* One register write, to write_regs[idx] only. */
static int uc120_write(struct spi_device *spi, unsigned int idx, u8 val)
{
	u8 tx[2], dummy;
	int ret;

	if (idx >= ARRAY_SIZE(write_regs)) {
		pr_info(PFX "write %u refused\n", idx);
		return -EINVAL;
	}
	tx[0] = (write_regs[idx] << 3) | 1;
	tx[1] = val;
	ret = spi_write_then_read(spi, tx, sizeof(tx), &dummy, 0);
	pr_info(PFX "write: register 0x%02x = 0x%02x (bytes 0x%02x 0x%02x), ret %d\n", write_regs[idx], val, tx[0],
		tx[1], ret);
	return ret;
}

/* One pass over read_regs[]. Returns the first error, 0 if all reads worked. */
static int read_pass(struct spi_device *spi, const char *name, u8 *val)
{
	unsigned int i;
	int bad = 0;

	for (i = 0; i < NREAD; i++) {
		u8 ta = 0;
		int ret = uc120_read(spi, read_regs[i], &val[i], &ta);

		pr_info(PFX "%s: register 0x%02x: value 0x%02x, turnaround byte 0x%02x, ret %d\n", name, read_regs[i],
			val[i], ta, ret);
		if (ret && !bad)
			bad = ret;
	}
	log_miso_level(name);
	return bad;
}

static unsigned int rd_index(u8 reg)
{
	unsigned int i;

	for (i = 0; i < NREAD; i++)
		if (read_regs[i] == reg)
			return i;
	return 0;
}

static bool all_ff(const u8 *v)
{
	unsigned int i;

	for (i = 0; i < NREAD; i++)
		if (v[i] != 0xff)
			return false;
	return true;
}

static void decode(const char *name, const u8 *val)
{
	static const char *const rp[] = { "none", "default USB", "1.5 A", "3.0 A" };
	u8 r1 = val[rd_index(0x01)], r2 = val[rd_index(0x02)], r5 = val[rd_index(0x05)], r7 = val[rd_index(0x07)];

	pr_info(PFX "%s decoded (USBC-DESIGN.md, interpretations): reg1 status code %u, length %u; reg2 interrupts: TX done %u, RX %u, CC event %u, Rp change %u; reg5 0x%02x (bit 7 %u, bit 6 VBUS %u, bit 5 %u, bit 2 %u, bit 0 %u); reg7 orientation %s, partner Rp %s\n",
		name, r1 >> 5, r1 & 0x1f, r2 & 1, (r2 >> 1) & 1, (r2 >> 2) & 0xf, r2 >> 6, r5, r5 >> 7, (r5 >> 6) & 1,
		(r5 >> 5) & 1, (r5 >> 2) & 1, r5 & 1, r7 & BIT(6) ? "CC2" : "CC1", rp[(r7 >> 4) & 3]);
}

static void hex6(char *buf, size_t len, const u8 *v)
{
	snprintf(buf, len, "%02x %02x %02x %02x %02x %02x", v[0], v[1], v[2], v[3], v[4], v[5]);
}

static const char *clk_desc(int clk_ok, bool switched)
{
	if (switched)
		return "switched on";
	if (clk_ok < 0)
		return "state unknown";
	return clkdiv3_en_orig & CLKDIV_EN ? "on as found" : "off";
}

static int __init usbc_pinclk_init(void)
{
	struct spi_device *spi;
	u8 found[NREAD] = { 0 }, f2[NREAD] = { 0 }, up[NREAD] = { 0 }, clk[NREAD] = { 0 }, after[NREAD] = { 0 };
	u8 later[NREAD] = { 0 }, rest[NREAD] = { 0 }, *pre;
	char s0[24], s1[24], s2[24], s3[24], s4[24], s5[24];
	bool driven, alive, clk_switched = false, pins_back = true, pull_back = true, clk_back = true;
	int pins_ok, clk_ok, err = 0, ret;
	unsigned int i;
	const char *why = NULL;

	BUILD_BUG_ON(NREAD != 6 || ARRAY_SIZE(write_regs) != ARRAY_SIZE(init_vals));
	pr_info(PFX "clk_on=%d\n", clk_on);
	pins_ok = map_and_check_pins();
	log_irq_lines("before");
	if (pins_ok != 1) {
		pr_info(PFX "done: result: SKIPPED (%s)\n", pins_ok < 0 ? "pins not read" :
			"gpio55/56 not on function 2, or gpio53/54 on neither function 3 (the DT's) nor 2 (Windows')");
		if (tlmm_cfg)
			iounmap(tlmm_cfg);
		return 0;
	}
	clk_ok = find_pm8994() ?: read_clkdivs();
	if (clk_ok < 0)
		pr_info(PFX "DIV_CLK_3 state unknown (%d): the test goes on without switching it\n", clk_ok);
	spi = find_uc120();
	if (!spi) {
		pr_info(PFX "done: result: SKIPPED (no usable SPI device)\n");
		iounmap(tlmm_cfg);
		return 0;
	}

	/* Pass 0: everything as found (the earlier tests' state). */
	ret = read_pass(spi, "as found", found);
	if (ret) {
		pr_info(PFX "done: result: ERROR %d (reads failed before anything was changed)\n", ret);
		goto out;
	}

	/* gpio53/54 to Windows' function 2. */
	ret = tlmm_cfg_set(MOSI_LINE, (mosi_orig & ~FUNC_MASK) | (WIN_FUNC << 2));
	ret = ret ?: tlmm_cfg_set(MISO_LINE, (miso_orig & ~FUNC_MASK) | (WIN_FUNC << 2));
	if (ret) {
		why = "the function 2 setting did not take";
		goto restore_pins;
	}
	udelay(50);
	err = read_pass(spi, "pins on function 2, pull as found", f2);
	if (err) {
		why = "reads with the pins on function 2 failed";
		goto restore_pins;
	}

	/* MISO pull-up: 0xFF = not driven. */
	ret = tlmm_cfg_set(MISO_LINE, (miso_orig & ~(FUNC_MASK | PULL_MASK)) | (WIN_FUNC << 2) | PULL_UP);
	if (ret) {
		why = "the MISO pull-up did not take";
		goto restore_pins;
	}
	udelay(50);
	err = read_pass(spi, "pins on function 2, MISO pull-up", up);
	if (err) {
		why = "reads with the pull-up failed";
		goto restore_pins;
	}
	pre = up;

	/* DIV_CLK_3 on, only if allowed, off, and the peripherals checked out. */
	if (clk_on && clk_ok == 1 && !(clkdiv3_en_orig & CLKDIV_EN)) {
		ret = clkdiv3_en_set(clkdiv3_en_orig | CLKDIV_EN);
		clk_switched = true;
		if (ret) {
			why = "DIV_CLK_3 did not switch on";
			goto restore_pins;
		}
		msleep(5);
		err = read_pass(spi, "DIV_CLK_3 on, pins on function 2, MISO pull-up", clk);
		if (err) {
			why = "reads with DIV_CLK_3 on failed";
			goto restore_pins;
		}
		pre = clk;
	} else {
		pr_info(PFX "DIV_CLK_3 not switched (clk_on %d, may switch %d, %s)\n", clk_on, clk_ok,
			clk_desc(clk_ok, false));
	}
	log_irq_lines("before the init writes");
	driven = !all_ff(pre);
	pr_info(PFX "reads with the pull-up: %s\n", driven ? "not all 0xFF: MISO is driven by the UC120" :
		"all 0xFF: MISO floats (the UC120 does not drive it)");
	decode("before the init writes", pre);

	/* Windows' D0 entry: registers 4, 5, 0x0D, in its order. */
	for (i = 0; i < ARRAY_SIZE(write_regs); i++) {
		ret = uc120_write(spi, i, init_vals[i]);
		if (ret && !err)
			err = ret;
	}
	ret = read_pass(spi, "after the init writes", after);
	if (ret && !err)
		err = ret;
	msleep(100);
	ret = read_pass(spi, "100 ms later", later);
	if (ret && !err)
		err = ret;
	log_irq_lines("after the init writes");
	decode("after the init writes", after);
	decode("100 ms later", later);
	alive = after[rd_index(0x05)] == 0x88;

	/* Undo: each written register back to its value before the writes if its reads are real, else 0x00. */
	for (i = 0; i < ARRAY_SIZE(write_regs); i++) {
		unsigned int r = rd_index(write_regs[i]);
		bool real = driven && after[r] == init_vals[i];
		u8 v = real ? pre[r] : 0x00;

		pr_info(PFX "restore register 0x%02x: %s -> 0x%02x\n", write_regs[i],
			real ? "reads back what was written: value before the writes" : "reads not real: 0x00", v);
		ret = uc120_write(spi, i, v);
		if (ret && !err)
			err = ret;
	}
	ret = read_pass(spi, "after the restore", rest);
	if (ret && !err)
		err = ret;

restore_pins:
	/* Put back DIV_CLK_3, MISO's pull and gpio53/54's function as found. */
	if (clk_switched)
		clk_back = !clkdiv3_en_set(clkdiv3_en_orig);
	pull_back = !tlmm_cfg_set(MISO_LINE, miso_orig);
	pins_back = !tlmm_cfg_set(MOSI_LINE, mosi_orig) && pull_back;
	log_irq_lines("after");
	if (why) {
		pr_info(PFX "done: result: ERROR (%s; nothing written to the UC120)%s%s\n", why,
			pins_back ? "" : "; PINS NOT PUT BACK", clk_back ? "" : "; DIV_CLK_3 NOT PUT BACK");
		goto out;
	}

	hex6(s0, sizeof(s0), found);
	hex6(s1, sizeof(s1), f2);
	hex6(s2, sizeof(s2), up);
	hex6(s3, sizeof(s3), clk_switched ? clk : up);
	hex6(s4, sizeof(s4), after);
	hex6(s5, sizeof(s5), rest);
	pr_info(PFX "summary (regs 01 02 04 05 07 0d): as found %s; pins f2 %s; pull-up %s; DIV_CLK_3 on %s%s; after init %s; after restore %s; DIV_CLK_3 found %s, switched on for the test %s; put back: pins %s, DIV_CLK_3 %s\n",
		s0, s1, s2, s3, clk_switched ? "" : " (not switched)", s4, s5,
		clk_ok < 0 ? "unknown" : clkdiv3_en_orig & CLKDIV_EN ? "on" : "off", clk_switched ? "yes" : "no",
		pins_back ? "yes" : "NO",
		clk_back ? "yes" : "NO");
	if (err)
		pr_info(PFX "done: result: ERROR %d (a transfer failed; see the lines above)%s%s\n", err,
			pins_back ? "" : "; PINS NOT PUT BACK", clk_back ? "" : "; DIV_CLK_3 NOT PUT BACK");
	else if (alive)
		pr_info(PFX "done: result: ALIVE: reg5 reads back 0x88 after the init writes (DIV_CLK_3 %s); reg7 0x%02x, 100 ms later 0x%02x%s%s\n",
			clk_desc(clk_ok, clk_switched),
			after[rd_index(0x07)], later[rd_index(0x07)], pins_back ? "" : "; PINS NOT PUT BACK",
			clk_back ? "" : "; DIV_CLK_3 NOT PUT BACK");
	else if (!driven)
		pr_info(PFX "done: result: NO ANSWER: MISO not driven (all 0xFF with the pull-up, DIV_CLK_3 %s), reg5 0x%02x after writing 0x88%s%s\n",
			clk_desc(clk_ok, clk_switched),
			after[rd_index(0x05)], pins_back ? "" : "; PINS NOT PUT BACK",
			clk_back ? "" : "; DIV_CLK_3 NOT PUT BACK");
	else
		pr_info(PFX "done: result: DRIVEN, NO READ-BACK: MISO is driven (DIV_CLK_3 %s) but reg5 reads 0x%02x after writing 0x88%s%s\n",
			clk_desc(clk_ok, clk_switched),
			after[rd_index(0x05)], pins_back ? "" : "; PINS NOT PUT BACK",
			clk_back ? "" : "; DIV_CLK_3 NOT PUT BACK");
out:
	put_device(&spi->dev);
	iounmap(tlmm_cfg);
	return 0;
}

static void __exit usbc_pinclk_exit(void)
{
}

module_init(usbc_pinclk_init);
module_exit(usbc_pinclk_exit);
MODULE_DESCRIPTION("Lumia 950: UC120 USB-C PHY answer test with SPI10's pins and DIV_CLK_3 as Windows sets them (all put back)");
MODULE_LICENSE("GPL");
