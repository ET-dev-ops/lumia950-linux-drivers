// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-wifi-pcie: hands the PCIe link that the WOA UEFI trained to Linux, the way Windows uses it (Lumia 950,
 * Wi-Fi step 2, "option A" in WIFI-DESIGN.md). Windows has no PCIe controller driver on this phone: it reaches
 * the QCA6174 through the UEFI's ECAM (DSDT MCFG: 0xff000000, buses 0-1) and legacy INTx (_PRT).
 *
 * At load, after read-only checks, this module adds one device-tree node at run time (an of_changeset under
 * /soc@0, not a DTB change), for Linux's built-in generic ECAM host driver:
 *
 *   pcie@ff000000 {
 *       compatible = "snps,dw-pcie-ecam"; device_type = "pci";
 *       reg = <0xff000000 0x200000>;  bus-range = <0 1>;  linux,pci-domain = <0>;
 *       #address-cells = <3>; #size-cells = <2>;
 *       ranges = <0x02000000 0 0xff200000  0xff200000  0 0x500000>;   (the DSDT's PCI0._CRS window)
 *       #interrupt-cells = <1>; interrupt-map-mask = <0 0 0 7>;
 *       interrupt-map = INTA-D -> GIC SPI 272-275 level high (intx=acpi, the DSDT's _PRT: GSI 304-307)
 *                    or GIC SPI 244, 245, 247, 248 (intx=apq, the APQ8084 binding at the same addresses);
 *   };
 *
 * With l16=1, once the host driver has bound, a second changeset adds "lumia-wlan-l16-supply" (the RPM's PM8994
 * L16, 2.7 V) to the node and the module votes L16 on, as Windows' PEP does for the card's D0 (L30, L16, DV1,
 * WLAN_EN; the UEFI leaves L16 off, the rest on; step 1 found it off). The property is added only after the bind:
 * in the first changeset fw_devlink would make the host driver wait for the regulator as a supplier. That is an RPM
 * request, not a PMIC register write; unloading the module drops the vote again. Any L16 failure only logs: the
 * take-over stands without it.
 *
 * No dma-coherent (the DSDT says _CCA 0) and no MSI. Linux then scans the root port (the DBI, bus 0 dev 0) and the
 * card (bus 1 dev 0, through the UEFI's iATU window), assigns the card's BAR from the window and binds the port
 * driver. ath10k_pci is not loaded here (lumia-wifi-test loads it). Unloading this module removes the node and with
 * it the host bridge and the card.
 *
 * The checks (all reads, see lumia-pcie0.h): the PCIe0 GDSC and clocks on and out of reset, the link up and the
 * data link active, the iATU window as the DSDT sets it (region 1, CFG0, 0xff100000 -> bus 1), the card answering
 * as a single-function QCA6174, no hot-plug-capable slot on the root port (pciehp could switch it off), no such
 * node yet, and the device tree as expected (/soc@0 a simple-bus with 1/1 cells, its interrupt parent the GIC).
 * The module writes no register itself; the PCI core's enumeration then programs the bus numbers, the BAR, the
 * bridge window and the command registers as it does on any PCI host.
 */
#include <linux/device.h>
#include <linux/errno.h>
#include <linux/io.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/moduleparam.h>
#include <linux/of.h>
#include <linux/of_irq.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regulator/consumer.h>
#include <linux/slab.h>
#include <linux/string.h>

#include "lumia-pcie0.h"

static char *intx = "acpi";
module_param(intx, charp, 0444);
MODULE_PARM_DESC(intx, "INTA-D lines: acpi (GIC SPI 272-275, the DSDT's _PRT) or apq (SPI 244, 245, 247, 248)");

static bool l16;
module_param(l16, bool, 0444);
MODULE_PARM_DESC(l16, "vote the RPM's PM8994 L16 (2.7 V) on after the take-over, as Windows does for Wi-Fi");

#define TAG "lumia-wifi-pcie: "

static const u32 spi_acpi[4] = { 272, 273, 274, 275 };
static const u32 spi_apq[4] = { 244, 245, 247, 248 };

static struct of_changeset *ocs;	/* allocated: leaked on purpose if a revert fails */
static struct device_node *pcie_np;
static struct of_changeset *ocs_l16;	/* the supply property (l16=1); leaked the same way */
static struct regulator *l16_reg;

/*
 * l16=1: add "lumia-wlan-l16-supply" to the node now that the host driver has bound, then vote L16 on through the
 * regulator framework (an RPM request). Failures only log.
 */
static void vote_l16(struct platform_device *pdev, struct device_node *np, u32 ph)
{
	struct regulator *r;
	int ret;

	ocs_l16 = kzalloc(sizeof(*ocs_l16), GFP_KERNEL);
	if (!ocs_l16)
		return;
	of_changeset_init(ocs_l16);
	ret = of_changeset_add_prop_u32_array(ocs_l16, np, "lumia-wlan-l16-supply", &ph, 1) ?:
	      of_changeset_apply(ocs_l16);
	if (ret) {
		pr_err(TAG "L16: adding the supply property: %d (not voted)\n", ret);
		of_changeset_destroy(ocs_l16);
		kfree(ocs_l16);
		ocs_l16 = NULL;
		return;
	}
	/* _optional: no dummy regulator if the lookup fails */
	r = regulator_get_optional(&pdev->dev, "lumia-wlan-l16");
	if (IS_ERR(r)) {
		pr_err(TAG "L16: regulator_get: %ld (not voted)\n", PTR_ERR(r));
		return;
	}
	ret = regulator_enable(r);
	if (ret) {
		pr_err(TAG "L16: regulator_enable: %d (not voted)\n", ret);
		regulator_put(r);
		return;
	}
	l16_reg = r;
	pr_info(TAG "L16 voted on: %d uV, enabled %d\n", regulator_get_voltage(r), regulator_is_enabled(r));
}

static int check_hardware(void)
{
	struct p0_gcc g;
	struct p0_link l;
	void __iomem *c;
	u32 id, hdr, sub;
	int ret;

	ret = p0_read_gcc(&g);
	if (ret)
		return ret;
	if (!p0_dbi_ok(&g)) {
		pr_err(TAG "PCIe0 not powered: gdsc %08x bcr %08x slv %08x mstr %08x ahb %08x aux %08x pipe %08x\n",
		       g.gdscr, g.bcr, g.slv, g.mstr, g.ahb, g.aux, g.pipe);
		return -ENODEV;
	}
	ret = p0_read_link(&l);
	if (ret)
		return ret;
	if (!p0_ep_ok(&l)) {
		pr_err(TAG "link not usable: elbi %08x lnk %08x busnr %08x iatu vp %08x ctrl1 %08x ctrl2 %08x base %08x limit %08x target %08x\n",
		       l.elbi_stts, l.lnk, l.busnr, l.atu_vp, l.atu_ctrl1, l.atu_ctrl2, l.atu_lbase, l.atu_limit,
		       l.atu_ltarget);
		return -ENODEV;
	}
	if (l.slot_hotplug) {
		pr_err(TAG "root port has a hot-plug-capable slot (pcie cap %08x sltcap %08x): not taken over\n",
		       l.pcie_cap, l.sltcap);
		return -ENODEV;
	}
	c = ioremap(P0_CFG, 0x1000);
	if (!c)
		return -ENOMEM;
	id = readl(c + 0x00);
	hdr = readl(c + 0x0c);
	sub = readl(c + 0x2c);
	iounmap(c);
	if (id != QCA6174_ID || (hdr & BIT(23))) {
		pr_err(TAG "card id %08x header %08x: not a single-function QCA6174\n", id, hdr);
		return -ENODEV;
	}
	pr_info(TAG "link up (lnksta %04x, ltssm %02x), card %08x subsystem %08x, window ok\n",
		l.lnk >> 16, l.debug0 & 0x3f, id, sub);
	return 0;
}

static int add_u32s(struct device_node *np, const char *name, const u32 *v, size_t n)
{
	return of_changeset_add_prop_u32_array(ocs, np, name, v, n);
}

static int __init wifipcie_init(void)
{
	struct device_node *soc, *gic, *np;
	struct platform_device *pdev;
	const u32 *spi;
	u32 soc_ac, soc_sc, gic_ic, gic_ac = 0, map[4 * 9], one, l16_ph = 0;
	int ret, i, k;

	if (!strcmp(intx, "acpi"))
		spi = spi_acpi;
	else if (!strcmp(intx, "apq"))
		spi = spi_apq;
	else
		return -EINVAL;

	np = of_find_compatible_node(NULL, NULL, "snps,dw-pcie-ecam");
	if (np) {
		of_node_put(np);
		pr_err(TAG "an ECAM host node already exists\n");
		return -EEXIST;
	}
	ret = check_hardware();
	if (ret)
		return ret;

	soc = of_find_node_by_path("/soc@0");
	if (!soc || !of_device_is_compatible(soc, "simple-bus") ||
	    of_property_read_u32(soc, "#address-cells", &soc_ac) || soc_ac != 1 ||
	    of_property_read_u32(soc, "#size-cells", &soc_sc) || soc_sc != 1) {
		pr_err(TAG "/soc@0 missing or not a simple-bus with 1/1 cells\n");
		of_node_put(soc);
		return -ENODEV;
	}
	gic = of_irq_find_parent(soc);
	if (!gic || !of_property_read_bool(gic, "interrupt-controller") ||
	    !(of_device_is_compatible(gic, "qcom,msm-qgic2") || of_device_is_compatible(gic, "arm,gic-400") ||
	      of_device_is_compatible(gic, "arm,cortex-a15-gic")) ||
	    of_property_read_u32(gic, "#interrupt-cells", &gic_ic) || gic_ic != 3 || !gic->phandle) {
		pr_err(TAG "the interrupt parent of /soc@0 is not a GICv2 with 3 cells\n");
		of_node_put(gic);
		of_node_put(soc);
		return -ENODEV;
	}
	of_property_read_u32(gic, "#address-cells", &gic_ac);
	if (gic_ac != 0) {
		pr_err(TAG "GIC #address-cells %u: not handled\n", gic_ac);
		of_node_put(gic);
		of_node_put(soc);
		return -ENODEV;
	}
	if (l16) {
		struct device_node *rpm = of_find_compatible_node(NULL, NULL, "qcom,rpm-pm8994-regulators");
		struct device_node *r = rpm ? of_get_child_by_name(rpm, "l16") : NULL;

		if (r)
			l16_ph = r->phandle;
		of_node_put(r);
		of_node_put(rpm);
		if (!l16_ph)
			pr_warn(TAG "l16=1 but no RPM pm8994 l16 node with a phandle: L16 not voted\n");
	}
	/* child unit address (3), pin (1), parent phandle (1), GIC_SPI n IRQ_TYPE_LEVEL_HIGH (3) */
	for (i = 0, k = 0; i < 4; i++) {
		map[k++] = 0; map[k++] = 0; map[k++] = 0;
		map[k++] = i + 1;
		map[k++] = gic->phandle;
		map[k++] = 0;
		map[k++] = spi[i];
		map[k++] = 4;
	}

	ocs = kzalloc(sizeof(*ocs), GFP_KERNEL);
	if (!ocs) {
		of_node_put(gic);
		of_node_put(soc);
		return -ENOMEM;
	}
	of_changeset_init(ocs);
	np = of_changeset_create_node(ocs, soc, "pcie@ff000000");
	if (!np) {
		ret = -ENOMEM;
		goto err_destroy;
	}
	{
		const u32 reg[] = { P0_DBI, 0x200000 };
		const u32 busr[] = { 0, 1 };
		const u32 ranges[] = { 0x02000000, 0, 0xff200000, 0xff200000, 0, 0x500000 };
		const u32 mask[] = { 0, 0, 0, 7 };
		const u32 three = 3, two = 2;

		one = 1;
		ret = of_changeset_add_prop_string(ocs, np, "compatible", "snps,dw-pcie-ecam") ?:
		      of_changeset_add_prop_string(ocs, np, "device_type", "pci") ?:
		      add_u32s(np, "reg", reg, ARRAY_SIZE(reg)) ?:
		      add_u32s(np, "bus-range", busr, ARRAY_SIZE(busr)) ?:
		      add_u32s(np, "linux,pci-domain", &busr[0], 1) ?:
		      add_u32s(np, "#address-cells", &three, 1) ?:
		      add_u32s(np, "#size-cells", &two, 1) ?:
		      add_u32s(np, "ranges", ranges, ARRAY_SIZE(ranges)) ?:
		      add_u32s(np, "#interrupt-cells", &one, 1) ?:
		      add_u32s(np, "interrupt-map-mask", mask, ARRAY_SIZE(mask)) ?:
		      add_u32s(np, "interrupt-map", map, k);
	}
	if (ret)
		goto err_destroy;
	pr_info(TAG "adding %pOF (INTA-D -> GIC SPI %u %u %u %u, %s)\n", soc, spi[0], spi[1], spi[2], spi[3], intx);
	ret = of_changeset_apply(ocs);
	if (ret) {
		pr_err(TAG "of_changeset_apply: %d\n", ret);
		goto err_destroy;
	}
	pcie_np = np;
	of_node_put(gic);
	of_node_put(soc);

	pdev = of_find_device_by_node(np);
	if (pdev) {
		pr_info(TAG "%s: %s\n", dev_name(&pdev->dev),
			pdev->dev.driver ? pdev->dev.driver->name : "no driver bound (yet)");
		if (l16_ph && pdev->dev.driver)
			vote_l16(pdev, np, l16_ph);
		else if (l16_ph)
			pr_info(TAG "L16 not voted: the host driver has not bound\n");
		platform_device_put(pdev);
	} else {
		pr_info(TAG "no platform device for the node%s\n", l16_ph ? ": L16 not voted" : "");
	}
	return 0;

err_destroy:
	of_changeset_destroy(ocs);
	kfree(ocs);
	of_node_put(np);
	of_node_put(gic);
	of_node_put(soc);
	return ret;
}

static void __exit wifipcie_exit(void)
{
	int ret;

	if (l16_reg) {
		regulator_disable(l16_reg);
		regulator_put(l16_reg);
		pr_info(TAG "L16 vote dropped\n");
	}
	if (ocs_l16) {
		ret = of_changeset_revert(ocs_l16);
		if (ret) {
			pr_err(TAG "of_changeset_revert (L16 property): %d (node left in place)\n", ret);
			return;
		}
		of_changeset_destroy(ocs_l16);
		kfree(ocs_l16);
	}
	ret = of_changeset_revert(ocs);

	if (ret) {
		/* The node stays: the changeset (allocated) and the node are left as they are. */
		pr_err(TAG "of_changeset_revert: %d (node left in place)\n", ret);
		return;
	}
	of_changeset_destroy(ocs);
	kfree(ocs);
	of_node_put(pcie_np);
	pr_info(TAG "node removed\n");
}

module_init(wifipcie_init);
module_exit(wifipcie_exit);
MODULE_DESCRIPTION("Lumia 950 (MSM8992): the UEFI-trained PCIe0 link to the QCA6174 as a generic ECAM host");
MODULE_LICENSE("GPL");
