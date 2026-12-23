// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-usbcprobe: read-only probe of the Lumia 950's USB-C parts (USB plan step 3). lumia-usbc-probe loads it once
 * per part (module parameter "part") and unloads it again, saving the log in between, so a read that hangs the
 * phone still leaves everything read before it on disk.
 *
 * The question: has the UC120 (the USB-C / PD controller, a Lattice iCE40 "ice5lp2k" FPGA on BLSP2 SPI 4) been
 * configured before Linux runs? The boot DT names its CDONE line TLMM 95 and its reset PMI8994 GPIO 4 (active low);
 * Windows' driver (ice5lp_2k.sys, ACPI MSHW1006) takes TLMM 95 and TLMM 22 as its interrupts. PMI8994 GPIO 5 is the
 * port's VBUS control, 7 the HDDP (DisplayPort bridge) line, 8-10 the HD3SS460 mux's POL / AMSEL / EN.
 *
 * Nothing is written to the hardware, and no GPIO is requested (requesting a TLMM line would set its mux):
 *   pmic  PMI8994 GPIO 1-10 (SPMI slave 2, 0xc000 + 0x100 * (n - 1)) through the PMIC's regmap: TYPE 0x04,
 *         SUBTYPE 0x05, RT_STS 0x10, MODE_CTL 0x40, DIG_VIN_CTL 0x41, DIG_PULL_CTL 0x42, DIG_IN_CTL 0x43,
 *         DIG_OUT_CTL 0x45, EN_CTL 0x46. The kernel's pinctrl-spmi-gpio driver reads the same registers of the same
 *         ten peripherals on every boot (it registered all ten after reading their TYPE), so every one exists.
 *   tlmm  TLMM lines 95 and 22 through the bound pinctrl-msm driver's gpio_chip, on unrequested descriptors:
 *         gpiod_get_direction() = one read of the line's CTL register (OE bit), gpiod_get_raw_value() = one read of
 *         its IO register (input bit), five times 20 ms apart. Both lines are Windows' (HLOS) interrupt lines, so
 *         they are not TrustZone-protected; the boot DT declares no reserved TLMM ranges.
 */
#include <linux/delay.h>
#include <linux/device.h>
#include <linux/gpio/consumer.h>
#include <linux/gpio/driver.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/string.h>

static char *part = "";
module_param(part, charp, 0444);
MODULE_PARM_DESC(part, "pmic or tlmm");

#define PFX "lumia-usbcprobe: "

static const char *const pmi_role[11] = {
	[4] = "UC120 reset (active low)",
	[5] = "VBUS (5 V out)",
	[7] = "HDDP",
	[8] = "HD3SS460 POL",
	[9] = "HD3SS460 AMSEL",
	[10] = "HD3SS460 EN",
};

static const char *const pmi_mode[8] = { "in", "out", "in+out", "analog", "mode4", "mode5", "mode6", "mode7" };
static const char *const pmi_pull[8] = { "up 30uA", "up 1.5uA", "up 31.5uA", "up 1.5+30uA", "down 10uA",
					  "none", "pull6", "pull7" };
static const char *const pmi_buf[4] = { "cmos", "open-drain nmos", "open-drain pmos", "buf3" };

static int rd(struct regmap *map, unsigned int reg, unsigned int *v)
{
	int ret = regmap_read(map, reg, v);

	if (ret)
		pr_info(PFX "  read 0x%05x failed: %d\n", reg, ret);
	return ret;
}

