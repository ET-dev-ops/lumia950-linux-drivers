/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * MSM8992 PCIe0 (Lumia 950 Wi-Fi, QCA6174): addresses and the read-only state checks shared by lumia-pcieprobe
 * (Wi-Fi step 1) and lumia-wifi-pcie (step 2). Sources: the WOA UEFI's PCIExpressConfiguratorDxe and the DSDT's
 * PCI0 power resources (see WIFI-DESIGN.md), upstream gcc-msm8994.c and pinctrl-msm8994.c.
 *
 * Every access here is a readl() of a mapping made with ioremap() (no request_mem_region: GCC and TLMM stay
 * claimed by their drivers). Nothing is written. The order matters: GCC first (Linux uses it all the time), then
 * PARF and the PHY only while the GDSC is on and the AHB clock runs, the DBI only while the AXI, AUX and PIPE
 * clocks run too, and the card's config space only while the link is up and the UEFI's iATU window points at it.
 * Reading a block whose clock is off can hang the bus.
 */
#ifndef LUMIA_PCIE0_H
#define LUMIA_PCIE0_H

#include <linux/bits.h>
#include <linux/errno.h>
#include <linux/io.h>
#include <linux/types.h>

/* GCC 0xfc400000: the PCIe0 registers are in its second page */
#define P0_GCC_PAGE		0xfc401000
#define P0_GCC(off)		((off) - 0x1000)
#define GCC_PCIE_0_BCR		0x1ac0	/* bit 0: block reset (not exposed by Linux's gcc-msm8994) */
#define GCC_PCIE_0_GDSCR	0x1ac4	/* bit 31: PWR_ON */
#define GCC_PCIE_0_SLV_AXI_CBCR	0x1ac8	/* CBCR bit 31: CLK_OFF, bit 0: CLK_ENABLE */
#define GCC_PCIE_0_MSTR_AXI_CBCR 0x1acc
#define GCC_PCIE_0_CFG_AHB_CBCR	0x1ad0
#define GCC_PCIE_0_AUX_CBCR	0x1ad4
#define GCC_PCIE_0_PIPE_CBCR	0x1ad8
#define GCC_PCIE_0_PIPE_CMD	0x1adc
#define GCC_PCIE_0_PIPE_CFG	0x1ae0
#define GCC_PCIE_0_AUX_CMD	0x1b00	/* then CFG 0x1b04, M 0x1b08, N 0x1b0c, D 0x1b10 */
#define GCC_PCIE_0_1B14		0x1b14	/* unknown; the UEFI writes 0 */
#define GCC_PCIE_PHY_0_BCR	0x1b18
#define GCC_PCIE_0_PHY_LDO	0x1e00	/* bit 0: enable */

#define P0_PARF			0xfc520000	/* 0x2000; DEVICE_TYPE at +0x1000 */
#define P0_PHY			0xfc526000	/* COM +0x000, TX +0x200, RX +0x400, PCS +0x600 */
#define P0_DBI			0xff000000	/* root port config space; iATU viewport +0x900, ELBI +0xf20 */
#define P0_CFG			0xff100000	/* the UEFI's 4 KB CFG0 window: bus 1 dev 0 fn 0 */
#define P0_TLMM			0xfd510000	/* ctl 0x1000 + 0x10 * gpio, io 0x1004 + 0x10 * gpio */

