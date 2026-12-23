// SPDX-License-Identifier: GPL-2.0-only
/*
 * lumia-pcieprobe: read-only probe of the MSM8992 PCIe0 controller and the QCA6174 Wi-Fi chip behind it (Lumia 950,
 * Wi-Fi step 1 in WIFI-DESIGN.md). It answers one question: is the link the WOA UEFI trained still up when Linux
 * runs, and does the chip answer through the UEFI's config window?
 *
 * lumia-pcie-probe loads it once per part (module parameter "part") and unloads it again, saving the log in between,
 * so a read that hangs the phone still leaves everything read before it on disk.
 *
 * Nothing is written to the hardware: every access is a readl() of an ioremap() mapping (see lumia-pcie0.h). Each
 * part reads the GCC state first and reads its block only if that block's power domain and clocks are on and it is
 * out of reset; otherwise it logs why it skipped.
 *
 * Parts:
 *   gcc   GCC: PCIe0 block reset, GDSC, the five branch clocks, the PIPE and AUX clock generators, 0x1b14, the PHY
 *         reset and the PHY LDO.
 *   tlmm  TLMM GPIO 1, 35 (PERST#), 36 (CLKREQ#), 37 (WAKE#), 50, 112, 113 (WLAN_EN): config and in/out levels.
 *   parf  the PARF registers the DSDT names (0xfc520000), and DEVICE_TYPE (+0x1000).
 *   phy   the PHY's COM block (0x000-0x168) and PCS block (0x600-0x74c), as the DSDT names them.
 *   dbi   the root port: config space 0x000-0x1ff, port logic 0x700-0x72c, 0x80c, 0x8bc, the iATU registers as the
 *         UEFI left the viewport, and the ELBI.
 *   ep    the card's config space 0x000-0x1ff through the UEFI's window at 0xff100000 (only if the link is up and
 *         the window is as the DSDT sets it).
 */
#include <linux/errno.h>
#include <linux/io.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/moduleparam.h>
#include <linux/string.h>

#include "lumia-pcie0.h"

static char *part = "";
module_param(part, charp, 0444);
MODULE_PARM_DESC(part, "gcc, tlmm, parf, phy, dbi or ep");

#define TAG "lumia-pcieprobe: "

static const u16 parf_regs[] = {	/* the DSDT's CP06 fields */
	0x000, 0x004, 0x008, 0x010, 0x014, 0x018, 0x01c, 0x020, 0x024, 0x028, 0x030, 0x034, 0x038, 0x040, 0x044,
	0x04c, 0x050, 0x054, 0x058, 0x0dc, 0x0e0, 0x0e4, 0x0e8, 0x128, 0x168, 0x16c, 0x170, 0x174, 0x178, 0x17c,
	0x180, 0x184, 0x188, 0x18c, 0x190, 0x194, 0x198, 0x19c, 0x1a0, 0x1a4, 0x1a8, 0x1b0, 0x1b4, 0x1b8, 0x1bc,
	0x1c0, 0x1c4, 0x1c8, 0x1cc, 0x1d0, 0x1d4, 0x1d8, 0x1dc,
};

static const u8 tlmm_pins[] = { 1, 35, 36, 37, 50, 112, 113 };

/* One row of up to 8 words, "name+off: w w w ..." */
static void dump_range(const char *p, const char *name, void __iomem *base, u32 from, u32 to)
{
	char line[8 * 9 + 1];
	u32 off, i;

	for (off = from; off <= to; off += 32) {
		int n = 0;

		for (i = 0; i < 8 && off + 4 * i <= to; i++)
			n += scnprintf(line + n, sizeof(line) - n, " %08x", readl(base + off + 4 * i));
		pr_info(TAG "%s: %s+%03x:%s\n", p, name, off, line);
	}
}

