/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * DPU catalog for MSM8992 (MDP 1.10), Microsoft Lumia 950 bring-up.
 *
 * Structure follows dpu_1_7_msm8996.h. Block offsets come from the vendor msm8992-mdss.dtsi
 * (offsets there are relative to mdp_phys; here to mdp_phys + 0x1000), and from a register dump of the
 * running phone (bootloader: CTL0 -> LM0 -> INTF1, CTL1 -> LM1 -> INTF2, dual-DSI command mode).
 *
 * Only VIG and RGB pipes are listed: their SMP blocks (MMBs) are fixed in hardware, while the DMA pipes
 * need dynamic SMP allocation, which the DPU driver does not program.
 */

#ifndef _DPU_1_10_MSM8992_H
#define _DPU_1_10_MSM8992_H

static const struct dpu_caps msm8992_dpu_caps = {
	.max_mixer_width = 2048,		/* qcom,max-pipe-width */
	.max_mixer_blendstages = 0x7,
	.has_src_split = true,
	.max_linewidth = 2048,
	.pixel_ram_size = DEFAULT_PIXEL_RAM_SIZE,
	.max_hdeci_exp = MAX_HORZ_DECIMATION,
	.max_vdeci_exp = MAX_VERT_DECIMATION,
};

static const struct dpu_mdp_cfg msm8992_mdp[] = {
	{
		.name = "top_0",
		.base = 0x0, .len = 0x454,
		.clk_ctrls = {
			[DPU_CLK_CTRL_VIG0] = { .reg_off = 0x2ac, .bit_off = 0 },
			[DPU_CLK_CTRL_VIG1] = { .reg_off = 0x2b4, .bit_off = 0 },
			[DPU_CLK_CTRL_VIG2] = { .reg_off = 0x2bc, .bit_off = 0 },
			[DPU_CLK_CTRL_RGB0] = { .reg_off = 0x2ac, .bit_off = 4 },
			[DPU_CLK_CTRL_RGB1] = { .reg_off = 0x2b4, .bit_off = 4 },
			[DPU_CLK_CTRL_RGB2] = { .reg_off = 0x2bc, .bit_off = 4 },
			[DPU_CLK_CTRL_DMA0] = { .reg_off = 0x2ac, .bit_off = 8 },
			[DPU_CLK_CTRL_DMA1] = { .reg_off = 0x2b4, .bit_off = 8 },
			[DPU_CLK_CTRL_CURSOR0] = { .reg_off = 0x3a8, .bit_off = 16 },
		},
	},
};

static const struct dpu_ctl_cfg msm8992_ctl[] = {
	{
		.name = "ctl_0", .id = CTL_0,
		.base = 0x1000, .len = 0x64,
		.features = BIT(DPU_CTL_SPLIT_DISPLAY),
	}, {
		.name = "ctl_1", .id = CTL_1,
		.base = 0x1200, .len = 0x64,
		.features = BIT(DPU_CTL_SPLIT_DISPLAY),
	}, {
		.name = "ctl_2", .id = CTL_2,
		.base = 0x1400, .len = 0x64,
	},
};