#define DBI_BUSNR		0x18
#define DBI_PCIE_CAP		0x70	/* PCIe capability (LNKCAP at 0x7c per the DSDT) */
#define DBI_LNKCTL_STA		0x80	/* LNKSTA in the upper half: bit 29 = data link layer active */
#define DBI_SLTCAP		0x84
#define DBI_PL_DEBUG0		0x728	/* LTSSM state in bits 5:0 (0x11 = L0) */
#define DBI_PL_DEBUG1		0x72c
#define DBI_ATU_VIEWPORT	0x900
#define DBI_ATU_CTRL1		0x904	/* type in bits 4:0: 4 = CFG0 */
#define DBI_ATU_CTRL2		0x908	/* bit 31: region enable */
#define DBI_ATU_LBASE		0x90c
#define DBI_ATU_UBASE		0x910
#define DBI_ATU_LIMIT		0x914
#define DBI_ATU_LTARGET		0x918
#define DBI_ATU_UTARGET		0x91c
#define ELBI_SYS_CTRL		0xf24	/* bit 0: LT_ENABLE */
#define ELBI_SYS_STTS		0xf28	/* bit 10: link up (what the UEFI and the DSDT wait for) */

#define QCA6174_ID		0x003e168c	/* device << 16 | vendor */

struct p0_gcc {
	u32 bcr, gdscr, slv, mstr, ahb, aux, pipe, pipe_cmd, pipe_cfg, aux_cmd, aux_cfg, aux_m, aux_n, aux_d, r1b14;
	u32 phy_bcr, ldo;
	bool gdsc_on, in_reset, phy_in_reset, ldo_on, slv_on, mstr_on, ahb_on, aux_on, pipe_on;
};

static inline bool p0_cbcr_running(u32 v)
{
	return !(v & BIT(31));
}

static inline int p0_read_gcc(struct p0_gcc *g)
{
	void __iomem *b = ioremap(P0_GCC_PAGE, 0x1000);

	if (!b)
		return -ENOMEM;
	g->bcr = readl(b + P0_GCC(GCC_PCIE_0_BCR));
	g->gdscr = readl(b + P0_GCC(GCC_PCIE_0_GDSCR));
	g->slv = readl(b + P0_GCC(GCC_PCIE_0_SLV_AXI_CBCR));
	g->mstr = readl(b + P0_GCC(GCC_PCIE_0_MSTR_AXI_CBCR));
	g->ahb = readl(b + P0_GCC(GCC_PCIE_0_CFG_AHB_CBCR));
	g->aux = readl(b + P0_GCC(GCC_PCIE_0_AUX_CBCR));
	g->pipe = readl(b + P0_GCC(GCC_PCIE_0_PIPE_CBCR));
	g->pipe_cmd = readl(b + P0_GCC(GCC_PCIE_0_PIPE_CMD));
	g->pipe_cfg = readl(b + P0_GCC(GCC_PCIE_0_PIPE_CFG));
	g->aux_cmd = readl(b + P0_GCC(GCC_PCIE_0_AUX_CMD));
	g->aux_cfg = readl(b + P0_GCC(GCC_PCIE_0_AUX_CMD + 0x4));
	g->aux_m = readl(b + P0_GCC(GCC_PCIE_0_AUX_CMD + 0x8));
	g->aux_n = readl(b + P0_GCC(GCC_PCIE_0_AUX_CMD + 0xc));
	g->aux_d = readl(b + P0_GCC(GCC_PCIE_0_AUX_CMD + 0x10));
	g->r1b14 = readl(b + P0_GCC(GCC_PCIE_0_1B14));
	g->phy_bcr = readl(b + P0_GCC(GCC_PCIE_PHY_0_BCR));
	g->ldo = readl(b + P0_GCC(GCC_PCIE_0_PHY_LDO));
	iounmap(b);

	g->gdsc_on = g->gdscr & BIT(31);
	g->in_reset = g->bcr & BIT(0);
	g->phy_in_reset = g->phy_bcr & BIT(0);
	g->ldo_on = g->ldo & BIT(0);
	g->slv_on = p0_cbcr_running(g->slv);
	g->mstr_on = p0_cbcr_running(g->mstr);
	g->ahb_on = p0_cbcr_running(g->ahb);
	g->aux_on = p0_cbcr_running(g->aux);
	g->pipe_on = p0_cbcr_running(g->pipe);
	return 0;
}