static void print_gcc(const char *p, const struct p0_gcc *g)
{
	pr_info(TAG "%s: gcc: bcr %08x (%s) gdsc %08x (%s) phy_bcr %08x (%s) ldo %08x (%s)\n", p,
		g->bcr, g->in_reset ? "IN RESET" : "released", g->gdscr, g->gdsc_on ? "on" : "OFF",
		g->phy_bcr, g->phy_in_reset ? "IN RESET" : "released", g->ldo, g->ldo_on ? "on" : "OFF");
	pr_info(TAG "%s: gcc: slv_axi %08x (%s) mstr_axi %08x (%s) cfg_ahb %08x (%s) aux %08x (%s) pipe %08x (%s)\n", p,
		g->slv, g->slv_on ? "on" : "OFF", g->mstr, g->mstr_on ? "on" : "OFF", g->ahb, g->ahb_on ? "on" : "OFF",
		g->aux, g->aux_on ? "on" : "OFF", g->pipe, g->pipe_on ? "on" : "OFF");
}

static int part_gcc(const struct p0_gcc *g)
{
	print_gcc("gcc", g);
	pr_info(TAG "gcc: pipe rcg cmd %08x cfg %08x; aux rcg cmd %08x cfg %08x m %08x n %08x d %08x; 0x1b14 %08x\n",
		g->pipe_cmd, g->pipe_cfg, g->aux_cmd, g->aux_cfg, g->aux_m, g->aux_n, g->aux_d, g->r1b14);
	pr_info(TAG "gcc: gates: parf %s, phy %s, dbi %s\n", p0_parf_ok(g) ? "ok" : "closed",
		p0_phy_ok(g) ? "ok" : "closed", p0_dbi_ok(g) ? "ok" : "closed");
	return 0;
}

static int part_tlmm(void)
{
	static const char * const pull[] = { "none", "down", "keeper", "up" };
	void __iomem *t = ioremap(P0_TLMM + 0x1000, 0x1000);
	unsigned int i;

	if (!t)
		return -ENOMEM;
	for (i = 0; i < ARRAY_SIZE(tlmm_pins); i++) {
		u32 off = 0x10 * tlmm_pins[i];
		u32 ctl = readl(t + off), io = readl(t + off + 4);

		pr_info(TAG "tlmm: gpio%u: ctl %08x (func %u, %u mA, pull %s, %s) io %08x (in %u, out %u)\n",
			tlmm_pins[i], ctl, (ctl >> 2) & 0xf, (((ctl >> 6) & 7) + 1) * 2, pull[ctl & 3],
			ctl & BIT(9) ? "output" : "input", io, io & 1, (io >> 1) & 1);
	}
	iounmap(t);
	return 0;
}

static int part_parf(const struct p0_gcc *g)
{
	void __iomem *p;
	char line[8 * 14 + 1];
	unsigned int i;
	int n = 0;

	print_gcc("parf", g);
	if (!p0_parf_ok(g)) {
		pr_info(TAG "parf: skipped: GDSC off, block in reset or AHB clock off\n");
		return 0;
	}
	p = ioremap(P0_PARF, 0x2000);
	if (!p)
		return -ENOMEM;
	for (i = 0; i < ARRAY_SIZE(parf_regs); i++) {
		n += scnprintf(line + n, sizeof(line) - n, " %03x=%08x", parf_regs[i], readl(p + parf_regs[i]));
		if (i % 8 == 7 || i == ARRAY_SIZE(parf_regs) - 1) {
			pr_info(TAG "parf:%s\n", line);
			n = 0;
		}
	}
	pr_info(TAG "parf: device_type (+1000) %08x, ltssm (+1b0) %08x\n", readl(p + 0x1000), readl(p + 0x1b0));
	iounmap(p);
	return 0;
}

static int part_phy(const struct p0_gcc *g)
{
	void __iomem *p;
	u32 status;

	print_gcc("phy", g);
	if (!p0_phy_ok(g)) {
		pr_info(TAG "phy: skipped: GDSC off, AHB clock off, LDO off or PHY in reset\n");
		return 0;
	}
	p = ioremap(P0_PHY, 0x1000);
	if (!p)
		return -ENOMEM;
	dump_range("phy", "com", p, 0x000, 0x168);
	dump_range("phy", "pcs", p, 0x600, 0x74c);
	status = readl(p + 0x728);
	pr_info(TAG "phy: sw_reset %08x power_down %08x start %08x pcs_status %08x (PHYSTATUS %s)\n",
		readl(p + 0x600), readl(p + 0x604), readl(p + 0x608), status,
		status & BIT(6) ? "set: PHY NOT READY" : "clear: ready");
	iounmap(p);
	return 0;
}