static const struct dpu_sspp_cfg msm8992_sspp[] = {
	{
		.name = "sspp_0", .id = SSPP_VIG0,
		.base = 0x4000, .len = 0x150,
		.features = VIG_MSM8996_MASK,
		.sblk = &dpu_vig_sblk_qseed2,
		.xin_id = 0,
		.type = SSPP_TYPE_VIG,
		.clk_ctrl = DPU_CLK_CTRL_VIG0,
	}, {
		.name = "sspp_1", .id = SSPP_VIG1,
		.base = 0x6000, .len = 0x150,
		.features = VIG_MSM8996_MASK,
		.sblk = &dpu_vig_sblk_qseed2,
		.xin_id = 4,
		.type = SSPP_TYPE_VIG,
		.clk_ctrl = DPU_CLK_CTRL_VIG1,
	}, {
		.name = "sspp_2", .id = SSPP_VIG2,
		.base = 0x8000, .len = 0x150,
		.features = VIG_MSM8996_MASK,
		.sblk = &dpu_vig_sblk_qseed2,
		.xin_id = 8,
		.type = SSPP_TYPE_VIG,
		.clk_ctrl = DPU_CLK_CTRL_VIG2,
	}, {
		.name = "sspp_4", .id = SSPP_RGB0,
		.base = 0x14000, .len = 0x150,
		.features = RGB_MSM8996_MASK,
		.sblk = &dpu_rgb_sblk,
		.xin_id = 1,
		.type = SSPP_TYPE_RGB,
		.clk_ctrl = DPU_CLK_CTRL_RGB0,
	}, {
		.name = "sspp_5", .id = SSPP_RGB1,
		.base = 0x16000, .len = 0x150,
		.features = RGB_MSM8996_MASK,
		.sblk = &dpu_rgb_sblk,
		.xin_id = 5,
		.type = SSPP_TYPE_RGB,
		.clk_ctrl = DPU_CLK_CTRL_RGB1,
	}, {
		.name = "sspp_6", .id = SSPP_RGB2,
		.base = 0x18000, .len = 0x150,
		.features = RGB_MSM8996_MASK,
		.sblk = &dpu_rgb_sblk,
		.xin_id = 9,
		.type = SSPP_TYPE_RGB,
		.clk_ctrl = DPU_CLK_CTRL_RGB2,
	},
};

static const struct dpu_lm_cfg msm8992_lm[] = {
	{
		.name = "lm_0", .id = LM_0,
		.base = 0x44000, .len = 0x320,
		.features = MIXER_MSM8998_MASK,
		.sblk = &msm8998_lm_sblk,
		.lm_pair = LM_1,
		.pingpong = PINGPONG_0,
	}, {
		.name = "lm_1", .id = LM_1,
		.base = 0x45000, .len = 0x320,
		.features = MIXER_MSM8998_MASK,
		.sblk = &msm8998_lm_sblk,
		.lm_pair = LM_0,
		.pingpong = PINGPONG_1,
	},
};

static const struct dpu_pingpong_cfg msm8992_pp[] = {
	{
		.name = "pingpong_0", .id = PINGPONG_0,
		.base = 0x70000, .len = 0xd4,
		.sblk = &msm8996_pp_sblk,
		.intr_done = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 8),
		.intr_rdptr = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 12),
	}, {
		.name = "pingpong_1", .id = PINGPONG_1,
		.base = 0x70800, .len = 0xd4,
		.sblk = &msm8996_pp_sblk,
		.intr_done = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 9),
		.intr_rdptr = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 13),
	},
};

/* No DSPP: MSM8992 has one usable here, but both mixers drive the dual-DSI panel, so colour management
 * (CTM / gamma LUT) would need two. Without one, msm exposes no colour properties and X's gamma requests
 * fail cleanly instead of failing the mixer reservation ("LM_1, invalid DSPP_-1", desktop tries 2-3). */

static const struct dpu_intf_cfg msm8992_intf[] = {
	{
		.name = "intf_0", .id = INTF_0,
		.base = 0x6a000, .len = 0x268,
		.type = INTF_NONE,
		.prog_fetch_lines_worst_case = 25,
		.intr_underrun = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 24),
		.intr_vsync = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 25),
	}, {
		.name = "intf_1", .id = INTF_1,
		.base = 0x6a800, .len = 0x268,
		.type = INTF_DSI,
		.controller_id = MSM_DSI_CONTROLLER_0,
		.prog_fetch_lines_worst_case = 25,
		.intr_underrun = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 26),
		.intr_vsync = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 27),
	}, {
		.name = "intf_2", .id = INTF_2,
		.base = 0x6b000, .len = 0x268,
		.type = INTF_DSI,
		.controller_id = MSM_DSI_CONTROLLER_1,
		.prog_fetch_lines_worst_case = 25,
		.intr_underrun = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 28),
		.intr_vsync = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 29),
	}, {
		.name = "intf_3", .id = INTF_3,
		.base = 0x6b800, .len = 0x268,
		.type = INTF_HDMI,
		.prog_fetch_lines_worst_case = 25,
		.intr_underrun = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 30),
		.intr_vsync = DPU_IRQ_IDX(MDP_SSPP_TOP0_INTR, 31),
	},
};