/* PARF: the wrapper's own registers, on the AHB clock, inside the GDSC */
static inline bool p0_parf_ok(const struct p0_gcc *g)
{
	return g->gdsc_on && !g->in_reset && g->ahb_on;
}

/* PHY: on the AHB clock, with its LDO on and its own reset released */
static inline bool p0_phy_ok(const struct p0_gcc *g)
{
	return g->gdsc_on && g->ahb_on && g->ldo_on && !g->phy_in_reset;
}

/* DBI and ELBI: through the AXI slave port into the DesignWare core, which runs on the PIPE and AUX clocks */
static inline bool p0_dbi_ok(const struct p0_gcc *g)
{
	return p0_parf_ok(g) && g->slv_on && g->mstr_on && g->aux_on && g->pipe_on;
}

struct p0_link {
	u32 busnr, pcie_cap, lnk, sltcap, debug0, debug1, elbi_ctrl, elbi_stts;
	u32 atu_vp, atu_ctrl1, atu_ctrl2, atu_lbase, atu_ubase, atu_limit, atu_ltarget, atu_utarget;
	bool link_up, dll_active, window_ok, slot_hotplug;
};

/* Only after p0_dbi_ok(). The iATU registers are read as the UEFI left the viewport (region 1): selecting a
 * region would be a write. */
static inline int p0_read_link(struct p0_link *l)
{
	void __iomem *d = ioremap(P0_DBI, 0x1000);

	if (!d)
		return -ENOMEM;
	l->busnr = readl(d + DBI_BUSNR);
	l->pcie_cap = readl(d + DBI_PCIE_CAP);
	l->lnk = readl(d + DBI_LNKCTL_STA);
	l->sltcap = readl(d + DBI_SLTCAP);
	l->debug0 = readl(d + DBI_PL_DEBUG0);
	l->debug1 = readl(d + DBI_PL_DEBUG1);
	l->atu_vp = readl(d + DBI_ATU_VIEWPORT);
	l->atu_ctrl1 = readl(d + DBI_ATU_CTRL1);
	l->atu_ctrl2 = readl(d + DBI_ATU_CTRL2);
	l->atu_lbase = readl(d + DBI_ATU_LBASE);
	l->atu_ubase = readl(d + DBI_ATU_UBASE);
	l->atu_limit = readl(d + DBI_ATU_LIMIT);
	l->atu_ltarget = readl(d + DBI_ATU_LTARGET);
	l->atu_utarget = readl(d + DBI_ATU_UTARGET);
	l->elbi_ctrl = readl(d + ELBI_SYS_CTRL);
	l->elbi_stts = readl(d + ELBI_SYS_STTS);
	iounmap(d);

	l->link_up = l->elbi_stts & BIT(10);
	l->dll_active = l->lnk & BIT(29);
	/* Region 1, enabled, CFG0, 0xff100000 (limit inside the same 4 KB, as the DSDT sets it), target bus 1
	 * dev 0 fn 0; the root port's secondary bus is 1. */
	l->window_ok = l->atu_vp == 1 && (l->atu_ctrl1 & 0x1f) == 4 && (l->atu_ctrl2 & BIT(31)) &&
		       l->atu_lbase == P0_CFG && l->atu_ubase == 0 &&
		       (l->atu_limit & ~0xfffu) == P0_CFG && l->atu_ltarget == 0x01000000 &&
		       l->atu_utarget == 0 && ((l->busnr >> 8) & 0xff) == 1;
	/* PCIe capability flags bit 8 (slot implemented) and SLTCAP bit 6 (hot-plug capable): Linux's pciehp would
	 * bind to such a port and could switch the slot's power. */
	l->slot_hotplug = (l->pcie_cap & BIT(24)) && (l->sltcap & BIT(6));
	return 0;
}

static inline bool p0_ep_ok(const struct p0_link *l)
{
	return l->link_up && l->dll_active && l->window_ok;
}

#endif
