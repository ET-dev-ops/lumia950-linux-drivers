/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Lumia 950 (MSM8992) interconnect providers of qnoc-msm8992.ko: node indices for the device tree's
 * "interconnects" cells (#interconnect-cells = <1>) and the driver's node tables. Topology from the vendor
 * MSM8992 tree (LineageOS bullhead msm8992-bus.dtsi), reduced to the paths that vote: CPU, GPU and MDP to DDR.
 */
#ifndef __LUMIA_MSM8992_ICC_H
#define __LUMIA_MSM8992_ICC_H

/* BIMC (the DDR controller's NoC; bus clock: RPM MEM_CLK 0, /clk/bimc) */
#define MSM8992_BIMC_MAS_APPS_PROC	0	/* CPU (vendor mas_apps_proc) */
#define MSM8992_BIMC_MAS_OXILI		1	/* Adreno 418 (mas_oxili) */
#define MSM8992_BIMC_MAS_MNOC_BIMC	2	/* from the multimedia NoC (mas_mnoc_bimc) */
#define MSM8992_BIMC_SLV_EBI		3	/* DDR, two channels (slv_ebi) */

/* MNOC (multimedia NoC; bus clock mmss_s0_axi from mmcc, not scaled here) */
#define MSM8992_MNOC_MAS_MDP_P0		0	/* MDP port 0 (mas_mdp_p0) */
#define MSM8992_MNOC_MAS_MDP_P1		1	/* MDP port 1 (mas_mdp_p1) */
#define MSM8992_MNOC_SLV_MNOC_BIMC	2	/* to the BIMC (slv_mnoc_bimc) */

#endif