static const char *speed_name(u32 s)
{
	switch (s) {
	case 1: return "2.5 GT/s";
	case 2: return "5 GT/s";
	case 3: return "8 GT/s";
	default: return "?";
	}
}

static int part_dbi(const struct p0_gcc *g)
{
	struct p0_link l;
	void __iomem *d;
	u32 id, cls, lsta;
	int ret;

	print_gcc("dbi", g);
	if (!p0_dbi_ok(g)) {
		pr_info(TAG "dbi: skipped: PARF gate closed or an AXI/AUX/PIPE clock off\n");
		return 0;
	}
	d = ioremap(P0_DBI, 0x1000);
	if (!d)
		return -ENOMEM;
	dump_range("dbi", "cfg", d, 0x000, 0x1fc);
	dump_range("dbi", "pl", d, 0x700, 0x72c);
	pr_info(TAG "dbi: gen2_ctrl (+80c) %08x misc_control_1 (+8bc) %08x\n", readl(d + 0x80c), readl(d + 0x8bc));
	id = readl(d + 0x00);
	cls = readl(d + 0x08);
	iounmap(d);

	ret = p0_read_link(&l);
	if (ret)
		return ret;
	lsta = l.lnk >> 16;
	pr_info(TAG "dbi: root port %04x:%04x class %06x rev %02x, buses pri %u sec %u sub %u\n",
		id & 0xffff, id >> 16, cls >> 8, cls & 0xff, l.busnr & 0xff, (l.busnr >> 8) & 0xff,
		(l.busnr >> 16) & 0xff);
	pr_info(TAG "dbi: pcie cap %08x (type %u, slot %s), sltcap %08x (hot-plug %s)\n", l.pcie_cap,
		(l.pcie_cap >> 20) & 0xf, l.pcie_cap & BIT(24) ? "implemented" : "no", l.sltcap,
		l.sltcap & BIT(6) ? "CAPABLE" : "no");
	pr_info(TAG "dbi: link: lnkctl %04x lnksta %04x (%s x%u, %s), ltssm %02x (debug0 %08x debug1 %08x)\n",
		l.lnk & 0xffff, lsta, speed_name(lsta & 0xf), (lsta >> 4) & 0x3f,
		l.dll_active ? "data link active" : "DATA LINK NOT ACTIVE", l.debug0 & 0x3f, l.debug0, l.debug1);
	pr_info(TAG "dbi: elbi sys_ctrl %08x sys_stts %08x (link %s)\n", l.elbi_ctrl, l.elbi_stts,
		l.link_up ? "up" : "DOWN");
	pr_info(TAG "dbi: iatu viewport %08x ctrl1 %08x ctrl2 %08x base %08x:%08x limit %08x target %08x:%08x (%s)\n",
		l.atu_vp, l.atu_ctrl1, l.atu_ctrl2, l.atu_ubase, l.atu_lbase, l.atu_limit, l.atu_utarget,
		l.atu_ltarget, l.window_ok ? "the UEFI's CFG0 window to bus 1" : "NOT the expected window");
	pr_info(TAG "dbi: gates: ep %s\n", p0_ep_ok(&l) ? "ok" : "closed");
	return 0;
}