static int probe_pmic(void)
{
	struct device_node *np;
	struct platform_device *pdev;
	struct regmap *map;
	unsigned int n;

	np = of_find_compatible_node(NULL, NULL, "qcom,pmi8994-gpio");
	if (!np) {
		pr_info(PFX "pmic: no qcom,pmi8994-gpio node\n");
		return -ENODEV;
	}
	pdev = of_find_device_by_node(np);
	of_node_put(np);
	if (!pdev) {
		pr_info(PFX "pmic: no device for the PMI8994 GPIO node\n");
		return -ENODEV;
	}
	if (!pdev->dev.driver || !pdev->dev.parent) {
		pr_info(PFX "pmic: %s not bound to its driver: nothing read\n", dev_name(&pdev->dev));
		put_device(&pdev->dev);
		return -ENODEV;
	}
	map = dev_get_regmap(pdev->dev.parent, NULL);
	if (!map) {
		pr_info(PFX "pmic: no regmap on %s\n", dev_name(pdev->dev.parent));
		put_device(&pdev->dev);
		return -ENODEV;
	}
	pr_info(PFX "pmic: %s (driver %s), regmap of %s\n", dev_name(&pdev->dev), pdev->dev.driver->name,
		dev_name(pdev->dev.parent));

	for (n = 1; n <= 10; n++) {
		unsigned int base = 0xc000 + 0x100 * (n - 1);
		unsigned int type, sub, rt, mode, vin, pull, din, dout, en;

		if (rd(map, base + 0x04, &type) || rd(map, base + 0x05, &sub))
			continue;
		if (type != 0x10) {
			pr_info(PFX "  gpio%-2u 0x%04x: TYPE 0x%02x SUBTYPE 0x%02x: not a GPIO, nothing more read\n",
				n, base, type, sub);
			continue;
		}
		if (rd(map, base + 0x10, &rt) || rd(map, base + 0x40, &mode) || rd(map, base + 0x41, &vin) ||
		    rd(map, base + 0x42, &pull) || rd(map, base + 0x43, &din) || rd(map, base + 0x45, &dout) ||
		    rd(map, base + 0x46, &en))
			continue;
		pr_info(PFX "  gpio%-2u 0x%04x: TYPE %02x SUB %02x RT_STS %02x MODE %02x VIN %02x PULL %02x DIG_IN %02x DIG_OUT %02x EN %02x%s%s\n",
			n, base, type, sub, rt, mode, vin, pull, din, dout, en,
			pmi_role[n] ? "  " : "", pmi_role[n] ? pmi_role[n] : "");
		pr_info(PFX "          %s, %s, function %u, out value %u, input now %u, vin %u, pull %s, %s strength %u\n",
			en & 0x80 ? "enabled" : "DISABLED", pmi_mode[(mode >> 4) & 7], (mode >> 1) & 7, mode & 1,
			rt & 1, vin & 7, pmi_pull[pull & 7], pmi_buf[(dout >> 4) & 3], dout & 3);
	}
	put_device(&pdev->dev);
	return 0;
}

static void tlmm_line(struct gpio_device *gdev, struct gpio_chip *gc, unsigned int line, const char *role)
{
	struct gpio_desc *desc;
	int dir, v[5], i;

	if (line >= gc->ngpio || !gpiochip_line_is_valid(gc, line)) {
		pr_info(PFX "  gpio%u (%s): not a valid line on this chip: not read\n", line, role);
		return;
	}
	desc = gpio_device_get_desc(gdev, line);
	if (IS_ERR(desc)) {
		pr_info(PFX "  gpio%u (%s): no descriptor: %ld\n", line, role, PTR_ERR(desc));
		return;
	}
	dir = gpiod_get_direction(desc);
	for (i = 0; i < 5; i++) {
		if (i)
			msleep(20);
		v[i] = gpiod_get_raw_value(desc);
	}
	pr_info(PFX "  gpio%u (%s): direction %s, level %d %d %d %d %d (20 ms apart)\n", line, role,
		dir == GPIO_LINE_DIRECTION_OUT ? "out" : dir == GPIO_LINE_DIRECTION_IN ? "in" : "?",
		v[0], v[1], v[2], v[3], v[4]);
}

static int probe_tlmm(void)
{
	struct device_node *np;
	struct gpio_device *gdev;
	struct gpio_chip *gc;

	np = of_find_compatible_node(NULL, NULL, "qcom,msm8992-pinctrl");
	if (!np) {
		pr_info(PFX "tlmm: no qcom,msm8992-pinctrl node\n");
		return -ENODEV;
	}
	gdev = gpio_device_find_by_fwnode(of_fwnode_handle(np));
	of_node_put(np);
	if (!gdev) {
		pr_info(PFX "tlmm: no gpio device for the TLMM (pinctrl driver not bound?): nothing read\n");
		return -ENODEV;
	}
	gc = gpio_device_get_chip(gdev);
	if (!gc) {
		pr_info(PFX "tlmm: gpio device has no chip\n");
		gpio_device_put(gdev);
		return -ENODEV;
	}
	pr_info(PFX "tlmm: %s, %u lines\n", gc->label, gc->ngpio);
	tlmm_line(gdev, gc, 95, "UC120 CDONE per the boot DT; Windows: UC120 interrupt");
	tlmm_line(gdev, gc, 22, "Windows: UC120 interrupt, shared");
	gpio_device_put(gdev);
	return 0;
}

static int __init usbcprobe_init(void)
{
	int ret;

	if (!strcmp(part, "pmic"))
		ret = probe_pmic();
	else if (!strcmp(part, "tlmm"))
		ret = probe_tlmm();
	else {
		pr_info(PFX "unknown part \"%s\" (pmic or tlmm): nothing read\n", part);
		return -EINVAL;
	}
	pr_info(PFX "part %s done (%d)\n", part, ret);
	return 0;
}

static void __exit usbcprobe_exit(void)
{
}

module_init(usbcprobe_init);
module_exit(usbcprobe_exit);
MODULE_DESCRIPTION("Lumia 950 read-only USB-C (UC120, PMI8994 GPIO) probe");
MODULE_LICENSE("GPL");