static const struct dpu_perf_cfg msm8992_perf_data = {
	.max_bw_low = 7000000,			/* qcom,max-bandwidth-low-kbps */
	.max_bw_high = 7000000,			/* qcom,max-bandwidth-high-kbps */
	.min_core_ib = 2400000,
	.min_llcc_ib = 0, /* No LLCC on this SoC */
	.min_dram_ib = 800000,
	.undersized_prefill_lines = 2,
	.xtra_prefill_lines = 2,
	.dest_scale_prefill_lines = 3,
	.macrotile_prefill_lines = 4,
	.yuv_nv12_prefill_lines = 8,
	.linear_prefill_lines = 1,
	.downscaling_prefill_lines = 1,
	.amortizable_threshold = 25,
	.min_prefill_lines = 21,
	.danger_lut_tbl = {0xf, 0xffff, 0x0},
	.safe_lut_tbl = {0xfffc, 0xff00, 0xffff},
	.qos_lut_tbl = {
		{.nentry = ARRAY_SIZE(msm8998_qos_linear),
		.entries = msm8998_qos_linear
		},
		{.nentry = ARRAY_SIZE(msm8998_qos_macrotile),
		.entries = msm8998_qos_macrotile
		},
		{.nentry = ARRAY_SIZE(msm8998_qos_nrt),
		.entries = msm8998_qos_nrt
		},
	},
	.cdp_cfg = {
		{.rd_enable = 1, .wr_enable = 1},
		{.rd_enable = 1, .wr_enable = 0}
	},
	.clk_inefficiency_factor = 105,		/* qcom,mdss-clk-factor */
	.bw_inefficiency_factor = 120,
};

/*
 * VBIF at 0xfd9b0000 is only 0x4d4 long on MSM8992 (vendor vbif_phys). msm8996_vbif enables QoS remap,
 * whose registers start at 0x550, outside it: leave QoS remap off. OT limits as the vendor DT sets them.
 */
static const struct dpu_vbif_cfg msm8992_vbif = {
	.len = 0x4d4,
	.default_ot_rd_limit = 24,		/* qcom,mdss-default-ot-rd-limit */
	.default_ot_wr_limit = 16,		/* qcom,mdss-default-ot-wr-limit */
	.features = BIT(DPU_VBIF_QOS_OTLIM),
	.xin_halt_timeout = 0x4000,
	.dynamic_ot_rd_tbl = {
		.count = ARRAY_SIZE(msm8998_ot_rdwr_cfg),
		.cfg = msm8998_ot_rdwr_cfg,
		},
	.dynamic_ot_wr_tbl = {
		.count = ARRAY_SIZE(msm8998_ot_rdwr_cfg),
		.cfg = msm8998_ot_rdwr_cfg,
		},
	.qos_rt_tbl = {
		.npriority_lvl = ARRAY_SIZE(msm8998_rt_pri_lvl),
		.priority_lvl = msm8998_rt_pri_lvl,
		},
	.qos_nrt_tbl = {
		.npriority_lvl = ARRAY_SIZE(msm8998_nrt_pri_lvl),
		.priority_lvl = msm8998_nrt_pri_lvl,
		},
};

static const struct dpu_mdss_version msm8992_mdss_ver = {
	.core_major_ver = 1,
	.core_minor_ver = 10,
};

const struct dpu_mdss_cfg dpu_msm8992_cfg = {
	.mdss_ver = &msm8992_mdss_ver,
	.caps = &msm8992_dpu_caps,
	.mdp = msm8992_mdp,
	.ctl_count = ARRAY_SIZE(msm8992_ctl),
	.ctl = msm8992_ctl,
	.sspp_count = ARRAY_SIZE(msm8992_sspp),
	.sspp = msm8992_sspp,
	.mixer_count = ARRAY_SIZE(msm8992_lm),
	.mixer = msm8992_lm,
	.pingpong_count = ARRAY_SIZE(msm8992_pp),
	.pingpong = msm8992_pp,
	.intf_count = ARRAY_SIZE(msm8992_intf),
	.intf = msm8992_intf,
	.vbif = &msm8992_vbif,
	.perf = &msm8992_perf_data,
};

#endif