/* Capability walk in a 4 KB config space mapping: at most 48 entries, pointers checked. */
static void walk_caps(void __iomem *c)
{
	u32 ptr = readl(c + 0x34) & 0xfc, hdr;
	int n;

	for (n = 0; ptr >= 0x40 && ptr < 0x100 && n < 48; n++) {
		hdr = readl(c + ptr);
		pr_info(TAG "ep: cap %02x at %02x: %08x\n", hdr & 0xff, ptr, hdr);
		if ((hdr & 0xff) == 0x10)	/* PCI Express: devcap, devctl/sta, lnkcap, lnkctl/sta */
			pr_info(TAG "ep:   devcap %08x devctl %08x lnkcap %08x lnkctl %08x devctl2 %08x lnkctl2 %08x\n",
				readl(c + ptr + 4), readl(c + ptr + 8), readl(c + ptr + 0xc), readl(c + ptr + 0x10),
				readl(c + ptr + 0x28), readl(c + ptr + 0x30));
		ptr = (hdr >> 8) & 0xfc;
	}
	ptr = 0x100;
	for (n = 0; ptr >= 0x100 && ptr < 0x1000 && n < 48; n++) {
		hdr = readl(c + ptr);
		if (hdr == 0 || hdr == 0xffffffff)
			break;
		pr_info(TAG "ep: ext cap %04x v%u at %03x: %08x\n", hdr & 0xffff, (hdr >> 16) & 0xf, ptr, hdr);
		ptr = (hdr >> 20) & 0xffc;
	}
}

static int part_ep(const struct p0_gcc *g)
{
	struct p0_link l;
	void __iomem *c;
	u32 id, cls, hdr, sub;
	int ret, i;

	print_gcc("ep", g);
	if (!p0_dbi_ok(g)) {
		pr_info(TAG "ep: skipped: DBI gate closed\n");
		return 0;
	}
	ret = p0_read_link(&l);
	if (ret)
		return ret;
	if (!p0_ep_ok(&l)) {
		pr_info(TAG "ep: skipped: link %s, data link %s, window %s\n", l.link_up ? "up" : "DOWN",
			l.dll_active ? "active" : "NOT ACTIVE", l.window_ok ? "ok" : "NOT AS EXPECTED");
		return 0;
	}
	c = ioremap(P0_CFG, 0x1000);
	if (!c)
		return -ENOMEM;
	id = readl(c + 0x00);
	pr_info(TAG "ep: id %08x (%s)\n", id, id == QCA6174_ID ? "QCA6174" : "NOT the QCA6174");
	if (id == 0xffffffff || id == 0) {
		iounmap(c);
		pr_info(TAG "ep: no answer: nothing more read\n");
		return 0;
	}
	dump_range("ep", "cfg", c, 0x000, 0x1fc);
	cls = readl(c + 0x08);
	hdr = readl(c + 0x0c);
	sub = readl(c + 0x2c);
	pr_info(TAG "ep: cmd/sts %08x class %06x rev %02x header type %02x (%s) irq pin %u\n",
		readl(c + 0x04), cls >> 8, cls & 0xff, (hdr >> 16) & 0x7f,
		hdr & BIT(23) ? "MULTI-FUNCTION" : "single function", (readl(c + 0x3c) >> 8) & 0xff);
	for (i = 0; i < 6; i++)
		pr_info(TAG "ep: bar%d %08x\n", i, readl(c + 0x10 + 4 * i));
	pr_info(TAG "ep: subsystem vendor %04x device %04x\n", sub & 0xffff, sub >> 16);
	pr_info(TAG "ep: ath10k board name: bus=pci,vendor=%04x,device=%04x,subsystem-vendor=%04x,subsystem-device=%04x\n",
		id & 0xffff, id >> 16, sub & 0xffff, sub >> 16);
	walk_caps(c);
	iounmap(c);
	return 0;
}

static int __init pcieprobe_init(void)
{
	struct p0_gcc g;
	int ret;

	if (!strcmp(part, "tlmm"))
		return part_tlmm();
	ret = p0_read_gcc(&g);
	if (ret)
		return ret;
	if (!strcmp(part, "gcc"))
		return part_gcc(&g);
	if (!strcmp(part, "parf"))
		return part_parf(&g);
	if (!strcmp(part, "phy"))
		return part_phy(&g);
	if (!strcmp(part, "dbi"))
		return part_dbi(&g);
	if (!strcmp(part, "ep"))
		return part_ep(&g);
	pr_err(TAG "unknown part \"%s\"\n", part);
	return -EINVAL;
}

static void __exit pcieprobe_exit(void)
{
}

module_init(pcieprobe_init);
module_exit(pcieprobe_exit);
MODULE_DESCRIPTION("Lumia 950 (MSM8992) read-only PCIe0 / QCA6174 probe");
MODULE_LICENSE("GPL");
