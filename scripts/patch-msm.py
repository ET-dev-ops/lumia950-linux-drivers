"""Lumia 950 (MSM8992) patches for drivers/gpu/drm/msm from Linux 7.3.8.

1. MDP5: hardware table for MDP 1.10 (MSM8992), from the vendor msm8992-mdss.dtsi offsets
   (vendor offsets are relative to mdp_phys; upstream's to mdp_phys + 0x1000).
2. DSI host: MSM8992 places DSI0/DSI1 at 0xfd994000/0xfd996000 (MSM8994: 0xfd998000/0xfd9a0000).
3. 20nm DSI PHY: an MSM8992 variant with its PHY addresses (0xfd994500/0xfd996500),
   compatible "qcom,msm8992-dsi-phy-20nm".
Every edit asserts that the text it replaces exists exactly once.
"""
import sys

root = sys.argv[1]


def edit(rel, old, new):
    p = f'{root}/{rel}'
    s = open(p, encoding='utf-8').read()
    n = s.count(old)
    if n != 1:
        sys.exit(f'patch-msm: {rel}: expected 1 match, found {n}: {old[:60]!r}')
    open(p, 'w', encoding='utf-8').write(s.replace(old, new))
    print(f'patched {rel}')


MSM8X92 = r'''
/* Lumia: MSM8992 (MDP 1.10), from the vendor msm8992-mdss.dtsi */
static const struct mdp5_cfg_hw msm8x92_config = {
	.name = "msm8x92",
	.mdp = {
		.count = 1,
		.caps = MDP_CAP_SMP |
			MDP_CAP_SRC_SPLIT |
			0,
	},
	.smp = {
		.mmb_count = 34,
		.mmb_size = 8192,
		.clients = {
			[SSPP_VIG0] =  1, [SSPP_VIG1] =  4,
			[SSPP_VIG2] =  7,
			[SSPP_DMA0] = 10, [SSPP_DMA1] = 13,
			[SSPP_RGB0] = 16, [SSPP_RGB1] = 17,
			[SSPP_RGB2] = 18,
		},
		.reserved_state[0] = GENMASK(17, 0),	/* fixed MMBs 0-17 */
		.reserved = {
			 [1] = 1,  [4] = 1,  [7] = 1,
			[16] = 5, [17] = 5, [18] = 5,
		},
	},
	.ctl = {
		.count = 3,
		.base = { 0x01000, 0x01200, 0x01400 },
		.flush_hw_mask = 0xf0ffffff,
	},
	.pipe_vig = {
		.count = 3,
		.base = { 0x04000, 0x06000, 0x08000 },
		.caps = MDP_PIPE_CAP_HFLIP | MDP_PIPE_CAP_VFLIP |
				MDP_PIPE_CAP_SCALE | MDP_PIPE_CAP_CSC |
				MDP_PIPE_CAP_DECIMATION,
	},
	.pipe_rgb = {
		.count = 3,
		.base = { 0x14000, 0x16000, 0x18000 },
		.caps = MDP_PIPE_CAP_HFLIP | MDP_PIPE_CAP_VFLIP |
				MDP_PIPE_CAP_SCALE | MDP_PIPE_CAP_DECIMATION,
	},
	.pipe_dma = {
		.count = 2,
		.base = { 0x24000, 0x26000 },
		.caps = MDP_PIPE_CAP_HFLIP | MDP_PIPE_CAP_VFLIP,
	},
	.lm = {
		.count = 2,
		.base = { 0x44000, 0x45000 },
		.instances = {
				{ .id = 0, .pp = 0, .dspp = 0,
				  .caps = MDP_LM_CAP_DISPLAY |
					  MDP_LM_CAP_PAIR, },
				{ .id = 1, .pp = 1, .dspp = -1,
				  .caps = MDP_LM_CAP_DISPLAY, },
			     },
		.nb_stages = 8,
		.max_width = 2048,
		.max_height = 0xFFFF,
	},
	.dspp = {
		.count = 1,
		.base = { 0x54000 },
	},
	.ad = {
		.count = 1,
		.base = { 0x78000 },
	},
	.pp = {
		.count = 2,
		.base = { 0x70000, 0x70800 },
	},
	.intf = {
		.base = { 0x6a000, 0x6a800, 0x6b000, 0x6b800 },
		.connect = {
			[0] = INTF_DISABLED,
			[1] = INTF_DSI,
			[2] = INTF_DSI,
			[3] = INTF_HDMI,
		},
	},
	.perf = {
		.ab_inefficiency = 100,
		.ib_inefficiency = 100,
		.clk_inefficiency = 105
	},
	.max_clk = 400000000,
};

static const struct mdp5_cfg_handler cfg_handlers_v1[] = {'''

edit('disp/mdp5/mdp5_cfg.c',
     '\nstatic const struct mdp5_cfg_handler cfg_handlers_v1[] = {', MSM8X92)
edit('disp/mdp5/mdp5_cfg.c',
     '\t{ .revision = 9, .config = { .hw = &msm8x94_config } },\n',
     '\t{ .revision = 9, .config = { .hw = &msm8x94_config } },\n'
     '\t{ .revision = 10, .config = { .hw = &msm8x92_config } },\n')

edit('dsi/dsi_cfg.c',
     '\t.io_start = {\n\t\t{ 0xfd998000, 0xfd9a0000 },\n\t},\n};\n\nstatic const struct regulator_bulk_data msm8996_dsi_regulators',
     '\t.io_start = {\n\t\t{ 0xfd998000, 0xfd9a0000 },\n\t\t{ 0xfd994000, 0xfd996000 },\t/* Lumia: MSM8992 */\n\t},\n};\n\n'
     'static const struct regulator_bulk_data msm8996_dsi_regulators')

edit('dsi/phy/dsi_phy_20nm.c',
     '\t.io_start = { 0xfd998500, 0xfd9a0500 },\n\t.num_dsi_phy = 2,\n};\n',
     '\t.io_start = { 0xfd998500, 0xfd9a0500 },\n\t.num_dsi_phy = 2,\n};\n\n'
     '/* Lumia: MSM8992 places the PHYs at 0xfd994500/0xfd996500 */\n'
     'const struct msm_dsi_phy_cfg dsi_phy_20nm_8992_cfgs = {\n'
     '\t.has_phy_regulator = true,\n'
     '\t.regulator_data = dsi_phy_20nm_regulators,\n'
     '\t.num_regulators = ARRAY_SIZE(dsi_phy_20nm_regulators),\n'
     '\t.ops = {\n'
     '\t\t.enable = dsi_20nm_phy_enable,\n'
     '\t\t.disable = dsi_20nm_phy_disable,\n'
     '\t},\n'
     '\t.io_start = { 0xfd994500, 0xfd996500 },\n'
     '\t.num_dsi_phy = 2,\n'
     '};\n')
edit('dsi/phy/dsi_phy.h',
     'extern const struct msm_dsi_phy_cfg dsi_phy_20nm_cfgs;\n',
     'extern const struct msm_dsi_phy_cfg dsi_phy_20nm_cfgs;\n'
     'extern const struct msm_dsi_phy_cfg dsi_phy_20nm_8992_cfgs;\n')
# 4. DPU: MSM8992 catalog (display/dpu_1_10_msm8992.h, copied in by build-msm.sh). Upstream MDP5 has no
#    split-display (dual-DSI) support any more; DPU does. "qcom,msm8992-mdp5" always binds to DPU.
edit('disp/dpu1/dpu_hw_catalog.c',
     '#include "catalog/dpu_1_7_msm8996.h"\n',
     '#include "catalog/dpu_1_7_msm8996.h"\n#include "catalog/dpu_1_10_msm8992.h"\n')
edit('disp/dpu1/dpu_hw_catalog.h',
     'extern const struct dpu_mdss_cfg dpu_msm8996_cfg;\n',
     'extern const struct dpu_mdss_cfg dpu_msm8996_cfg;\nextern const struct dpu_mdss_cfg dpu_msm8992_cfg;\n')
edit('disp/dpu1/dpu_kms.c',
     '\t{ .compatible = "qcom,msm8996-mdp5", .data = &dpu_msm8996_cfg, },\n',
     '\t{ .compatible = "qcom,msm8992-mdp5", .data = &dpu_msm8992_cfg, },\n'
     '\t{ .compatible = "qcom,msm8996-mdp5", .data = &dpu_msm8996_cfg, },\n')
edit('msm_drv.c',
     '\t/* there never was qcom,msm8998-mdp5 */\n',
     '\t/* there never was qcom,msm8998-mdp5 */\n\t"qcom,msm8992-mdp5",\t/* Lumia: dual DSI needs DPU */\n')

# 5. DPU: never touch the MSM8992 VBIF. Tests 4/5: CPU reads of 0xfd9b0000 raise SIGBUS or hang the SoC,
#    and DPU's VBIF access preceded the test-4 hang. The bootloader has already set the VBIF up (MDP5,
#    which never touches it, ran without hanging). All dpu_vbif_* helpers return early on hw_vbif == NULL.
edit('disp/dpu1/dpu_kms.c',
     '\tdpu_kms->hw_vbif = hw;\n',
     '\tdpu_kms->hw_vbif = hw;\n'
     '\tif (dpu_kms->catalog == &dpu_msm8992_cfg) {\t/* Lumia: VBIF not CPU-accessible */\n'
     '\t\tDPU_DEBUG("msm8992: leaving VBIF as the bootloader set it\\n");\n'
     '\t\tdpu_kms->hw_vbif = NULL;\n'
     '\t}\n')
edit('disp/dpu1/dpu_kms.c',
     '\tmsm_disp_snapshot_add_block(disp_state, vbif->len,\n\t\t\t\t    dpu_kms->vbif,\n\t\t\t\t    "vbif");\n',
     '\tif (dpu_kms->hw_vbif)\t/* Lumia: skip the VBIF when it is not used */\n'
     '\t\tmsm_disp_snapshot_add_block(disp_state, vbif->len,\n\t\t\t\t\t    dpu_kms->vbif,\n\t\t\t\t\t    "vbif");\n')

# 6. No TE signal on the Talkman panel. The bootloader's registers: DSI TRIG_CTRL bit 31 (TE) = 0 and
#    PP sync config without VSYNC_IN (0x8007d). Test 6, with both on: DSI held every frame (STATUS0 MDP busy,
#    command FIFO full) and all pp_tx_done waits timed out. DT property lumia,no-te on the DSI nodes turns
#    the DSI side off; for the 8992 catalog the PP tear check runs on its internal counter only.
edit('dsi/dsi_host.c',
     '\t/* Always assume dedicated TE pin */\n\tdata |= DSI_TRIG_CTRL_TE;\n',
     '\t/* Always assume dedicated TE pin, unless the board says there is none (Lumia) */\n'
     '\tif (!of_property_read_bool(msm_host->pdev->dev.of_node, "lumia,no-te"))\n'
     '\t\tdata |= DSI_TRIG_CTRL_TE;\n')
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\ttc_cfg.hw_vsync_mode = 1;\n',
     '\t/* Lumia MSM8992: no TE input; free-running tear-check counter, as the bootloader sets it */\n'
     '\ttc_cfg.hw_vsync_mode = phys_enc->dpu_kms->catalog != &dpu_msm8992_cfg;\n')

#    connect_external_te() re-sets PP_SYNC_CONFIG_VSYNC bit 20 on every kickoff (test 7 dump: 0x18007c).
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\t\tstruct dpu_encoder_phys *phys_enc, bool enable)\n{\n\tif (phys_enc->has_intf_te) {\n',
     '\t\tstruct dpu_encoder_phys *phys_enc, bool enable)\n{\n'
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg)\t/* Lumia: no TE input */\n'
     '\t\tenable = false;\n'
     '\tif (phys_enc->has_intf_te) {\n')

# 7. MDP 1.x SSPPs bound the fetch by SRC_IMG_SIZE (+0x04). MDP5 writes it on every update; DPU never does.
#    Test 7: RGB0 kept the bootloader's 1080x1920 while DPU fetched 1440x2560, and no frame ever completed.
edit('disp/dpu1/dpu_hw_sspp.c',
     '\tdpu_hw_setup_rects_impl(pipe, cfg, ctx, src_size_off,\n\t\t\t\tsrc_xy_off, out_size_off, out_xy_off);\n}\n',
     '\tdpu_hw_setup_rects_impl(pipe, cfg, ctx, src_size_off,\n\t\t\t\tsrc_xy_off, out_size_off, out_xy_off);\n'
     '\n\t/* Lumia/MDP 1.x: SRC_IMG_SIZE must cover the fetched rect (height << 16 | width) */\n'
     '\tif (ctx->mdss_ver->core_major_ver == 1 &&\n'
     '\t    pipe->multirect_index == DPU_SSPP_RECT_SOLO)\n'
     '\t\tDPU_REG_WRITE(&ctx->hw, 0x04,\n'
     '\t\t\t      ((u32)cfg->src_rect.y2 << 16) | (u32)cfg->src_rect.x2);\n'
     # 9. Test 10: the address was not it. The bootloader scales its 1080x1920 image to 1440x2560 with
     #    the RGB pipes' own scaler (SCALE_CONFIG at pipe+0x204). DPU only programs QSEED3+ scalers, so it
     #    never touches this one and the bootloader's upscale stays on while DPU sends unscaled lines.
     #    DPU refuses scaling on pipes without setup_scaler, so switching it off is always right here.
     '\tif (ctx->mdss_ver->core_major_ver == 1 &&\n'
     '\t    ctx->cap->sblk->scaler_blk.len && !ctx->ops.setup_scaler)\n'
     '\t\tDPU_REG_WRITE(&ctx->hw, ctx->cap->sblk->scaler_blk.base + 0x04, 0);\t/* SCALE_CONFIG off */\n'
     '}\n')

# 8. Test 9: IOMMU ctx 0 is set up (SCTLR.M=1, TTBR0 set) yet never faults, and the fetch stalls. If the
#    secure world still routes the MDP stream around ctx 0 (bypass), an IOVA of 0x3000 is read as
#    physical 0x3000: below Linux's RAM (starts 0x100000), firmware-owned, so the fetch stalls. Put the
#    MDP address space at 0x80000000-0xbfffffff, plain RAM: bypass -> frames complete showing garbage;
#    translation -> the real image; still stalled -> the problem is not the address.
edit('msm_kms.c',
     '\tvm = msm_gem_vm_create(dev, mmu, "mdp_kms",\n\t\t\t       0x1000, 0x100000000 - 0x1000, true);\n',
     '\tif (of_device_is_compatible(mdp_dev->of_node, "qcom,msm8992-mdp5"))\t/* Lumia test */\n'
     '\t\tvm = msm_gem_vm_create(dev, mmu, "mdp_kms",\n\t\t\t\t       0x80000000, 0x40000000, true);\n'
     '\telse\n'
     '\tvm = msm_gem_vm_create(dev, mmu, "mdp_kms",\n\t\t\t       0x1000, 0x100000000 - 0x1000, true);\n')

# 10. Test 11: scaler off and still no frame. One RGB pipe was fetching all 1440 pixels across both
#     720-wide mixers. The bootloader uses one pipe per half, and MDP5 (this hardware generation) only
#     drives two mixers with planes split so that no pipe crosses the mixer boundary. DPU splits only
#     planes wider than max_linewidth (2048). On the 8992 catalog, split any unscaled, unrotated plane
#     that crosses the boundary exactly there; virtual planes reserve the second SSPP.
edit('disp/dpu1/dpu_plane.c',
     '\t\t/* Split wide rect into 2 rect */\n\t\tif ((drm_rect_width(&pipe_cfg->src_rect) > max_linewidth) ||\n',
     '\t\tif (kms->catalog == &dpu_msm8992_cfg && num_lm == 2 &&\t/* Lumia: split at the mixer boundary */\n'
     '\t\t    new_plane_state->rotation == DRM_MODE_ROTATE_0 &&\n'
     '\t\t    drm_rect_width(&pipe_cfg->src_rect) == drm_rect_width(&pipe_cfg->dst_rect) &&\n'
     '\t\t    pipe_cfg->dst_rect.x1 < (int)mode->hdisplay / 2 &&\n'
     '\t\t    pipe_cfg->dst_rect.x2 > (int)mode->hdisplay / 2) {\n'
     '\t\t\tint b = (int)mode->hdisplay / 2 - pipe_cfg->dst_rect.x1;\n'
     '\n'
     '\t\t\tmemcpy(r_pipe_cfg, pipe_cfg, sizeof(struct dpu_sw_pipe_cfg));\n'
     '\t\t\tpipe_cfg->src_rect.x2 = pipe_cfg->src_rect.x1 + b;\n'
     '\t\t\tpipe_cfg->dst_rect.x2 = pipe_cfg->dst_rect.x1 + b;\n'
     '\t\t\tr_pipe_cfg->src_rect.x1 = pipe_cfg->src_rect.x2;\n'
     '\t\t\tr_pipe_cfg->dst_rect.x1 = pipe_cfg->dst_rect.x2;\n'
     '\t\t\t/* Test 18 (patch #16): LM1 is not a source-split right mixer (as the bootloader),\n'
     '\t\t\t * so the right pipe is placed in LM1\'s own coordinates. */\n'
     '\t\t\tr_pipe_cfg->dst_rect.x1 -= (int)mode->hdisplay / 2;\n'
     '\t\t\tr_pipe_cfg->dst_rect.x2 -= (int)mode->hdisplay / 2;\n'
     '\t\t\tDPU_DEBUG_PLANE(pdpu, "msm8992 split at mixer boundary: " DRM_RECT_FMT " and " DRM_RECT_FMT "\\n",\n'
     '\t\t\t\t\tDRM_RECT_ARG(&pipe_cfg->dst_rect), DRM_RECT_ARG(&r_pipe_cfg->dst_rect));\n'
     '\t\t} else\n'
     '\t\t/* Split wide rect into 2 rect */\n\t\tif ((drm_rect_width(&pipe_cfg->src_rect) > max_linewidth) ||\n')

# 11. Test 12: two 720-px pipes, still no frame. Match the bootloader's timing setup exactly:
#     PP_TEAR_CHECK_EN = 0 (frames start on kickoff, no counter window; there is no TE anyway) and
#     DSI CMD_CFG0 INTERLEAVE_MAX = 1 (bootloader 0x00100008, upstream 0x00000008).
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\telse\n\t\tphys_enc->hw_pp->ops.enable_tearcheck(phys_enc->hw_pp, &tc_cfg);\n}\n',
     '\telse\n\t\tphys_enc->hw_pp->ops.enable_tearcheck(phys_enc->hw_pp, &tc_cfg);\n'
     '\n\t/* Lumia MSM8992: the bootloader runs with tear check off (PP_TEAR_CHECK_EN 0) */\n'
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg && !phys_enc->has_intf_te &&\n'
     '\t    phys_enc->hw_pp->ops.disable_tearcheck)\n'
     '\t\tphys_enc->hw_pp->ops.disable_tearcheck(phys_enc->hw_pp);\n'
     '}\n')
edit('dsi/dsi_host.c',
     '\t\tdata |= DSI_CMD_CFG0_DST_FORMAT(dsi_get_cmd_fmt(mipi_fmt));\n\t\tdsi_write(msm_host, REG_DSI_CMD_CFG0, data);\n',
     '\t\tdata |= DSI_CMD_CFG0_DST_FORMAT(dsi_get_cmd_fmt(mipi_fmt));\n'
     '\t\tif (of_property_read_bool(msm_host->pdev->dev.of_node, "lumia,no-te"))\n'
     '\t\t\tdata |= 1 << 20;\t/* Lumia: INTERLEAVE_MAX 1, as the bootloader sets it */\n'
     '\t\tdsi_write(msm_host, REG_DSI_CMD_CFG0, data);\n')

# 13. Test 14: DSI0 lanes now go HS and drain, then wait for pixels; DSI1 never starts. DPU stages
#     both halves' pipes on both mixers (CTL0 and CTL1 layer 0x01002400). The vendor MSM8992 driver
#     (source split) stages a pipe only on the mixer(s) it overlaps: RGB0 on LM0, RGB1 on LM1, and a
#     single boundary-crossing pipe on both. A mixer staged with a pipe that sends it nothing waits
#     forever. On the 8992 catalog, give each mixer only its own pipe of a boundary-split pair, and
#     flush that pipe only on its own CTL.
edit('disp/dpu1/dpu_crtc.c',
     '\t/* blend config update */\n\tfor (lm_idx = 0; lm_idx < lms_in_pair; lm_idx++)\n'
     '\t\tmixer[lm_idx].lm_ctl->ops.update_pending_flush_sspp(mixer[lm_idx].lm_ctl, sspp_idx);\n',
     '\t/* blend config update */\n\tfor (lm_idx = 0; lm_idx < lms_in_pair; lm_idx++) {\n'
     '\t\tif (_dpu_crtc_get_kms(crtc)->catalog == &dpu_msm8992_cfg && lms_in_pair == 2 &&\t/* Lumia */\n'
     '\t\t    to_dpu_plane_state(state)->pipe[1].sspp && lm_idx != stage_idx)\n'
     '\t\t\tcontinue;\n'
     '\t\tmixer[lm_idx].lm_ctl->ops.update_pending_flush_sspp(mixer[lm_idx].lm_ctl, sspp_idx);\n'
     '\t}\n')
edit('disp/dpu1/dpu_crtc.c',
     '\t\tif (ctl->ops.setup_blendstage)\n\t\t\tctl->ops.setup_blendstage(ctl, mixer[i].hw_lm->idx,\n'
     '\t\t\t\t&stage_cfg[i / PIPES_PER_STAGE]);\n',
     '\t\tif (_dpu_crtc_get_kms(crtc)->catalog == &dpu_msm8992_cfg && cstate->num_mixers == 2) {\n'
     '\t\t\t/* Lumia MSM8992 (MDP 1.10): as the vendor driver, one pipe per mixer for a pair\n'
     '\t\t\t * split at the mixer boundary; a single pipe stays on both (source split). */\n'
     '\t\t\tstruct dpu_hw_stage_cfg lm_cfg = stage_cfg[i / PIPES_PER_STAGE];\n'
     '\t\t\tint s;\n'
     '\n'
     '\t\t\tfor (s = 0; s < DPU_STAGE_MAX; s++)\n'
     '\t\t\t\tif (lm_cfg.stage[s][0] != SSPP_NONE && lm_cfg.stage[s][1] != SSPP_NONE) {\n'
     '\t\t\t\t\tlm_cfg.stage[s][1 - i] = SSPP_NONE;\n'
     '\t\t\t\t\tlm_cfg.multirect_index[s][1 - i] = DPU_SSPP_RECT_SOLO;\n'
     '\t\t\t\t}\n'
     '\t\t\tDRM_DEBUG_ATOMIC("msm8992 lm %d: own pipe only\\n", mixer[i].hw_lm->idx - LM_0);\n'
     '\t\t\tif (ctl->ops.setup_blendstage)\n'
     '\t\t\t\tctl->ops.setup_blendstage(ctl, mixer[i].hw_lm->idx, &lm_cfg);\n'
     '\t\t\tif (lm->ops.setup_blendstage)\n'
     '\t\t\t\tlm->ops.setup_blendstage(lm, mixer[i].hw_lm->idx, &lm_cfg);\n'
     '\t\t\tcontinue;\n'
     '\t\t}\n'
     '\n'
     '\t\tif (ctl->ops.setup_blendstage)\n\t\t\tctl->ops.setup_blendstage(ctl, mixer[i].hw_lm->idx,\n'
     '\t\t\t\t&stage_cfg[i / PIPES_PER_STAGE]);\n')

# 14. Test 15: CTL/LM staging now equals the vendor driver's; still stalled. The last pipe difference:
#     DPU always sets SRC_OP_MODE PE_OVERRIDE (bit 31, software pixel extension). The vendor sets it only
#     when userspace asks for pixel extension, and the bootloader never does. Leave it off on MDP 1.10.
edit('disp/dpu1/dpu_hw_sspp.c',
     '\topmode |= MDSS_MDP_OP_PE_OVERRIDE;\n',
     '\tif (!(ctx->mdss_ver->core_major_ver == 1 && ctx->mdss_ver->core_minor_ver == 10))\t/* Lumia */\n'
     '\t\topmode |= MDSS_MDP_OP_PE_OVERRIDE;\n')

# 15. Test 16 status samples: over 4 s nothing moves except the PP vsync counters - no pipe fetch, no PP
#     line, DSI0 armed and waiting. Every MDP block now equals the bootloader except the frame trigger:
#     the bootloader (and the vendor driver when enabled) runs the master PP in autorefresh
#     (PP_AUTOREFRESH_CONFIG = BIT(31) | 1, one CTL_START to arm it, then the hardware starts each frame
#     itself and picks up flushed changes); DPU writes CTL_START per frame and turns autorefresh off.
#     On the 8992 catalog: keep autorefresh, arm it with the first kickoff, afterwards only flush.
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\tif (!dpu_encoder_phys_cmd_is_master(phys_enc))\n\t\treturn;\n\n\tif (phys_enc->has_intf_te) {\n'
     '\t\tif (!phys_enc->hw_intf->ops.disable_autorefresh)\n',
     '\tif (!dpu_encoder_phys_cmd_is_master(phys_enc))\n\t\treturn;\n'
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg)\t/* Lumia: keep autorefresh */\n\t\treturn;\n'
     '\n\tif (phys_enc->has_intf_te) {\n'
     '\t\tif (!phys_enc->hw_intf->ops.disable_autorefresh)\n')
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     'static void dpu_encoder_phys_cmd_trigger_start(\n\t\tstruct dpu_encoder_phys *phys_enc)\n{\n'
     '\tdpu_encoder_helper_trigger_start(phys_enc);\n}\n',
     'static void dpu_encoder_phys_cmd_trigger_start(\n\t\tstruct dpu_encoder_phys *phys_enc)\n{\n'
     '\tstatic bool lumia_autorefresh_armed;\n'
     '\n'
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg && phys_enc->hw_pp &&\n'
     '\t    dpu_encoder_phys_cmd_is_master(phys_enc)) {\n'
     '\t\t/* Lumia MSM8992: autorefresh on the master PP, as the bootloader and vendor driver */\n'
     '\t\tif (lumia_autorefresh_armed)\n'
     '\t\t\treturn;\t/* hardware refreshes by itself and latches flushed changes */\n'
     '\t\tDPU_REG_WRITE(&phys_enc->hw_pp->hw, 0x30 /* PP_AUTOREFRESH_CONFIG */, BIT(31) | 1);\n'
     '\t\tlumia_autorefresh_armed = true;\n'
     '\t\tDRM_INFO("msm8992: pp%d autorefresh armed, one CTL_START\\n",\n'
     '\t\t\t phys_enc->hw_pp->idx - PINGPONG_0);\n'
     '\t}\n'
     '\tdpu_encoder_helper_trigger_start(phys_enc);\n}\n')

# 16. Test 17 (autorefresh): RGB0 fetched and DSI0 sent HS data then underflowed (FIFO 0x9999xxxx); RGB1
#     never fetched and DSI1 waits. With CTL_START (tests 15/16) it was the mirror image. Exactly one
#     half moves, so the halves are not running as the bootloader's two independent mixers. The only
#     mixer difference left: DPU sets LM1 OP_MODE bit 31 (source-split right mixer) with RGB1 at x=720;
#     the bootloader runs LM1 plain with RGB1 at x=0. Match the bootloader (dst shift is in patch #10).
edit('disp/dpu1/dpu_crtc.c',
     '\t\tcfg.right_mixer = lm_idx & 0x1;\n',
     '\t\tcfg.right_mixer = (lm_idx & 0x1) &&\t/* Lumia: LM1 plain, as the bootloader */\n'
     '\t\t\t_dpu_crtc_get_kms(crtc)->catalog != &dpu_msm8992_cfg;\n')

# 17. Test 18: both DSI links now start (both "MDP busy"), but no pixel leaves the PPs. The samples were
#     taken after DPU's recovery: CTL_SW_RESET stuck at 1 (166 reset failures), all flushes pending, so
#     they show the aftermath. Diagnostic: on the 8992 skip the CTL reset after a timeout, so the stall
#     stays as the first frame left it (the first-timeout devcoredump is saved by lumia-kmstest).
edit('disp/dpu1/dpu_encoder.c',
     '\tif (!ctl->ops.reset)\n\t\treturn;\n\n\tDRM_DEBUG_KMS("id:%u ctl %d reset\\n", DRMID(drm_enc),\n',
     '\tif (!ctl->ops.reset)\n\t\treturn;\n\n'
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg) {\t/* Lumia diagnostic: keep the stall */\n'
     '\t\tphys_enc->enable_state = DPU_ENC_ENABLED;\n'
     '\t\treturn;\n'
     '\t}\n\n'
     '\tDRM_DEBUG_KMS("id:%u ctl %d reset\\n", DRMID(drm_enc),\n')

# 18. Test 19: DPU's own first-timeout snapshot, diffed against the bootloader, matches it in every
#     CTL, LM, RGB-pipe, INTF, split-display, SMP and DSI-ctrl register. The only config left that differs
#     is the PP tear-check counter block (still used by autorefresh to pace frames even with TE off):
#     bootloader VSYNC 0x8007d HEIGHT 0xa05 WRCOUNT 0 INIT 0 THRESH 0x50280 START_POS 3 (PP0) / 0x284
#     (PP1) RD_PTR_IRQ 1; DPU 0x8007c, 0x140a, 0xa05, 0xa00, 0x40004, 0xa00, 0xa01. Write the bootloader's.
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\t\tphys_enc->hw_pp->ops.disable_tearcheck(phys_enc->hw_pp);\n}\n',
     '\t\tphys_enc->hw_pp->ops.disable_tearcheck(phys_enc->hw_pp);\n'
     '\n\t/* Lumia MSM8992: the bootloader\'s tear-check counter values, register for register */\n'
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg && !phys_enc->has_intf_te) {\n'
     '\t\tstruct dpu_hw_blk_reg_map *lc = &phys_enc->hw_pp->hw;\n'
     '\t\tbool lp1 = phys_enc->hw_pp->idx == PINGPONG_1;\n\n'
     '\t\tDPU_REG_WRITE(lc, 0x04, 0x8007d);\t/* SYNC_CONFIG_VSYNC */\n'
     '\t\tDPU_REG_WRITE(lc, 0x08, 0xa05);\t\t/* SYNC_CONFIG_HEIGHT */\n'
     '\t\tDPU_REG_WRITE(lc, 0x0c, 0);\t\t/* SYNC_WRCOUNT */\n'
     '\t\tDPU_REG_WRITE(lc, 0x10, 0);\t\t/* VSYNC_INIT_VAL */\n'
     '\t\tDPU_REG_WRITE(lc, 0x18, 0x50280);\t/* SYNC_THRESH */\n'
     '\t\tDPU_REG_WRITE(lc, 0x1c, lp1 ? 0x284 : 3);\t/* START_POS */\n'
     '\t\tDPU_REG_WRITE(lc, 0x20, 1);\t\t/* RD_PTR_IRQ */\n'
     '\t\tDRM_INFO("msm8992: pp%d tear-check counter set to the bootloader values\\n",\n'
     '\t\t\t phys_enc->hw_pp->idx - PINGPONG_0);\n'
     '\t}\n'
     '}\n')

# 19. Test 20: every DPU-visible register now equals the bootloader's, and still no pipe fetches a pixel
#     (both DSI links busy waiting). What is left is the memory path. Diagnostic option msm.lumia_fb_phys:
#     at the one CTL_START, point RGB0/RGB1 at the bootloader's own framebuffer (physical 0x00400000,
#     stride 4320). Translated stream -> IOMMU fault at 0x400000 (unmapped); bypassed stream -> the
#     bootloader console shows (skewed); still stalled with no fault -> the fetch never reaches the IOMMU.
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     'static void dpu_encoder_phys_cmd_trigger_start(\n',
     'static uint lumia_fb_phys;\t/* Lumia diagnostic: 0 = off */\n'
     'module_param(lumia_fb_phys, uint, 0444);\n'
     'MODULE_PARM_DESC(lumia_fb_phys, "MSM8992 diagnostic: scan out this physical address (bootloader framebuffer)");\n\n'
     'static void dpu_encoder_phys_cmd_trigger_start(\n')
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\t\tlumia_autorefresh_armed = true;\n',
     '\t\tif (lumia_fb_phys) {\t/* RGB0 0x14000, RGB1 0x16000: SRC0_ADDR +0x14, SRC_YSTRIDE0 +0x24 */\n'
     '\t\t\twritel_relaxed(lumia_fb_phys, phys_enc->dpu_kms->mmio + 0x14014);\n'
     '\t\t\twritel_relaxed(0x10e0, phys_enc->dpu_kms->mmio + 0x14024);\n'
     '\t\t\twritel_relaxed(lumia_fb_phys, phys_enc->dpu_kms->mmio + 0x16014);\n'
     '\t\t\twritel_relaxed(0x10e0, phys_enc->dpu_kms->mmio + 0x16024);\n'
     '\t\t\tDRM_INFO("msm8992: RGB0/RGB1 scan out physical 0x%08x (bootloader framebuffer)\\n",\n'
     '\t\t\t\t lumia_fb_phys);\n'
     '\t\t}\n'
     '\t\tlumia_autorefresh_armed = true;\n')

# 20. Test 24: with every MDSS clock kept on (test 23), the pipes fill their SMP buffers (0xa00 x 8 bytes =
#     5 MMBs) and wait, but no frame ever starts: DSI idle, INTF line counter frozen. msm's PHY reset at
#     bonded-DSI enable (dsi_mgr_phy_enable -> msm_dsi_host_reset_phy, 19.64 s) clears DSI0's 20nm PLL
#     (0xfd994300..: bootloader 0x40/0x03/0x0f/... -> reset values). Upstream has no 20nm PLL driver (the DT
#     uses fixed "dsi0pll_bootloader" clocks), so nothing reprograms it and byte/pixel clocks to both links
#     stop. DT property lumia,keep-bootloader-pll on the DSI nodes skips that reset.
edit('dsi/dsi_host.c',
     '\tDBG("");\n\tdsi_write(msm_host, REG_DSI_PHY_RESET, DSI_PHY_RESET_RESET);\n',
     '\tDBG("");\n'
     '\tif (of_property_read_bool(msm_host->pdev->dev.of_node, "lumia,keep-bootloader-pll")) {\n'
     '\t\tDRM_INFO("msm8992: DSI%d PHY reset skipped (keeps the bootloader\'s DSI PLL)\\n", msm_host->id);\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tdsi_write(msm_host, REG_DSI_PHY_RESET, DSI_PHY_RESET_RESET);\n')

# 21. Test 25: with the PLL kept (test 24) the bootloader's frames keep streaming through both DSI links
#     while msm powers them on, and the whole SoC hung right after dsi_timing_setup (dsi_sw_reset of a link
#     mid-transfer). Take the links over as the bootloader left them, like a vendor continuous-splash
#     handover: if the DSI controller is already enabled (DSI_CTRL bit 0), skip timing setup, soft reset
#     and controller re-enable; if the 20nm PHY is already on (PHY_CTRL_0 = 0x7f), skip reprogramming it
#     (its timings are still calculated). Test 23 showed the bootloader's controller and PHY registers
#     already equal what msm writes, apart from CLKOUT_TIMING and interrupt masks.
edit('dsi/dsi_host.c',
     '\tdsi_timing_setup(msm_host, is_bonded_dsi);\n\tdsi_sw_reset(msm_host);\n'
     '\tdsi_ctrl_enable(msm_host, phy_shared_timings, phy);\n',
     '\tif (of_property_read_bool(msm_host->pdev->dev.of_node, "lumia,keep-bootloader-pll") &&\n'
     '\t    (dsi_read(msm_host, REG_DSI_CTRL) & DSI_CTRL_ENABLE)) {\n'
     '\t\tDRM_INFO("msm8992: DSI%d kept as the bootloader runs it (CTRL %08x): no timing setup, reset or re-enable\\n",\n'
     '\t\t\t msm_host->id, dsi_read(msm_host, REG_DSI_CTRL));\n'
     '\t} else {\n'
     '\t\tDRM_INFO("msm8992: DSI%d not enabled by the bootloader: full setup\\n", msm_host->id);\n'
     '\t\tdsi_timing_setup(msm_host, is_bonded_dsi);\n'
     '\t\tdsi_sw_reset(msm_host);\n'
     '\t\tdsi_ctrl_enable(msm_host, phy_shared_timings, phy);\n'
     '\t}\n')
edit('dsi/phy/dsi_phy_20nm.c',
     '\tdsi_20nm_phy_regulator_ctrl(phy, true);\n\n\twritel(0xff, base + REG_DSI_20nm_PHY_STRENGTH_0);\n',
     '\tif (phy->cfg == &dsi_phy_20nm_8992_cfgs && readl(base + REG_DSI_20nm_PHY_CTRL_0) == 0x7f) {\n'
     '\t\tDRM_INFO("msm8992: DSI%d PHY already on (bootloader): not reprogrammed\\n", phy->id);\n'
     '\t\treturn 0;\n'
     '\t}\n\n'
     '\tdsi_20nm_phy_regulator_ctrl(phy, true);\n\n\twritel(0xff, base + REG_DSI_20nm_PHY_STRENGTH_0);\n')

# 22. Test 26: msm now drives both links at 60 Hz (MDP_DONE every 16.7 ms) but the panel keeps the old image
#     and both links show CMD_MDP_FIFO_UNDERFLOW + HS underflow on all lanes. msm picked a 240 MHz core clock
#     (vtotal*hdisplay*fps*1.05 = 232.7 MHz, rounded up to GPLL0/2.5); the bootloader ran 266.67 MHz with
#     ~1.8x less fetch (1080x1920 upscaled). msm.lumia_min_core_clk (Hz, writable at run time) is a floor
#     for the per-CRTC core clock; it takes effect at the next commit.
edit('disp/dpu1/dpu_core_perf.c',
     'static u64 _dpu_core_perf_calc_clk(const struct dpu_perf_cfg *perf_cfg,\n',
     'static ulong lumia_min_core_clk;\t/* Lumia: 0 = off */\n'
     'module_param(lumia_min_core_clk, ulong, 0644);\n'
     'MODULE_PARM_DESC(lumia_min_core_clk, "MSM8992: minimum MDP core clock in Hz (next commit)");\n\n'
     'static u64 _dpu_core_perf_calc_clk(const struct dpu_perf_cfg *perf_cfg,\n')
edit('disp/dpu1/dpu_core_perf.c',
     '\treturn dpu_core_perf_adjusted_mode_clk(mode_clk, perf_cfg);\n',
     '\treturn max_t(u64, dpu_core_perf_adjusted_mode_clk(mode_clk, perf_cfg), lumia_min_core_clk);\n')

# 12. Test 13: pixels now reach DSI0 (command FIFO full) but its lanes stay in LP-11 stop state: the
#     controller never gets the PHY into HS. The DSI controller registers match the bootloader; the
#     20nm PHY lanes do not. Use the bootloader's (= vendor MSM8994) lane setup on the 8992 PHY:
#     data lanes CFG_1 0, TEST_STR_0 0, TEST_STR_1 0x75; clock lane CFG_1 0, TEST_STR0 0, TEST_STR1 0x97;
#     STRENGTH_0 0x77; regulator CTRL_1 2, CTRL_4 0x10. Also drop TRIG_CTRL BLOCK_DMA_WITHIN_FRAME,
#     which the bootloader does not set.
edit('dsi/phy/dsi_phy_20nm.c',
     '\tdsi_20nm_dphy_set_timing(phy, timing);\n',
     '\tif (phy->cfg == &dsi_phy_20nm_8992_cfgs) {\t/* Lumia: the bootloader\'s lane setup */\n'
     '\t\tfor (i = 0; i < 4; i++) {\n'
     '\t\t\twritel(0x00, base + REG_DSI_20nm_PHY_LN_CFG_1(i));\n'
     '\t\t\twritel(0x00, base + REG_DSI_20nm_PHY_LN_TEST_STR_0(i));\n'
     '\t\t\twritel(0x75, base + REG_DSI_20nm_PHY_LN_TEST_STR_1(i));\n'
     '\t\t}\n'
     '\t\twritel(0x00, base + REG_DSI_20nm_PHY_LNCK_CFG_1);\n'
     '\t\twritel(0x00, base + REG_DSI_20nm_PHY_LNCK_TEST_STR0);\n'
     '\t\twritel(0x97, base + REG_DSI_20nm_PHY_LNCK_TEST_STR1);\n'
     '\t\twritel(0x77, base + REG_DSI_20nm_PHY_STRENGTH_0);\n'
     '\t}\n'
     '\n'
     '\tdsi_20nm_dphy_set_timing(phy, timing);\n')
edit('dsi/phy/dsi_phy_20nm.c',
     '\twritel(0x20, base + REG_DSI_20nm_PHY_REGULATOR_CTRL_4);\n',
     '\twritel(0x20, base + REG_DSI_20nm_PHY_REGULATOR_CTRL_4);\n'
     '\tif (phy->cfg == &dsi_phy_20nm_8992_cfgs) {\t/* Lumia: bootloader values */\n'
     '\t\twritel(0x02, base + REG_DSI_20nm_PHY_REGULATOR_CTRL_1);\n'
     '\t\twritel(0x10, base + REG_DSI_20nm_PHY_REGULATOR_CTRL_4);\n'
     '\t}\n')
edit('dsi/dsi_host.c',
     '\tif ((cfg_hnd->major == MSM_DSI_VER_MAJOR_6G) &&\n\t\t(cfg_hnd->minor >= MSM_DSI_6G_VER_MINOR_V1_2))\n\t\tdata |= DSI_TRIG_CTRL_BLOCK_DMA_WITHIN_FRAME;\n',
     '\tif ((cfg_hnd->major == MSM_DSI_VER_MAJOR_6G) &&\n\t\t(cfg_hnd->minor >= MSM_DSI_6G_VER_MINOR_V1_2) &&\n'
     '\t\t!of_property_read_bool(msm_host->pdev->dev.of_node, "lumia,no-te"))\t/* Lumia: as bootloader */\n'
     '\t\tdata |= DSI_TRIG_CTRL_BLOCK_DMA_WITHIN_FRAME;\n')

edit('dsi/phy/dsi_phy.c',
     '\t{ .compatible = "qcom,dsi-phy-20nm",\n\t  .data = &dsi_phy_20nm_cfgs },\n',
     '\t{ .compatible = "qcom,dsi-phy-20nm",\n\t  .data = &dsi_phy_20nm_cfgs },\n'
     '\t{ .compatible = "qcom,msm8992-dsi-phy-20nm",\n\t  .data = &dsi_phy_20nm_8992_cfgs },\n')

# 23. Tests 28/29: msm's encoder enable rewrites both PP tear-check blocks (DPU's values, tear check on, off,
#     then the bootloader's values: patches #11/#18) while the bootloader's autorefresh frames stream. Test 29
#     replayed exactly that on the bootloader's own pipeline before msm loaded: each PP's DSI link underflowed
#     2-3 ms later, on every frame from then on, and writing the bootloader values back does not undo it
#     (re-writing the bootloader values alone, or a flush, is harmless). Continuous-splash handover: on the
#     8992 catalog, while PP0 already runs autorefresh (PP_AUTOREFRESH_CONFIG bit 31, set by the bootloader
#     and kept by patch #15), leave the tear-check blocks of both PPs untouched, and do not arm autorefresh
#     or write CTL_START at the first kickoff: the running autorefresh latches each flush by itself.
LUMIA_SPLASH = ('(phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg &&\n'
                '\t    (readl(phys_enc->dpu_kms->mmio + 0x70000 + 0x30) & BIT(31)))'
                '\t/* PP0 autorefresh on */')
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\t\tif (lumia_autorefresh_armed)\n'
     '\t\t\treturn;\t/* hardware refreshes by itself and latches flushed changes */\n',
     '\t\tif (lumia_autorefresh_armed)\n'
     '\t\t\treturn;\t/* hardware refreshes by itself and latches flushed changes */\n'
     '\t\tif (' + LUMIA_SPLASH + ') {\n'
     '\t\t\tlumia_autorefresh_armed = true;\n'
     '\t\t\tDRM_INFO("msm8992: pp%d autorefresh already runs (bootloader): no CTL_START, flushes only\\n",\n'
     '\t\t\t\t phys_enc->hw_pp->idx - PINGPONG_0);\n'
     '\t\t\treturn;\n'
     '\t\t}\n')
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\tDPU_DEBUG_CMDENC(cmd_enc, "intf %d pp %d\\n",\n'
     '\t\t\t phys_enc->hw_intf ? phys_enc->hw_intf->idx - INTF_0 : -1,\n'
     '\t\t\t phys_enc->hw_pp ? phys_enc->hw_pp->idx - PINGPONG_0 : -1);\n',
     '\tDPU_DEBUG_CMDENC(cmd_enc, "intf %d pp %d\\n",\n'
     '\t\t\t phys_enc->hw_intf ? phys_enc->hw_intf->idx - INTF_0 : -1,\n'
     '\t\t\t phys_enc->hw_pp ? phys_enc->hw_pp->idx - PINGPONG_0 : -1);\n'
     '\n\t/* Lumia patch #23: continuous splash, the PP tear-check blocks stay as the bootloader runs them */\n'
     '\tif (phys_enc->hw_pp && ' + LUMIA_SPLASH + ') {\n'
     '\t\tDRM_INFO("msm8992: pp%d tear-check block left as the bootloader runs it (autorefresh on)\\n",\n'
     '\t\t\t phys_enc->hw_pp->idx - PINGPONG_0);\n'
     '\t\treturn;\n'
     '\t}\n')

# 24. Tests 31/32: the MSM8992 MDP fetch bypasses its IOMMU. With context bank 0 translating (SCTLR.M=1) the
#     pipes still showed colour bands from physical 0x00400000, an address that is not mapped there, with no
#     fault; msm's buffer at IOVA 0x80002000 was read as physical 0x80002000, hence black frames. The stream
#     mapping (SMR/S2CR) belongs to the secure world (reading it hangs the bus), so Linux cannot route the
#     stream. On this SoC, scanout buffers therefore come from one CMA block (dma_alloc_pages on the MDSS
#     device, which has no IOMMU) and the pipes get the physical address.
edit('msm_gem.h',
     'struct msm_gem_object {\n',
     'extern struct device *lumia_phys_dev;\t/* Lumia #24: set when the MDP fetch bypasses the IOMMU */\n\n'
     'struct msm_gem_object {\n')
edit('msm_gem.h',
     '\tstruct page **pages;\n\tstruct sg_table *sgt;\n',
     '\tstruct page **pages;\n'
     '\tbool lumia_contig;\t/* Lumia #24: pages are one CMA block from lumia_phys_dev */\n'
     '\tstruct sg_table *sgt;\n')
edit('msm_kms.c',
     'struct drm_gpuvm *msm_kms_init_vm(struct drm_device *dev, struct device *mdss_dev)\n{\n',
     'struct device *lumia_phys_dev;\t/* Lumia #24 */\n\n'
     'struct drm_gpuvm *msm_kms_init_vm(struct drm_device *dev, struct device *mdss_dev)\n{\n')
edit('msm_kms.c',
     '\tif (of_device_is_compatible(mdp_dev->of_node, "qcom,msm8992-mdp5"))\t/* Lumia test */\n',
     '\tif (of_device_is_compatible(mdp_dev->of_node, "qcom,msm8992-mdp5") && mdss_dev &&\n'
     '\t    !device_iommu_mapped(mdss_dev)) {\t/* Lumia #24 */\n'
     '\t\tlumia_phys_dev = mdss_dev;\n'
     '\t\tdrm_info(dev, "msm8992: the MDP fetch bypasses the IOMMU: contiguous scanout buffers, physical addresses\\n");\n'
     '\t}\n'
     '\tif (of_device_is_compatible(mdp_dev->of_node, "qcom,msm8992-mdp5"))\t/* Lumia test */\n')
edit('msm_gem.c',
     'static struct page **get_pages(struct drm_gem_object *obj)\n{\n',
     '/* Lumia patch #24: the MSM8992 MDP fetch bypasses its IOMMU, so a scanout buffer is one physically\n'
     ' * contiguous block (CMA, through the MDSS device, which has no IOMMU) given to the pipes physically. */\n'
     'static struct page **lumia_get_contig_pages(struct drm_gem_object *obj)\n'
     '{\n'
     '\tstruct msm_gem_object *msm_obj = to_msm_bo(obj);\n'
     '\tsize_t i, npages = obj->size >> PAGE_SHIFT;\n'
     '\tstruct page **p, *first;\n'
     '\tphys_addr_t phys;\n'
     '\tdma_addr_t dma;\n'
     '\n'
     '\tp = kvmalloc_array(npages, sizeof(*p), GFP_KERNEL);\n'
     '\tif (!p)\n'
     '\t\treturn ERR_PTR(-ENOMEM);\n'
     '\tfirst = dma_alloc_pages(lumia_phys_dev, obj->size, &dma, DMA_BIDIRECTIONAL, GFP_KERNEL);\n'
     '\tif (!first) {\n'
     '\t\tkvfree(p);\n'
     '\t\tDRM_DEV_ERROR(obj->dev->dev, "msm8992: no contiguous %zu KiB for a scanout buffer\\n",\n'
     '\t\t\t      obj->size >> 10);\n'
     '\t\treturn ERR_PTR(-ENOMEM);\n'
     '\t}\n'
     '\tfor (i = 0; i < npages; i++)\n'
     '\t\tp[i] = pfn_to_page(page_to_pfn(first) + i);\n'
     '\tmsm_obj->lumia_contig = true;\n'
     '\tphys = page_to_phys(first);\n'
     '\tDRM_INFO("msm8992: scanout buffer %zu KiB, contiguous at phys %pa (dma %pad)\\n",\n'
     '\t\t obj->size >> 10, &phys, &dma);\n'
     '\treturn p;\n'
     '}\n'
     '\n'
     'static struct page **get_pages(struct drm_gem_object *obj)\n{\n')
edit('msm_gem.c',
     '\t\tp = drm_gem_get_pages(obj);\n',
     '\t\tif (lumia_phys_dev && (msm_obj->flags & MSM_BO_SCANOUT))\t/* Lumia #24 */\n'
     '\t\t\tp = lumia_get_contig_pages(obj);\n'
     '\t\telse\n'
     '\t\t\tp = drm_gem_get_pages(obj);\n')
edit('msm_gem.c',
     '\t\tdrm_gem_put_pages(obj, msm_obj->pages, true, false);\n',
     '\t\tif (msm_obj->lumia_contig) {\t/* Lumia #24 */\n'
     '\t\t\tdma_free_pages(lumia_phys_dev, obj->size, msm_obj->pages[0],\n'
     '\t\t\t\t       page_to_phys(msm_obj->pages[0]), DMA_BIDIRECTIONAL);\n'
     '\t\t\tkvfree(msm_obj->pages);\n'
     '\t\t\tmsm_obj->lumia_contig = false;\n'
     '\t\t} else\n'
     '\t\t\tdrm_gem_put_pages(obj, msm_obj->pages, true, false);\n')
edit('msm_gem.c',
     '#include <linux/vmalloc.h>\n',
     '#include <linux/vmalloc.h>\n#include <linux/dma-mapping.h>\t/* Lumia #24 */\n')
# a contiguous buffer is not backed by shmem: evicting it would lose its contents
edit('msm_gem_shrinker.c',
     '\tif (is_unevictable(to_msm_bo(obj)))\n\t\treturn false;\n',
     '\tif (is_unevictable(to_msm_bo(obj)) || to_msm_bo(obj)->lumia_contig)\t/* Lumia #24 */\n\t\treturn false;\n')
edit('msm_fb.c',
     '\t\tret = msm_gem_get_and_pin_iova(fb->obj[i], vm, &msm_fb->iova[i]);\n',
     '\t\tret = msm_gem_get_and_pin_iova(fb->obj[i], vm, &msm_fb->iova[i]);\n'
     '\t\tif (!ret && to_msm_bo(fb->obj[i])->lumia_contig)\t/* Lumia #24: the pipes fetch physically */\n'
     '\t\t\tmsm_fb->iova[i] = page_to_phys(to_msm_bo(fb->obj[i])->pages[0]);\n')

# 25. Diagnostic (desktop test 1 froze on the loading screen with no log): note every encoder enable and
#     disable (a full modeset or DPMS off) with the task that caused it. Rare events, always logged.
edit('disp/dpu1/dpu_encoder.c',
     '\tstruct drm_display_mode *cur_mode = NULL;\n\n\tdpu_enc = to_dpu_encoder_virt(drm_enc);\n'
     '\tdpu_enc->dsc = dpu_encoder_get_dsc_config(drm_enc);\n',
     '\tstruct drm_display_mode *cur_mode = NULL;\n\n\tdpu_enc = to_dpu_encoder_virt(drm_enc);\n'
     '\tDRM_INFO("lumia: encoder enable (modeset), by %s[%d]\\n", current->comm, current->pid);\t/* Lumia #25 */\n'
     '\tdpu_enc->dsc = dpu_encoder_get_dsc_config(drm_enc);\n')
edit('disp/dpu1/dpu_encoder.c',
     '\tstruct drm_crtc_state *old_state = NULL;\n\n\tdpu_enc = to_dpu_encoder_virt(drm_enc);\n\tDPU_DEBUG_ENC(dpu_enc, "\\n");\n',
     '\tstruct drm_crtc_state *old_state = NULL;\n\n\tdpu_enc = to_dpu_encoder_virt(drm_enc);\n\tDPU_DEBUG_ENC(dpu_enc, "\\n");\n'
     '\tDRM_INFO("lumia: encoder disable (modeset or DPMS off), by %s[%d]\\n", current->comm, current->pid);\t/* Lumia #25 */\n')

# 26. Desktop tries 3/4: after minutes of normal use the pp_done interrupts stop for good (frame-done
#     timeouts, no DSI underflow, no configuration change). msm keeps the bootloader's PP0 autorefresh running
#     and only flushes (#15/#23); upstream and the vendor driver switch autorefresh off before pushing
#     frames, because flushing a running autorefresh can hang the hardware. msm.lumia_autorefresh=0 does that
#     once at the first kickoff (PP0 autorefresh off, one frame time for the frame in flight) and then
#     writes one CTL_START per frame, as upstream. The TE source is left alone: upstream's disable sequence
#     re-selects the external TE, which this panel does not have. Default 0 since desktop tries 6-10 (no
#     frame timeout in any of them); 1 = the old autorefresh mode, for tests.
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     'static void dpu_encoder_phys_cmd_enable_te(struct dpu_encoder_phys *phys_enc)\n{\n',
     'static bool lumia_autorefresh;\t/* Lumia #26: per-frame CTL_START by default */\n'
     'module_param(lumia_autorefresh, bool, 0444);\n'
     'MODULE_PARM_DESC(lumia_autorefresh, "MSM8992: 1 = keep the bootloader\'s PP autorefresh (flush only), "\n'
     '\t\t "0 = switch it off at the first kickoff and send one CTL_START per frame");\n\n'
     'static void dpu_encoder_phys_cmd_enable_te(struct dpu_encoder_phys *phys_enc)\n{\n')
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg)\t/* Lumia: keep autorefresh */\n\t\treturn;\n'
     '\n\tif (phys_enc->has_intf_te) {\n',
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg) {\t/* Lumia */\n'
     '\t\tif (!lumia_autorefresh && phys_enc->hw_pp &&\n'
     '\t\t    (DPU_REG_READ(&phys_enc->hw_pp->hw, 0x30 /* PP_AUTOREFRESH_CONFIG */) & BIT(31))) {\n'
     '\t\t\tDPU_REG_WRITE(&phys_enc->hw_pp->hw, 0x30, 0);\t/* #26 */\n'
     '\t\t\tmsleep(40);\t/* the frame in flight finishes (60 Hz) */\n'
     '\t\t\tDRM_INFO("msm8992: pp%d autorefresh off: one CTL_START per frame from now\\n",\n'
     '\t\t\t\t phys_enc->hw_pp->idx - PINGPONG_0);\n'
     '\t\t}\n'
     '\t\treturn;\t/* never the external-TE sequence: no TE input */\n'
     '\t}\n'
     '\n\tif (phys_enc->has_intf_te) {\n')
edit('disp/dpu1/dpu_encoder_phys_cmd.c',
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg && phys_enc->hw_pp &&\n'
     '\t    dpu_encoder_phys_cmd_is_master(phys_enc)) {\n',
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg && phys_enc->hw_pp && lumia_autorefresh &&\n'
     '\t    dpu_encoder_phys_cmd_is_master(phys_enc)) {\n')

# 28. Desktop try 7: on the rotation modeset the DSI host and PHY switched their supplies (RPM regulators l2,
#     l12, l14, l28) off and on. The RPM did not answer (5 s -ETIMEDOUT per request: 27 s blocked), the PHY
#     power-on failed and the display stayed dead. The bootloader powers these rails and the panel stays on,
#     so on msm8992 the supplies are enabled once and never switched off again: a modeset sends no RPM
#     requests from the display any more.
edit('dsi/phy/dsi_phy.h',
     'struct msm_dsi_phy {\n\tstruct platform_device *pdev;\n',
     'struct msm_dsi_phy {\n\tstruct platform_device *pdev;\n\tbool lumia_regs_on;\t/* Lumia #28 */\n')
edit('dsi/phy/dsi_phy.c',
     '\tret = regulator_bulk_enable(phy->cfg->num_regulators, phy->supplies);\n'
     '\tif (ret) {\n\t\tDRM_DEV_ERROR(dev, "%s: regulator enable failed, %d\\n",\n\t\t\t__func__, ret);\n'
     '\t\tgoto reg_en_fail;\n\t}\n',
     '\tif (!phy->lumia_regs_on) {\t/* Lumia #28 */\n'
     '\t\tret = regulator_bulk_enable(phy->cfg->num_regulators, phy->supplies);\n'
     '\t\tif (ret) {\n\t\t\tDRM_DEV_ERROR(dev, "%s: regulator enable failed, %d\\n",\n\t\t\t\t__func__, ret);\n'
     '\t\t\tgoto reg_en_fail;\n\t\t}\n'
     '\t\tif (of_device_is_compatible(dev->of_node, "qcom,msm8992-dsi-phy-20nm")) {\n'
     '\t\t\tphy->lumia_regs_on = true;\n'
     '\t\t\tDRM_INFO("msm8992: DSI PHY supplies stay on from now (no RPM requests on modesets)\\n");\n'
     '\t\t}\n\t}\n')
edit('dsi/phy/dsi_phy.c',
     'phy_en_fail:\n\tregulator_bulk_disable(phy->cfg->num_regulators, phy->supplies);\n',
     'phy_en_fail:\n\tif (!phy->lumia_regs_on)\n\t\tregulator_bulk_disable(phy->cfg->num_regulators, phy->supplies);\n')
edit('dsi/phy/dsi_phy.c',
     '\tphy->cfg->ops.disable(phy);\n\n\tregulator_bulk_disable(phy->cfg->num_regulators, phy->supplies);\n',
     '\tphy->cfg->ops.disable(phy);\n\n\tif (!phy->lumia_regs_on)\t/* Lumia #28 */\n'
     '\t\tregulator_bulk_disable(phy->cfg->num_regulators, phy->supplies);\n')
edit('dsi/dsi_host.c',
     '\tstruct regulator_bulk_data *supplies;\n',
     '\tstruct regulator_bulk_data *supplies;\n\tbool lumia_regs_on;\t/* Lumia #28 */\n')
edit('dsi/dsi_host.c',
     '\tret = regulator_bulk_enable(msm_host->cfg_hnd->cfg->num_regulators,\n\t\t\t\t    msm_host->supplies);\n'
     '\tif (ret) {\n\t\tpr_err("%s:Failed to enable vregs.ret=%d\\n",\n\t\t\t__func__, ret);\n\t\tgoto unlock_ret;\n\t}\n',
     '\tif (!msm_host->lumia_regs_on) {\t/* Lumia #28 */\n'
     '\t\tret = regulator_bulk_enable(msm_host->cfg_hnd->cfg->num_regulators,\n\t\t\t\t\t    msm_host->supplies);\n'
     '\t\tif (ret) {\n\t\t\tpr_err("%s:Failed to enable vregs.ret=%d\\n",\n\t\t\t\t__func__, ret);\n\t\t\tgoto unlock_ret;\n\t\t}\n'
     '\t\tif (of_property_read_bool(msm_host->pdev->dev.of_node, "lumia,keep-bootloader-pll")) {\n'
     '\t\t\tmsm_host->lumia_regs_on = true;\n'
     '\t\t\tDRM_INFO("msm8992: DSI%d supplies stay on from now (no RPM requests on modesets)\\n",\n'
     '\t\t\t\t msm_host->id);\n'
     '\t\t}\n\t}\n')
edit('dsi/dsi_host.c',
     'fail_disable_reg:\n\tregulator_bulk_disable(msm_host->cfg_hnd->cfg->num_regulators,\n\t\t\t       msm_host->supplies);\n',
     'fail_disable_reg:\n\tif (!msm_host->lumia_regs_on)\n'
     '\t\tregulator_bulk_disable(msm_host->cfg_hnd->cfg->num_regulators,\n\t\t\t\t       msm_host->supplies);\n')
edit('dsi/dsi_host.c',
     '\tpm_runtime_put(&msm_host->pdev->dev);\n\n\tregulator_bulk_disable(msm_host->cfg_hnd->cfg->num_regulators,\n\t\t\t       msm_host->supplies);\n',
     '\tpm_runtime_put(&msm_host->pdev->dev);\n\n\tif (!msm_host->lumia_regs_on)\t/* Lumia #28 */\n'
     '\t\tregulator_bulk_disable(msm_host->cfg_hnd->cfg->num_regulators,\n\t\t\t\t       msm_host->supplies);\n')

# 30. Desktop tries 6-9: while the screen is rotated (Xorg RandR) no frame reaches the panel. Try 9's dirtyfb
#     log shows why: Xorg draws the rotation into its own shadow framebuffer by CPU and sends NO dirtyfb at all
#     while rotated (its damage piles up and is sent after the revert). In per-frame mode (#26, no autorefresh)
#     the command-mode panel then never updates. msm refreshes (whole frame, 30 Hz) a framebuffer that is shown
#     on a command-mode plane but has never had a dirtyfb, until it is replaced. Framebuffers that get dirtyfb
#     calls (the normal desktop, the console) are left alone. (Replaces #27/#29, which assumed Xorg dirties
#     the screen framebuffer.) msm is never unloaded here; the work is not cancelled on removal.
edit('msm_fb.c',
     '\tatomic_t prepare_count;\n};\n#define to_msm_framebuffer(x) container_of(x, struct msm_framebuffer, base)\n',
     '\tatomic_t prepare_count;\n\tatomic_t lumia_dirtied;\t/* Lumia #30: had a dirtyfb */\n};\n'
     '#define to_msm_framebuffer(x) container_of(x, struct msm_framebuffer, base)\n'
     '\n'
     '/* Lumia #30: refresh shown framebuffers that never get a dirtyfb (Xorg rotation shadow) */\n'
     'static struct drm_device *lumia_refresh_dev;\n'
     'static u32 lumia_refresh_fb_id;\n'
     'static void lumia_refresh_fn(struct work_struct *work);\n'
     'static DECLARE_DELAYED_WORK(lumia_refresh_work, lumia_refresh_fn);\n'
     '\n'
     'static void lumia_refresh_fn(struct work_struct *work)\n'
     '{\n'
     '\tstruct drm_framebuffer *fb = NULL;\n'
     '\tunsigned long start = jiffies, period = msecs_to_jiffies(33);\n'
     '\tstruct drm_plane *plane;\n'
     '\n'
     '\tif (!lumia_refresh_dev)\n'
     '\t\treturn;\n'
     '\tdrm_for_each_plane(plane, lumia_refresh_dev) {\n'
     '\t\tdrm_modeset_lock(&plane->mutex, NULL);\n'
     '\t\tif (!fb && plane->state && plane->state->fb && plane->state->crtc &&\n'
     '\t\t    refcount_read(&to_msm_framebuffer(plane->state->fb)->dirtyfb) > 1 &&\n'
     '\t\t    !atomic_read(&to_msm_framebuffer(plane->state->fb)->lumia_dirtied)) {\n'
     '\t\t\tfb = plane->state->fb;\n'
     '\t\t\tdrm_framebuffer_get(fb);\n'
     '\t\t}\n'
     '\t\tdrm_modeset_unlock(&plane->mutex);\n'
     '\t}\n'
     '\tif (!fb) {\n'
     '\t\tif (lumia_refresh_fb_id) {\n'
     '\t\t\tpr_info("lumia: periodic refresh of fb%u stopped\\n", lumia_refresh_fb_id);\n'
     '\t\t\tlumia_refresh_fb_id = 0;\n'
     '\t\t}\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tif (fb->base.id != lumia_refresh_fb_id) {\n'
     '\t\tpr_info("lumia: fb%u %ux%u is shown but never gets a dirtyfb: refreshing it at 30 Hz\\n",\n'
     '\t\t\tfb->base.id, fb->width, fb->height);\n'
     '\t\tlumia_refresh_fb_id = fb->base.id;\n'
     '\t}\n'
     '\tdrm_atomic_helper_dirtyfb(fb, NULL, 0, 0, NULL, 0);\n'
     '\tdrm_framebuffer_put(fb);\n'
     '\tstart = jiffies - start;\t/* the commit waited for the frame */\n'
     '\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work, start < period ? period - start : 0);\n'
     '}\n'
     '\n'
     '/* Called on every attach to a command-mode plane: look again in 200 ms (no-op if already queued). */\n'
     'static void lumia_refresh_kick(struct drm_framebuffer *fb)\n'
     '{\n'
     '\tlumia_refresh_dev = fb->dev;\n'
     '\tqueue_delayed_work(system_dfl_wq, &lumia_refresh_work, msecs_to_jiffies(200));\n'
     '}\n')
edit('msm_fb.c',
     '\tstruct msm_framebuffer *msm_fb = to_msm_framebuffer(fb);\n\n\t/* If this fb is not used on any display requiring pixel data to be\n',
     '\tstruct msm_framebuffer *msm_fb = to_msm_framebuffer(fb);\n\n'
     '\tatomic_set(&msm_fb->lumia_dirtied, 1);\t/* Lumia #30 */\n\n'
     '\t/* If this fb is not used on any display requiring pixel data to be\n')
edit('msm_fb.c',
     '\tif (needs_dirtyfb)\n\t\trefcount_inc(&msm_fb->dirtyfb);\n',
     '\tif (needs_dirtyfb)\n\t\trefcount_inc(&msm_fb->dirtyfb);\n'
     '\tif (needs_dirtyfb && lumia_phys_dev)\t/* Lumia #30 */\n\t\tlumia_refresh_kick(fb);\n')

# 31. Adreno 418 (MSM8992 GPU). Upstream knows a405/a420/a430 only. From the vendor (LineageOS bullhead)
#     sources: chip id 0x04010800, 512 KiB GMEM in OCMEM, a420 microcode, VBIF and SP/TP power handling as on
#     the a430. Mesa 22.3 in the image knows no a418, so userspace is told 420 (module parameter lumia_gpu_id).
#     Like the display (#24), the GPU gets physical addresses: the secure world owns the GPU IOMMU's stream
#     mapping too, so the GPU node ("lumia,gpu-phys", no "iommus") gets a pass-through MMU, every GPU buffer is
#     one contiguous block and its GPU address is its physical address. A one-time self-test in hw_init checks
#     that the CP executes the ring from its physical address (a register write, nothing written to memory)
#     and then that a write from the ring lands in a scratch page; any failure keeps the GPU off for the boot.
edit('adreno/a4xx_catalog.c',
     '\t\t.funcs = &a4xx_gpu_funcs,\n\t}\n};\nDECLARE_ADRENO_GPULIST(a4xx);\n',
     '\t\t.funcs = &a4xx_gpu_funcs,\n'
     '\t}, {\n'
     '\t\t/* Lumia #31: Adreno 418 (MSM8992), from the vendor adreno-gpulist.h */\n'
     '\t\t.chip_ids = ADRENO_CHIP_IDS(0x04010800),\n'
     '\t\t.family = ADRENO_4XX,\n'
     '\t\t.revn  = 418,\n'
     '\t\t.fw = {\n'
     '\t\t\t[ADRENO_FW_PM4] = "a420_pm4.fw",\n'
     '\t\t\t[ADRENO_FW_PFP] = "a420_pfp.fw",\n'
     '\t\t},\n'
     '\t\t.gmem  = SZ_512K,\n'
     '\t\t.inactive_period = DRM_MSM_INACTIVE_PERIOD,\n'
     '\t\t.funcs = &a4xx_gpu_funcs,\n'
     '\t}\n};\nDECLARE_ADRENO_GPULIST(a4xx);\n')
edit('adreno/adreno_gpu.h',
     'static inline int adreno_is_a430(const struct adreno_gpu *gpu)\n{\n\treturn adreno_is_revn(gpu, 430);\n}\n',
     'static inline int adreno_is_a430(const struct adreno_gpu *gpu)\n{\n\treturn adreno_is_revn(gpu, 430);\n}\n\n'
     'static inline int adreno_is_a418(const struct adreno_gpu *gpu)\t/* Lumia #31 */\n{\n'
     '\treturn adreno_is_revn(gpu, 418);\n}\n')
edit('msm_gem.h',
     'extern struct device *lumia_phys_dev;\t/* Lumia #24: set when the MDP fetch bypasses the IOMMU */\n',
     'extern struct device *lumia_phys_dev;\t/* Lumia #24: set when the MDP fetch bypasses the IOMMU */\n'
     'extern struct drm_gpuvm *lumia_gpu_phys_vm;\t/* Lumia #31: the GPU VM whose addresses are physical */\n')
# every buffer is contiguous while the GPU runs on physical addresses; only scanout buffers are logged
edit('msm_gem.c',
     '\t\tif (lumia_phys_dev && (msm_obj->flags & MSM_BO_SCANOUT))\t/* Lumia #24 */\n',
     '\t\tif (lumia_phys_dev && (lumia_gpu_phys_vm || (msm_obj->flags & MSM_BO_SCANOUT)))\t/* Lumia #24, #31 */\n')
edit('msm_gem.c',
     '\tDRM_INFO("msm8992: scanout buffer %zu KiB, contiguous at phys %pa (dma %pad)\\n",\n',
     '\tif (msm_obj->flags & MSM_BO_SCANOUT)\t/* Lumia #31: GPU buffers are not logged */\n'
     '\t\tDRM_INFO("msm8992: scanout buffer %zu KiB, contiguous at phys %pa (dma %pad)\\n",\n')
edit('msm_gem.c',
     '\tif (!vma) {\n\t\tvma = msm_gem_vma_new(vm, obj, 0, range_start, range_end);\n',
     '\tif (!vma) {\n'
     '\t\tif (vm && vm == lumia_gpu_phys_vm) {\t/* Lumia #31: GPU address = physical address */\n'
     '\t\t\tstruct page **p;\n'
     '\n'
     '\t\t\tif (to_msm_bo(obj)->madv != MSM_MADV_WILLNEED)\n'
     '\t\t\t\treturn ERR_PTR(-EBUSY);\n'
     '\t\t\tp = get_pages(obj);\n'
     '\t\t\tif (IS_ERR(p))\n'
     '\t\t\t\treturn ERR_CAST(p);\n'
     '\t\t\tif (!to_msm_bo(obj)->lumia_contig) {\n'
     '\t\t\t\tDRM_DEV_ERROR(obj->dev->dev, "msm8992 GPU: a %zu KiB buffer is not one physical block\\n",\n'
     '\t\t\t\t\t      obj->size >> 10);\n'
     '\t\t\t\treturn ERR_PTR(-EINVAL);\n'
     '\t\t\t}\n'
     '\t\t\trange_start = page_to_phys(p[0]);\n'
     '\t\t\trange_end = range_start + obj->size;\n'
     '\t\t}\n'
     '\t\tvma = msm_gem_vma_new(vm, obj, 0, range_start, range_end);\n')

LUMIA_PHYS_VM = r'''
/* Lumia patch #31: the MSM8992 GPU runs on physical addresses (no "iommus" in its node, "lumia,gpu-phys").
 * Every GPU buffer is one contiguous block whose GPU address is its physical address (msm_gem.c), so map and
 * unmap only check that. Without an IOMMU the GPU, and so any GPU client, can reach all physical memory. */
struct drm_gpuvm *lumia_gpu_phys_vm;

static int lumia_gpu_id = 420;
module_param(lumia_gpu_id, int, 0600);
MODULE_PARM_DESC(lumia_gpu_id, "Lumia: GPU id the Adreno 418 reports to userspace (420 or 430; 0 = 418)");

static int lumia_phys_map(struct msm_mmu *mmu, uint64_t iova, struct sg_table *sgt,
			  size_t off, size_t len, int prot)
{
	struct scatterlist *sg;
	phys_addr_t next = 0;
	unsigned int i;

	for_each_sgtable_sg(sgt, sg, i) {
		if (i == 0 ? sg_phys(sg) + off != iova : sg_phys(sg) != next) {
			pr_err_ratelimited("msm8992 GPU: buffer at GPU address 0x%llx is not one block at that physical address\n",
					   iova);
			return -EINVAL;
		}
		next = sg_phys(sg) + sg->length;
	}
	return 0;
}

static int lumia_phys_unmap(struct msm_mmu *mmu, uint64_t iova, size_t len)
{
	return 0;
}

static void lumia_phys_detach(struct msm_mmu *mmu)
{
}

static void lumia_phys_destroy(struct msm_mmu *mmu)
{
	lumia_gpu_phys_vm = NULL;
	kfree(mmu);
}

static const struct msm_mmu_funcs lumia_phys_funcs = {
	.detach = lumia_phys_detach,
	.map = lumia_phys_map,
	.unmap = lumia_phys_unmap,
	.destroy = lumia_phys_destroy,
};

static struct drm_gpuvm *lumia_phys_create_vm(struct msm_gpu *gpu, struct platform_device *pdev)
{
	struct drm_gpuvm *vm;
	struct msm_mmu *mmu;

	mmu = kzalloc(sizeof(*mmu), GFP_KERNEL);
	if (!mmu)
		return ERR_PTR(-ENOMEM);
	msm_mmu_init(mmu, &pdev->dev, &lumia_phys_funcs, MSM_MMU_GPUMMU);
	if (!lumia_phys_dev)
		lumia_phys_dev = &pdev->dev;	/* contiguous blocks: CMA through a device without IOMMU */
	vm = msm_gem_vm_create(gpu->dev, mmu, "gpu", SZ_1M, 0x100000000ULL - SZ_1M, true);
	if (IS_ERR(vm)) {
		lumia_phys_destroy(mmu);
		return vm;
	}
	lumia_gpu_phys_vm = vm;
	DRM_DEV_INFO(&pdev->dev, "msm8992 GPU: no IOMMU, GPU buffers are contiguous and addressed physically\n");
	return vm;
}

struct drm_gpuvm *
adreno_iommu_create_vm(struct msm_gpu *gpu,
'''
edit('adreno/adreno_gpu.c',
     '\nstruct drm_gpuvm *\nadreno_iommu_create_vm(struct msm_gpu *gpu,\n',
     LUMIA_PHYS_VM)
edit('adreno/adreno_gpu.c',
     '\tu64 start, size;\n\n\tmmu = msm_iommu_gpu_new(&pdev->dev, gpu, quirks);\n',
     '\tu64 start, size;\n\n'
     '\tif (of_property_read_bool(pdev->dev.of_node, "lumia,gpu-phys") &&\n'
     '\t    !device_iommu_mapped(&pdev->dev))\t/* Lumia #31 */\n'
     '\t\treturn lumia_phys_create_vm(gpu, pdev);\n\n'
     '\tmmu = msm_iommu_gpu_new(&pdev->dev, gpu, quirks);\n')
edit('adreno/adreno_gpu.c',
     '\tcase MSM_PARAM_GPU_ID:\n\t\t*value = adreno_gpu->info->revn;\n\t\treturn 0;\n',
     '\tcase MSM_PARAM_GPU_ID:\n\t\t*value = adreno_gpu->info->revn;\n'
     '\t\tif (adreno_gpu->info->revn == 418 && lumia_gpu_id)\t/* Lumia #31: Mesa 22 knows no a418 */\n'
     '\t\t\t*value = lumia_gpu_id;\n'
     '\t\treturn 0;\n')
edit('adreno/adreno_gpu.c',
     '\tcase MSM_PARAM_CHIP_ID:\n\t\t*value = adreno_gpu->chip_id;\n',
     '\tcase MSM_PARAM_CHIP_ID:\n\t\t*value = adreno_gpu->chip_id;\n'
     '\t\tif (adreno_gpu->info->revn == 418 && lumia_gpu_id)\t/* Lumia #31 */\n'
     '\t\t\t*value = lumia_gpu_id == 430 ? 0x04030002 : 0x04020000;\n')

# a4xx: the a418 takes the a430 VBIF settings, UCHE ways and SP/TP power handling (vendor a4xx code)
edit('adreno/a4xx_gpu.c',
     '\t} else if (adreno_is_a430(adreno_gpu)) {\n\t\tgpu_write(gpu, REG_A4XX_VBIF_GATE_OFF_WRREQ_EN, 0x00000001);\n',
     '\t} else if (adreno_is_a430(adreno_gpu) || adreno_is_a418(adreno_gpu)) {\t/* Lumia #31 */\n'
     '\t\tgpu_write(gpu, REG_A4XX_VBIF_GATE_OFF_WRREQ_EN, 0x00000001);\n')
edit('adreno/a4xx_gpu.c',
     '\tif (adreno_is_a430(adreno_gpu))\n\t\tgpu_write(gpu, REG_A4XX_UCHE_CACHE_WAYS_VFD, 0x07);\n',
     '\tif (adreno_is_a430(adreno_gpu) || adreno_is_a418(adreno_gpu))\t/* Lumia #31 */\n'
     '\t\tgpu_write(gpu, REG_A4XX_UCHE_CACHE_WAYS_VFD, 0x07);\n')
edit('adreno/a4xx_gpu.c',
     '\tif (adreno_is_a430(adreno_gpu)) {\n'
     '\t\tunsigned int reg;\n'
     '\t\t/* Set the default register values; set SW_COLLAPSE to 0 */\n'
     '\t\tgpu_write(gpu, REG_A4XX_RBBM_POWER_CNTL_IP, 0x778000);\n'
     '\t\tdo {\n'
     '\t\t\tudelay(5);\n'
     '\t\t\treg = gpu_read(gpu, REG_A4XX_RBBM_POWER_STATUS);\n'
     '\t\t} while (!(reg & A4XX_RBBM_POWER_CNTL_IP_SP_TP_PWR_ON));\n'
     '\t}\n',
     '\tif (adreno_is_a430(adreno_gpu) || adreno_is_a418(adreno_gpu)) {\t/* Lumia #31: + a418, bounded wait */\n'
     '\t\tunsigned int reg, n = 0;\n'
     '\t\t/* Set the default register values; set SW_COLLAPSE to 0 */\n'
     '\t\tgpu_write(gpu, REG_A4XX_RBBM_POWER_CNTL_IP, 0x778000);\n'
     '\t\tdo {\n'
     '\t\t\tudelay(5);\n'
     '\t\t\treg = gpu_read(gpu, REG_A4XX_RBBM_POWER_STATUS);\n'
     '\t\t} while (!(reg & A4XX_RBBM_POWER_CNTL_IP_SP_TP_PWR_ON) && ++n < 4000);\n'
     '\t\tif (!(reg & A4XX_RBBM_POWER_CNTL_IP_SP_TP_PWR_ON)) {\n'
     '\t\t\tDRM_DEV_ERROR(&gpu->pdev->dev, "SP/TP power did not come on (RBBM_POWER_STATUS 0x%08x)\\n", reg);\n'
     '\t\t\treturn -ETIMEDOUT;\n'
     '\t\t}\n'
     '\t}\n')
# Upstream sets SW_COLLAPSE on the a430 only after msm_gpu_pm_suspend() has stopped the GPU clocks; a register
# access without its clocks can hang the bus on this SoC. The vendor sets it while the clocks still run.
edit('adreno/a4xx_gpu.c',
     '\tint ret;\n\n\tret = msm_gpu_pm_suspend(gpu);\n',
     '\tint ret;\n\n'
     '\tif (adreno_is_a418(adreno_gpu))\t/* Lumia #31: SW_COLLAPSE while the clocks still run (vendor order) */\n'
     '\t\tgpu_write(gpu, REG_A4XX_RBBM_POWER_CNTL_IP, 0x778001);\n\n'
     '\tret = msm_gpu_pm_suspend(gpu);\n')

LUMIA_SELFTEST = r'''/* Lumia patch #31: the MSM8992 GPU runs on physical addresses (adreno_gpu.c). Before anything else may use it,
 * check once that the CP executes the ring from its physical address (a register write: no memory is written),
 * then that a memory write from the ring lands in the scratch page. A failure is final for this boot. */
static struct drm_gem_object *lumia_st_bo;
static u32 *lumia_st_ptr;
static u64 lumia_st_iova;
static int lumia_st_result = 1;		/* 1 = not run yet, 0 = passed, < 0 = failed */

static int lumia_a4xx_selftest(struct msm_gpu *gpu)
{
	struct msm_ringbuffer *ring = gpu->rb[0];
	struct device *dev = &gpu->pdev->dev;
	const u32 magic1 = 0x4c554d49, magic2 = 0x47505521;
	u32 v = 0;
	int i;

	if (lumia_st_result <= 0)
		return lumia_st_result;
	lumia_st_result = -EIO;		/* final unless both checks pass */

	dev_info(dev, "Lumia GPU self-test: RBBM_HW_VERSION 0x%08x, ring at 0x%llx, scratch page at 0x%llx (physical)\n",
		 gpu_read(gpu, REG_A4XX_RBBM_HW_VERSION), ring->iova, lumia_st_iova);

	/* 1: a register write from the ring */
	gpu_write(gpu, REG_AXXX_CP_SCRATCH_REG0 + 7, 0);
	OUT_PKT0(ring, REG_AXXX_CP_SCRATCH_REG0 + 7, 1);
	OUT_RING(ring, magic1);
	adreno_flush(gpu, ring, REG_A4XX_CP_RB_WPTR);
	if (!a4xx_idle(gpu)) {
		dev_err(dev, "Lumia GPU self-test 1 FAILED: the CP did not drain the ring (rptr 0x%x); the GPU stays off\n",
			gpu_read(gpu, REG_A4XX_CP_RB_RPTR));
		return lumia_st_result;
	}
	v = gpu_read(gpu, REG_AXXX_CP_SCRATCH_REG0 + 7);
	if (v != magic1) {
		dev_err(dev, "Lumia GPU self-test 1 FAILED: scratch register 0x%08x, expected 0x%08x: the CP does not see the ring at its physical address; the GPU stays off\n",
			v, magic1);
		return lumia_st_result;
	}
	dev_info(dev, "Lumia GPU self-test 1 passed: the CP executes the ring from its physical address\n");

	/* 2: a memory write from the ring into the scratch page (word 1 must stay untouched) */
	WRITE_ONCE(lumia_st_ptr[0], 0);
	WRITE_ONCE(lumia_st_ptr[1], 0x12345678);
	wmb();
	OUT_PKT3(ring, CP_MEM_WRITE, 2);
	OUT_RING(ring, lower_32_bits(lumia_st_iova));
	OUT_RING(ring, magic2);
	OUT_PKT3(ring, CP_WAIT_FOR_IDLE, 1);
	OUT_RING(ring, 0x00000000);
	adreno_flush(gpu, ring, REG_A4XX_CP_RB_WPTR);
	if (!a4xx_idle(gpu)) {
		dev_err(dev, "Lumia GPU self-test 2 FAILED: the CP did not finish the memory write; the GPU stays off\n");
		return lumia_st_result;
	}
	for (i = 0; i < 100; i++) {
		rmb();
		v = READ_ONCE(lumia_st_ptr[0]);
		if (v == magic2)
			break;
		udelay(100);
	}
	if (v != magic2 || READ_ONCE(lumia_st_ptr[1]) != 0x12345678) {
		dev_err(dev, "Lumia GPU self-test 2 FAILED: scratch page holds 0x%08x 0x%08x, expected 0x%08x 0x12345678; the GPU stays off\n",
			v, READ_ONCE(lumia_st_ptr[1]), magic2);
		return lumia_st_result;
	}
	dev_info(dev, "Lumia GPU self-test 2 passed: GPU memory writes land at their physical address\n");
	lumia_st_result = 0;
	return 0;
}

static int a4xx_hw_init(struct msm_gpu *gpu)
'''
edit('adreno/a4xx_gpu.c', 'static int a4xx_hw_init(struct msm_gpu *gpu)\n', LUMIA_SELFTEST)
edit('adreno/a4xx_gpu.c',
     '\tuint32_t *ptr, len;\n\tint i, ret;\n\n\tif (adreno_is_a405(adreno_gpu)) {\n',
     '\tuint32_t *ptr, len;\n\tint i, ret;\n\n'
     '\tif (lumia_st_result < 0)\t/* Lumia #31: the self-test failed, the GPU stays off */\n'
     '\t\treturn lumia_st_result;\n\n'
     '\tif (adreno_is_a405(adreno_gpu)) {\n')
edit('adreno/a4xx_gpu.c',
     '\treturn a4xx_me_init(gpu) ? 0 : -EINVAL;\n}\n',
     '\tif (!a4xx_me_init(gpu)) {\n'
     '\t\tif (lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm) {\t/* Lumia #31 */\n'
     '\t\t\tlumia_st_result = -EIO;\n'
     '\t\t\tDRM_DEV_ERROR(&gpu->pdev->dev, "Lumia GPU: CP init (ME_INIT) did not complete; the GPU stays off\\n");\n'
     '\t\t}\n'
     '\t\treturn -EINVAL;\n'
     '\t}\n'
     '\tif (lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm)\t/* Lumia #31 */\n'
     '\t\treturn lumia_a4xx_selftest(gpu);\n'
     '\treturn 0;\n}\n')
edit('adreno/a4xx_gpu.c',
     '\tadreno_gpu->uche_trap_base = 0xffff0000ffff0000ull;\n',
     '\tadreno_gpu->uche_trap_base = 0xffff0000ffff0000ull;\n\n'
     '\tif (lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm && !lumia_st_bo) {\t/* Lumia #31: self-test page */\n'
     '\t\tlumia_st_ptr = msm_gem_kernel_new(dev, PAGE_SIZE, MSM_BO_WC, gpu->vm, &lumia_st_bo, &lumia_st_iova);\n'
     '\t\tif (IS_ERR(lumia_st_ptr)) {\n'
     '\t\t\tret = PTR_ERR(lumia_st_ptr);\n'
     '\t\t\tlumia_st_ptr = NULL;\n'
     '\t\t\tlumia_st_bo = NULL;\n'
     '\t\t\tgoto fail;\n'
     '\t\t}\n'
     '\t}\n')
edit('adreno/a4xx_gpu.c',
     '\tDBG("%s", gpu->name);\n\n\tadreno_gpu_cleanup(adreno_gpu);\n',
     '\tDBG("%s", gpu->name);\n\n'
     '\tif (lumia_st_bo) {\t/* Lumia #31 */\n'
     '\t\tmsm_gem_kernel_put(lumia_st_bo, gpu->vm);\n'
     '\t\tlumia_st_bo = NULL;\n'
     '\t\tlumia_st_ptr = NULL;\n'
     '\t}\n\n'
     '\tadreno_gpu_cleanup(adreno_gpu);\n')

# 32. Diagnostic. GPU test 1 reset the whole phone (no panic: a secure-world or PMIC reset) somewhere between
#     the GPU power-up and the first ring fetch; nothing after "opening the render node" reached the log.
#     Stepwise power-up: lumia_gpu_stop=N runs up to step N, logs the GPU status registers and stops with
#     -EAGAIN (the next open tries again); 0 = everything. 1 rails and clocks (no register touched),
#     2 first register reads, 3 SP/TP power-up, 4 VBIF/clock gating/protection, 5 ring registers and
#     microcode (ME halted), 6 micro engine running with an empty ring; 0 adds ME_INIT (first memory fetch)
#     and the self-test. SW_COLLAPSE on suspend only if SP/TP was powered (step 1/2 touch no register).
edit('adreno/a4xx_gpu.c',
     'static int lumia_st_result = 1;\t\t/* 1 = not run yet, 0 = passed, < 0 = failed */\n',
     'static int lumia_st_result = 1;\t\t/* 1 = not run yet, 0 = passed, < 0 = failed */\n'
     '\n'
     'static int lumia_gpu_stop;\t/* Lumia #32 */\n'
     'module_param(lumia_gpu_stop, int, 0600);\n'
     'MODULE_PARM_DESC(lumia_gpu_stop, "Lumia: stop the GPU power-up after step N, for diagnosis (0 = full power-up)");\n'
     'static bool lumia_sptp_on;\n'
     '\n'
     'static void lumia_gpu_regs(struct msm_gpu *gpu, const char *what)\n'
     '{\n'
     '\tdev_info(&gpu->pdev->dev, "Lumia GPU %s: core clock %lu Hz, RBBM_HW_VERSION 0x%08x RBBM_STATUS 0x%08x "\n'
     '\t\t "RBBM_POWER_STATUS 0x%08x RBBM_INT_0_STATUS 0x%08x CP_HW_FAULT 0x%08x AHB_ERROR_STATUS 0x%08x\\n", what,\n'
     '\t\t gpu->core_clk ? clk_get_rate(gpu->core_clk) : 0,\n'
     '\t\t gpu_read(gpu, REG_A4XX_RBBM_HW_VERSION), gpu_read(gpu, REG_A4XX_RBBM_STATUS),\n'
     '\t\t gpu_read(gpu, REG_A4XX_RBBM_POWER_STATUS), gpu_read(gpu, REG_A4XX_RBBM_INT_0_STATUS),\n'
     '\t\t gpu_read(gpu, REG_A4XX_CP_HW_FAULT), gpu_read(gpu, REG_A4XX_RBBM_AHB_ERROR_STATUS));\n'
     '}\n')
edit('adreno/a4xx_gpu.c',
     '\tif (adreno_is_a430(adreno_gpu) || adreno_is_a418(adreno_gpu)) {\t/* Lumia #31: + a418, bounded wait */\n',
     '\tif (adreno_is_a418(adreno_gpu))\t/* Lumia #32 */\n'
     '\t\tlumia_sptp_on = false;\n'
     '\tif (adreno_is_a418(adreno_gpu) && (lumia_gpu_stop == 1 || lumia_gpu_stop == 2)) {\n'
     '\t\tdev_info(&gpu->pdev->dev, "Lumia GPU step 1: rails and clocks on (core clock %lu Hz), no GPU register touched\\n",\n'
     '\t\t\t gpu->core_clk ? clk_get_rate(gpu->core_clk) : 0);\n'
     '\t\treturn 0;\n'
     '\t}\n'
     '\tif (adreno_is_a430(adreno_gpu) || adreno_is_a418(adreno_gpu)) {\t/* Lumia #31: + a418, bounded wait */\n')
edit('adreno/a4xx_gpu.c',
     '\t\t\treturn -ETIMEDOUT;\n\t\t}\n\t}\n',
     '\t\t\treturn -ETIMEDOUT;\n\t\t}\n\t\tlumia_sptp_on = true;\t/* Lumia #32 */\n\t}\n')
edit('adreno/a4xx_gpu.c',
     '\tif (adreno_is_a418(adreno_gpu))\t/* Lumia #31: SW_COLLAPSE while the clocks still run (vendor order) */\n'
     '\t\tgpu_write(gpu, REG_A4XX_RBBM_POWER_CNTL_IP, 0x778001);\n',
     '\tif (adreno_is_a418(adreno_gpu) && lumia_sptp_on) {\t/* Lumia #31/#32: SW_COLLAPSE while the clocks run */\n'
     '\t\tgpu_write(gpu, REG_A4XX_RBBM_POWER_CNTL_IP, 0x778001);\n'
     '\t\tlumia_sptp_on = false;\n'
     '\t}\n')
edit('adreno/a4xx_gpu.c',
     '\tif (lumia_st_result < 0)\t/* Lumia #31: the self-test failed, the GPU stays off */\n\t\treturn lumia_st_result;\n',
     '\tif (lumia_st_result < 0)\t/* Lumia #31: the self-test failed, the GPU stays off */\n\t\treturn lumia_st_result;\n'
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop >= 1 && lumia_gpu_stop <= 3) {\t/* Lumia #32 */\n'
     '\t\tif (lumia_gpu_stop == 1)\n'
     '\t\t\treturn -EAGAIN;\t/* logged in a4xx_pm_resume; no register touched */\n'
     '\t\tlumia_gpu_regs(gpu, lumia_gpu_stop == 2 ? "step 2 (first register reads, SP/TP off)" :\n'
     '\t\t\t       "step 3 (SP/TP powered)");\n'
     '\t\treturn -EAGAIN;\n'
     '\t}\n')
edit('adreno/a4xx_gpu.c',
     '\tret = adreno_hw_init(gpu);\n\tif (ret)\n\t\treturn ret;\n',
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop == 4) {\t/* Lumia #32 */\n'
     '\t\tlumia_gpu_regs(gpu, "step 4 (VBIF, clock gating, protection set)");\n'
     '\t\treturn -EAGAIN;\n'
     '\t}\n\n'
     '\tret = adreno_hw_init(gpu);\n\tif (ret)\n\t\treturn ret;\n')
edit('adreno/a4xx_gpu.c',
     '\t/* clear ME_HALT to start micro engine */\n\tgpu_write(gpu, REG_A4XX_CP_ME_CNTL, 0);\n\n\tif (!a4xx_me_init(gpu)) {\n',
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop == 5) {\t/* Lumia #32 */\n'
     '\t\tlumia_gpu_regs(gpu, "step 5 (ring registers set, microcode loaded, ME halted)");\n'
     '\t\treturn -EAGAIN;\n'
     '\t}\n\n'
     '\t/* clear ME_HALT to start micro engine */\n\tgpu_write(gpu, REG_A4XX_CP_ME_CNTL, 0);\n\n'
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop == 6) {\t/* Lumia #32 */\n'
     '\t\tmsleep(20);\n'
     '\t\tlumia_gpu_regs(gpu, "step 6 (micro engine running, ring empty)");\n'
     '\t\treturn -EAGAIN;\n'
     '\t}\n\n'
     '\tif (!a4xx_me_init(gpu)) {\n')

# 33. msm8992: the GPU core clock is the RPM's gfx3d_clk_src. GPU test 2: the RPM answered two switch-ons and
#     two switch-offs, then nothing (every later request timed out after 5 s). Prepare the core clock once,
#     set its rate once and keep it prepared, so a GPU power-up or power-down sends nothing to the RPM (the
#     GPU is still clock-gated by its mmcc branch and its GDSC collapses while suspended). The rate is set
#     after the prepare: the RPM clock driver ignores a rate set while the clock is off, so tests 1 and 2 ran
#     the GPU at the RPM's maximum (INT_MAX request). Diagnostic: writing msm.lumia_rpm_probe sends one RPM
#     request (the same kHz, 1 Hz apart for the clock framework) and logs whether and when the RPM answered.
edit('msm_gpu.c',
     '#include <linux/utsname.h>\n',
     '#include <linux/utsname.h>\n#include <linux/of.h>\n#include <linux/moduleparam.h>\n')
edit('msm_gpu.c',
     'static int enable_clk(struct msm_gpu *gpu)\n{\n\tif (gpu->core_clk && gpu->fast_rate)\n\t\tdev_pm_opp_set_rate(&gpu->pdev->dev, gpu->fast_rate);\n',
     'static bool lumia_core_held;\t/* Lumia #33 */\n'
     'static struct msm_gpu *lumia_held_gpu;\n'
     '\n'
     'static int lumia_rpm_probe_set(const char *val, const struct kernel_param *kp)\n'
     '{\n'
     '\tstruct msm_gpu *gpu = READ_ONCE(lumia_held_gpu);\n'
     '\tunsigned long rate;\n'
     '\tktime_t t;\n'
     '\tint ret;\n'
     '\n'
     '\tif (!gpu)\n'
     '\t\treturn -ENODEV;\n'
     '\trate = clk_get_rate(gpu->core_clk);\n'
     '\trate = (rate & 1) ? rate + 1 : rate - 1;\t/* the same kHz for the RPM */\n'
     '\tt = ktime_get();\n'
     '\tret = clk_set_rate(gpu->core_clk, rate);\n'
     '\tdev_info(&gpu->pdev->dev, "Lumia RPM probe: %s (%d) after %lld ms, core clock %lu Hz\\n",\n'
     '\t\t ret ? "the RPM did NOT answer" : "the RPM answered", ret, ktime_ms_delta(ktime_get(), t),\n'
     '\t\t clk_get_rate(gpu->core_clk));\n'
     '\treturn 0;\n'
     '}\n'
     '\n'
     'static const struct kernel_param_ops lumia_rpm_probe_ops = { .set = lumia_rpm_probe_set };\n'
     'module_param_cb(lumia_rpm_probe, &lumia_rpm_probe_ops, NULL, 0200);\n'
     'MODULE_PARM_DESC(lumia_rpm_probe, "Lumia: send one RPM request (GPU core clock) and log the answer");\n'
     '\n'
     'static int enable_clk(struct msm_gpu *gpu)\n{\n'
     '\tif (gpu->core_clk && of_property_read_bool(gpu->pdev->dev.of_node, "lumia,gpu-phys")) {\n'
     '\t\tif (!lumia_core_held) {\t/* Lumia #33: RPM requests for the core clock only here, once */\n'
     '\t\t\tint ret = clk_prepare(gpu->core_clk);\n'
     '\n'
     '\t\t\tif (ret) {\n'
     '\t\t\t\tdev_err(&gpu->pdev->dev, "Lumia GPU: the RPM did not switch the core clock on: %d\\n", ret);\n'
     '\t\t\t\treturn ret;\n'
     '\t\t\t}\n'
     '\t\t\tlumia_core_held = true;\n'
     '\t\t\tret = gpu->fast_rate ? dev_pm_opp_set_rate(&gpu->pdev->dev, gpu->fast_rate) : 0;\n'
     '\t\t\tWRITE_ONCE(lumia_held_gpu, gpu);\n'
     '\t\t\tdev_info(&gpu->pdev->dev, "Lumia GPU: core clock on and held (no more RPM requests), %lu Hz (rate set: %d)\\n",\n'
     '\t\t\t\t clk_get_rate(gpu->core_clk), ret);\n'
     '\t\t}\n'
     '\t} else if (gpu->core_clk && gpu->fast_rate)\n'
     '\t\tdev_pm_opp_set_rate(&gpu->pdev->dev, gpu->fast_rate);\n')
edit('msm_gpu.c',
     '\tif (gpu->core_clk)\n\t\tdev_pm_opp_set_rate(&gpu->pdev->dev, 27000000);\n',
     '\tif (gpu->core_clk && !lumia_core_held)\t/* Lumia #33: no RPM request while held */\n'
     '\t\tdev_pm_opp_set_rate(&gpu->pdev->dev, 27000000);\n')

# 34. GPU test 3d: steps 1-6 passed (rails, clocks, registers, SP/TP, VBIF, microcode, micro engine running) and
#     the phone reset at ME_INIT, the GPU's first memory access. The GPU SMMU (0xfdb10000, TrustZone id 18, as
#     msm-iommu-v1 like the MDP's) lies in the GPU's power domain and loses its secure configuration whenever
#     the GPU collapses; the vendor kernel (kgsl via msm_iommu) and upstream qcom_iommu (on every resume) ask
#     TrustZone to restore it before the GPU touches memory. Physical-address mode (#31) never did. Now every
#     GPU power-up (hw_init) calls restore_sec_cfg(18, 0) first, and the CP is only started when that worked
#     and context banks 0 (user) and 1 (priv) do not translate (SCTLR.M = 0), so physical addresses pass
#     through. Context banks 0/1 are read (kgsl programs them from the non-secure side); the SMMU's global
#     space is not (it is secure; reading the MDP's hung the bus). Their registers are logged at step 6 and
#     after the self-test (fault status of the first memory accesses).
#     GPU test 4: restore_sec_cfg(18, 0) = -22 on this phone, and the guard kept the CP stopped.
#     GPU test 5 used id 2, from a wrong reading of the Lumia TrustZone (RM-1104 FFU, GPT partition 21,
#     read-only): its internal SMMU array (0 = venus, 1 = MDP, 2 = GPU 0xfdb10000) is NOT the SCM device-id
#     space. The restore_sec_cfg handler (MP command 2, TZ 0x06d0e9f4) takes the standard Qualcomm ids 0..20;
#     18 is the GPU (it maps 18 to array entry 2 and writes 2 to 0xfdb3c000 on success), and 2 is the ADSP's
#     LPASS QDSP IOMMU (vendor DT). restore_sec_cfg(2, 0) also returned -22, and afterwards reading the GPU
#     context-bank registers in the guard raised a synchronous external abort (kernel oops; reset on reboot).
#     Why 18 fails: id 18 runs XPU setup, VMIDMT setup, then the SMMU step (TZ 0x06d20bd4). When the GPU SMMU
#     has lost its state, that step needs TrustZone's secure page-table pool and returns -15 (Linux: -22)
#     while the pool is not initialised (TZ word 0x06d6d9a0, written only by MP command 4,
#     IOMMU_SECURE_PTBL_INIT). The handler ignores -15 only for the MDP (id 1), which has no secure context.
#     Upstream qcom_iommu sets the pool up once (qcom_iommu_sec_ptbl_init) for an IOMMU with a secure context;
#     the GPU SMMU has one (context 2, SID 2), and nothing on this phone set the pool up. So now, once per
#     module load before the first restore: MP command 3 (pool size; TZ wants 0x1a000 + 0xb000 = 0x25000)
#     and command 4 with page-aligned DDR from dma_alloc_attrs (TZ checks the range, locks it against the
#     non-secure side and zeroes it). That memory belongs to TrustZone from then on and is never freed, also
#     not on failure. The id is 18 again, and the guard never reads the SMMU after a failed restore.
edit('adreno/a4xx_gpu.c',
     '#include "a4xx_gpu.h"\n',
     '#include "a4xx_gpu.h"\n#include <linux/firmware/qcom/qcom_scm.h>\t/* Lumia #34 */\n'
     '#include <linux/dma-mapping.h>\n#include <linux/sizes.h>\n')
edit('adreno/a4xx_gpu.c',
     '\t\t gpu_read(gpu, REG_A4XX_CP_HW_FAULT), gpu_read(gpu, REG_A4XX_RBBM_AHB_ERROR_STATUS));\n}\n',
     '\t\t gpu_read(gpu, REG_A4XX_CP_HW_FAULT), gpu_read(gpu, REG_A4XX_RBBM_AHB_ERROR_STATUS));\n}\n'
     '\n'
     'static int lumia_gpu_sec_id = 18;\t/* Lumia #34: the GPU SMMU (Qualcomm SCM device id, as in the vendor DT) */\n'
     'module_param(lumia_gpu_sec_id, int, 0400);\n'
     'MODULE_PARM_DESC(lumia_gpu_sec_id, "Lumia: TrustZone id of the GPU SMMU, restored on every GPU power-up (-1 = none)");\n'
     'static int lumia_sec_result = 1;\t/* last restore_sec_cfg result; 1 = not called */\n'
     'static int lumia_ptbl_result = 1;\t/* secure page-table pool setup result; 1 = not tried */\n'
     '\n'
     '/* GPU SMMU context banks 0 (user) and 1 (priv) only: 0xfdb18000/0xfdb19000, inside the GPU register space */\n'
     'static u32 lumia_smmu_cb(struct msm_gpu *gpu, int cb, u32 off)\n'
     '{\n'
     '\treturn readl(gpu->mmio + 0x18000 + cb * 0x1000 + off);\n'
     '}\n'
     '\n'
     'static void lumia_gpu_smmu(struct msm_gpu *gpu, const char *what)\n'
     '{\n'
     '\tstatic const char * const name[] = { "user", "priv" };\n'
     '\tint cb;\n'
     '\n'
     '\tfor (cb = 0; cb < 2; cb++)\n'
     '\t\tdev_info(&gpu->pdev->dev, "Lumia GPU SMMU %s: CB%d (%s) SCTLR 0x%08x TTBR0 0x%08x%08x TTBCR 0x%08x "\n'
     '\t\t\t "CONTEXTIDR 0x%08x FSR 0x%08x FAR 0x%08x%08x FSYNR0 0x%08x\\n", what, cb, name[cb],\n'
     '\t\t\t lumia_smmu_cb(gpu, cb, 0x00), lumia_smmu_cb(gpu, cb, 0x24), lumia_smmu_cb(gpu, cb, 0x20),\n'
     '\t\t\t lumia_smmu_cb(gpu, cb, 0x30), lumia_smmu_cb(gpu, cb, 0x34), lumia_smmu_cb(gpu, cb, 0x58),\n'
     '\t\t\t lumia_smmu_cb(gpu, cb, 0x64), lumia_smmu_cb(gpu, cb, 0x60), lumia_smmu_cb(gpu, cb, 0x68));\n'
     '}\n'
     '\n'
     '/*\n'
     ' * TrustZone\'s secure page-table pool, needed to restore the GPU SMMU (its context 2 is secure). Set up\n'
     ' * once, as upstream qcom_iommu_sec_ptbl_init() does. Once handed to TrustZone the memory is locked\n'
     ' * against Linux and is never freed, also not on failure (TrustZone may have locked part of it).\n'
     ' */\n'
     'static void lumia_gpu_sec_ptbl(struct device *dev)\n'
     '{\n'
     '\tsize_t psize = 0;\n'
     '\tdma_addr_t paddr;\n'
     '\tvoid *cpu;\n'
     '\tint ret;\n'
     '\n'
     '\tif (lumia_ptbl_result != 1)\n'
     '\t\treturn;\n'
     '\tret = qcom_scm_iommu_secure_ptbl_size(0, &psize);\n'
     '\tdev_info(dev, "Lumia GPU SMMU: TrustZone secure page-table pool size 0x%zx (%d)\\n", psize, ret);\n'
     '\tif (ret || psize < SZ_4K || psize > SZ_1M) {\n'
     '\t\tlumia_ptbl_result = ret ? ret : -EINVAL;\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tcpu = dma_alloc_attrs(dev, psize, &paddr, GFP_KERNEL, DMA_ATTR_NO_KERNEL_MAPPING);\n'
     '\tif (!cpu) {\n'
     '\t\tlumia_ptbl_result = -ENOMEM;\n'
     '\t\tdev_err(dev, "Lumia GPU SMMU: no memory for the secure page-table pool\\n");\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tif ((paddr & (SZ_4K - 1)) || paddr + psize > SZ_4G) {\t/* TrustZone takes a 32-bit, page-aligned address */\n'
     '\t\tdma_free_attrs(dev, psize, cpu, paddr, DMA_ATTR_NO_KERNEL_MAPPING);\n'
     '\t\tlumia_ptbl_result = -ERANGE;\n'
     '\t\tdev_err(dev, "Lumia GPU SMMU: pool memory at %pad is unusable for TrustZone\\n", &paddr);\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tlumia_ptbl_result = qcom_scm_iommu_secure_ptbl_init(paddr, psize, 0);\n'
     '\tdev_info(dev, "Lumia GPU SMMU: TrustZone secure page-table pool at %pad, 0x%zx bytes = %d (TrustZone keeps it)\\n",\n'
     '\t\t &paddr, psize, lumia_ptbl_result);\n'
     '}\n'
     '\n'
     'static void lumia_gpu_restore_sec(struct msm_gpu *gpu)\n'
     '{\n'
     '\tstruct device *dev = &gpu->pdev->dev;\n'
     '\n'
     '\tif (lumia_gpu_sec_id < 0) {\n'
     '\t\tlumia_sec_result = -ENOENT;\n'
     '\t\tdev_info(dev, "Lumia GPU SMMU: no TrustZone restore (lumia_gpu_sec_id < 0)\\n");\n'
     '\t} else if (!qcom_scm_is_available() || !qcom_scm_restore_sec_cfg_available()) {\n'
     '\t\tlumia_sec_result = -EOPNOTSUPP;\n'
     '\t\tdev_err(dev, "Lumia GPU SMMU: TrustZone offers no restore_sec_cfg call\\n");\n'
     '\t} else {\n'
     '\t\tlumia_gpu_sec_ptbl(dev);\n'
     '\t\tlumia_sec_result = qcom_scm_restore_sec_cfg(lumia_gpu_sec_id, 0);\n'
     '\t\tdev_info(dev, "Lumia GPU SMMU: TrustZone restore_sec_cfg(%d, 0) = %d\\n", lumia_gpu_sec_id, lumia_sec_result);\n'
     '\t}\n'
     '}\n')
edit('adreno/a4xx_gpu.c',
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop >= 1 && lumia_gpu_stop <= 3) {\t/* Lumia #32 */\n',
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop != 1 &&\n'
     '\t    lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm)\t/* Lumia #34: before any GPU memory access */\n'
     '\t\tlumia_gpu_restore_sec(gpu);\n'
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop >= 1 && lumia_gpu_stop <= 3) {\t/* Lumia #32 */\n')
edit('adreno/a4xx_gpu.c',
     '\t/* clear ME_HALT to start micro engine */\n',
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm) {\t/* Lumia #34 */\n'
     '\t\tu32 s0, s1;\n'
     '\n'
     '\t\tif (lumia_sec_result) {\t/* no SMMU access after a failed restore: test 5 aborted on it */\n'
     '\t\t\tlumia_st_result = -EIO;\n'
     '\t\t\tDRM_DEV_ERROR(&gpu->pdev->dev, "Lumia GPU: the SMMU is not set up for physical addresses "\n'
     '\t\t\t\t      "(restore_sec_cfg %d, pool %d); the CP is not started, the GPU stays off\\n",\n'
     '\t\t\t\t      lumia_sec_result, lumia_ptbl_result);\n'
     '\t\t\treturn -EIO;\n'
     '\t\t}\n'
     '\t\ts0 = lumia_smmu_cb(gpu, 0, 0);\n'
     '\t\ts1 = lumia_smmu_cb(gpu, 1, 0);\n'
     '\t\tif ((s0 & 1) || (s1 & 1)) {\n'
     '\t\t\tlumia_st_result = -EIO;\n'
     '\t\t\tDRM_DEV_ERROR(&gpu->pdev->dev, "Lumia GPU: the SMMU is not set up for physical addresses "\n'
     '\t\t\t\t      "(context banks translate: CB0 SCTLR 0x%08x, CB1 SCTLR 0x%08x); the CP is not started, the GPU stays off\\n",\n'
     '\t\t\t\t      s0, s1);\n'
     '\t\t\treturn -EIO;\n'
     '\t\t}\n'
     '\t\tdev_info(&gpu->pdev->dev, "Lumia GPU SMMU: restored, context banks 0/1 not translating "\n'
     '\t\t\t "(SCTLR 0x%08x/0x%08x): starting the CP\\n", s0, s1);\n'
     '\t}\n\n'
     '\t/* clear ME_HALT to start micro engine */\n')
edit('adreno/a4xx_gpu.c',
     '\t\tlumia_gpu_regs(gpu, "step 6 (micro engine running, ring empty)");\n',
     '\t\tlumia_gpu_regs(gpu, "step 6 (micro engine running, ring empty)");\n'
     '\t\tlumia_gpu_smmu(gpu, "at step 6");\t/* Lumia #34 */\n')
edit('adreno/a4xx_gpu.c',
     '\t\t\tDRM_DEV_ERROR(&gpu->pdev->dev, "Lumia GPU: CP init (ME_INIT) did not complete; the GPU stays off\\n");\n',
     '\t\t\tDRM_DEV_ERROR(&gpu->pdev->dev, "Lumia GPU: CP init (ME_INIT) did not complete; the GPU stays off\\n");\n'
     '\t\t\tlumia_gpu_regs(gpu, "after the failed ME_INIT");\t/* Lumia #34 */\n'
     '\t\t\tlumia_gpu_smmu(gpu, "after the failed ME_INIT");\n')
edit('adreno/a4xx_gpu.c',
     '\tif (lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm)\t/* Lumia #31 */\n'
     '\t\treturn lumia_a4xx_selftest(gpu);\n'
     '\treturn 0;\n}\n',
     '\tif (lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm) {\t/* Lumia #31 */\n'
     '\t\tbool first = lumia_st_result > 0;\n'
     '\n'
     '\t\tret = lumia_a4xx_selftest(gpu);\n'
     '\t\tif (first)\t/* Lumia #34: fault status of the first GPU memory accesses */\n'
     '\t\t\tlumia_gpu_smmu(gpu, ret ? "after the failed self-test" : "after the self-test");\n'
     '\t\treturn ret;\n'
     '\t}\n'
     '\treturn 0;\n}\n')

# 35. Panel test 1 (2026-12-15): DCS commands sent while the desktop runs never leave (cmd dma tx failed,
#     -110 on DSI1, every 0x51 and 0x28); the same commands sent before the first kickoff, or inside the rotation
#     modeset (sleep in, full DSI setup, sleep out), all went out. Upstream leaves MDP/DMA ordering as a TODO in
#     msm_dsi_host_xfer_prepare ("make sure dsi_cmd_mdp is idle"); the vendor driver waits for the MDP to finish
#     before every command transfer. Panel test 2: not sufficient (the first command found both hosts idle and
#     still never left; BLOCK_DMA_WITHIN_FRAME is already off on these hosts, see the TRIG_CTRL edit above).
#     On the hosts marked lumia,no-te: while a DCS transfer runs, DPU holds new frame kickoffs (up to 400 ms),
#     and the transfer starts once the frame in flight has left the DSI (CMD_MODE_MDP_BUSY clear, up to 100 ms).
edit('msm_drv.h',
     'struct msm_drm_private {\n',
     '/* Lumia #35: DCS transfers in flight on a command-mode host; DPU holds kickoffs while non-zero */\n'
     'extern atomic_t msm_lumia_dcs_hold;\n'
     'extern wait_queue_head_t msm_lumia_dcs_wq;\n\n'
     'struct msm_drm_private {\n')
edit('dsi/dsi_manager.c',
     'int msm_dsi_manager_cmd_xfer(int id, const struct mipi_dsi_msg *msg)\n{\n'
     '\tstruct msm_dsi *msm_dsi = dsi_mgr_get_dsi(id);\n',
     'atomic_t msm_lumia_dcs_hold = ATOMIC_INIT(0);\t/* Lumia #35 */\n'
     'DECLARE_WAIT_QUEUE_HEAD(msm_lumia_dcs_wq);\n\n'
     'static int lumia_dsi_cmd_xfer(int id, const struct mipi_dsi_msg *msg);\n\n'
     'int msm_dsi_manager_cmd_xfer(int id, const struct mipi_dsi_msg *msg)\n{\n'
     '\tstruct msm_dsi *msm_dsi = dsi_mgr_get_dsi(id);\n'
     '\tint ret;\n'
     '\n'
     '\tif (!msm_dsi || !of_property_read_bool(msm_dsi->pdev->dev.of_node, "lumia,no-te"))\n'
     '\t\treturn lumia_dsi_cmd_xfer(id, msg);\n'
     '\t/* Lumia #35: no new frame starts until this transfer is done */\n'
     '\tatomic_inc(&msm_lumia_dcs_hold);\n'
     '\tret = lumia_dsi_cmd_xfer(id, msg);\n'
     '\tif (atomic_dec_and_test(&msm_lumia_dcs_hold))\n'
     '\t\twake_up_all(&msm_lumia_dcs_wq);\n'
     '\treturn ret;\n'
     '}\n\n'
     'static int lumia_dsi_cmd_xfer(int id, const struct mipi_dsi_msg *msg)\n{\n'
     '\tstruct msm_dsi *msm_dsi = dsi_mgr_get_dsi(id);\n')
edit('dsi/dsi_host.c',
     '\tpm_runtime_get_sync(&msm_host->pdev->dev);\n'
     '\tcfg_hnd->ops->link_clk_set_rate(msm_host);\n'
     '\tcfg_hnd->ops->link_clk_enable(msm_host);\n',
     '\tpm_runtime_get_sync(&msm_host->pdev->dev);\n'
     '\tcfg_hnd->ops->link_clk_set_rate(msm_host);\n'
     '\tcfg_hnd->ops->link_clk_enable(msm_host);\n'
     '\n'
     '\t/* Lumia #35: kickoffs are held (msm_dsi_manager_cmd_xfer); let the frame in flight leave first */\n'
     '\tif (!(msm_host->mode_flags & MIPI_DSI_MODE_VIDEO) && msm_host->enabled &&\n'
     '\t    of_property_read_bool(msm_host->pdev->dev.of_node, "lumia,no-te")) {\n'
     '\t\tint us = 0;\n'
     '\n'
     '\t\twhile ((dsi_read(msm_host, REG_DSI_STATUS0) & DSI_STATUS0_CMD_MODE_MDP_BUSY) && us < 100000) {\n'
     '\t\t\tusleep_range(500, 1000);\n'
     '\t\t\tus += 1000;\n'
     '\t\t}\n'
     '\t\tif (us >= 100000)\n'
     '\t\t\tpr_warn_ratelimited("msm8992: DSI%d MDP still busy after 100 ms; sending the command anyway\\n",\n'
     '\t\t\t\t\t    msm_host->id);\n'
     '\t}\n')
edit('disp/dpu1/dpu_encoder.c',
     '\t/* All phys encs are ready to go, trigger the kickoff */\n'
     '\t_dpu_encoder_kickoff_phys(dpu_enc);\n',
     '\t/* Lumia #35: a DCS transfer is in flight on the command-mode DSI: start no frame until it is done */\n'
     '\tif (dpu_enc->cur_master && dpu_enc->cur_master->dpu_kms->catalog == &dpu_msm8992_cfg &&\n'
     '\t    atomic_read(&msm_lumia_dcs_hold) &&\n'
     '\t    !wait_event_timeout(msm_lumia_dcs_wq, !atomic_read(&msm_lumia_dcs_hold), msecs_to_jiffies(400)))\n'
     '\t\tpr_warn_ratelimited("msm8992: kickoff held 400 ms by a DCS transfer; starting the frame\\n");\n'
     '\n'
     '\t/* All phys encs are ready to go, trigger the kickoff */\n'
     '\t_dpu_encoder_kickoff_phys(dpu_enc);\n')

# 36. Panel tests 1/2: the DSI command DMA read its packet from DMA_BASE 0x80001000, the command buffer's IOVA
#     (first page of the 0x80000000 kms address space). Like the pipes (#24), the MSM8992 DSI DMA bypasses the
#     IOMMU, so it read whatever lies at PHYSICAL 0x80001000: every DCS write sent random bytes and every read got
#     an error report or an invalid reply ("power mode ?0x00 (rc 0)", "Invalid response cmd"). The "successful"
#     writes at first enable and at the rotation modeset proved nothing about their content. When the random bytes
#     formed a long-packet header longer than DMA_LEN, the command engine waited forever for the rest (STATUS0 = 7:
#     engine, DMA and MDP busy; LANE_STATUS 0x1f1f: all lanes idle) and every frame after it timed out (both
#     tests from 100.9 s; the display froze). When the MDP bypasses the IOMMU (lumia_phys_dev, #24), the command
#     buffer is coherent memory from the MDSS device (no IOMMU: dma address = physical) and the DMA gets that
#     address, as msm's v2 hosts do.
edit('dsi/dsi_host.c',
     '\tuint64_t iova;\n\tu8 *data;\n\n\tmsm_host->vm = drm_gpuvm_get(priv->kms->vm);\n',
     '\tuint64_t iova;\n\tu8 *data;\n\n'
     '\tif (lumia_phys_dev) {\t/* Lumia #36: the DSI DMA reads physical addresses */\n'
     '\t\tmsm_host->tx_buf = dma_alloc_coherent(lumia_phys_dev, size, &msm_host->tx_buf_paddr, GFP_KERNEL);\n'
     '\t\tif (!msm_host->tx_buf)\n'
     '\t\t\treturn -ENOMEM;\n'
     '\t\tmsm_host->tx_size = size;\n'
     '\t\tDRM_INFO("msm8992: DSI%d command buffer %d bytes at physical %pad (the DSI DMA bypasses the IOMMU)\\n",\n'
     '\t\t\t msm_host->id, size, &msm_host->tx_buf_paddr);\n'
     '\t\treturn 0;\n'
     '\t}\n\n'
     '\tmsm_host->vm = drm_gpuvm_get(priv->kms->vm);\n')
edit('dsi/dsi_host.c',
     'void *dsi_tx_buf_get_6g(struct msm_dsi_host *msm_host)\n{\n',
     'void *dsi_tx_buf_get_6g(struct msm_dsi_host *msm_host)\n{\n'
     '\tif (!msm_host->tx_gem_obj)\t/* Lumia #36 */\n'
     '\t\treturn msm_host->tx_buf;\n')
edit('dsi/dsi_host.c',
     'void dsi_tx_buf_put_6g(struct msm_dsi_host *msm_host)\n{\n',
     'void dsi_tx_buf_put_6g(struct msm_dsi_host *msm_host)\n{\n'
     '\tif (!msm_host->tx_gem_obj)\t/* Lumia #36 */\n'
     '\t\treturn;\n')
edit('dsi/dsi_host.c',
     '\treturn msm_gem_get_and_pin_iova(msm_host->tx_gem_obj,\n\t\t\t\tpriv->kms->vm, dma_base);\n',
     '\tif (!msm_host->tx_gem_obj) {\t/* Lumia #36: physical address of the coherent buffer */\n'
     '\t\t*dma_base = msm_host->tx_buf_paddr;\n'
     '\t\treturn 0;\n'
     '\t}\n'
     '\treturn msm_gem_get_and_pin_iova(msm_host->tx_gem_obj,\n\t\t\t\tpriv->kms->vm, dma_base);\n')
edit('dsi/dsi_host.c',
     '\t\tdma_free_coherent(dev->dev, msm_host->tx_size, msm_host->tx_buf,\n',
     '\t\tdma_free_coherent(lumia_phys_dev ?: dev->dev, msm_host->tx_size, msm_host->tx_buf,\t/* Lumia #36 */\n')

# 37. About 29 frames/s on the desktop: KScreen rotates the screen to landscape at ~40 s on every boot, so the
#     panel always shows Xorg's rotation shadow framebuffer, which never gets a dirtyfb. #30 refreshed it on a
#     fixed 33 ms timer, so the desktop could never pass 30 frames/s. With the GPU desktop, glamor draws the
#     rotation into that shadow buffer, so every change to the screen is a GPU submit that references its BO.
#     Such a submit now refreshes the panel at once (the commit waits for the GPU's fence first), so frames
#     follow the drawing, at most 60 frames/s (the panel's rate; the transfer itself takes 13.6 ms, so 69 would
#     fit: fps test 2026-12-15). Once the GPU has drawn into the shadow, the timer only runs a
#     500 ms safety refresh (also when idle). With no GPU submits (software desktop), the 33 ms timer stays. While
#     refreshing, a line every 10 s gives the frames sent, how many the GPU drove, and the commit times.
edit('msm_gem.h',
     'extern struct device *lumia_phys_dev;\t/* Lumia #24: set when the MDP fetch bypasses the IOMMU */\n',
     'extern struct device *lumia_phys_dev;\t/* Lumia #24: set when the MDP fetch bypasses the IOMMU */\n'
     'extern struct drm_gem_object *lumia_refresh_obj;\t/* Lumia #37: BO of the refreshed shadow fb */\n'
     'void lumia_refresh_gpu_kick(void);\t/* Lumia #37: the GPU drew into lumia_refresh_obj */\n')
edit('msm_fb.c',
     'static void lumia_refresh_fn(struct work_struct *work);\n'
     'static DECLARE_DELAYED_WORK(lumia_refresh_work, lumia_refresh_fn);\n',
     'static void lumia_refresh_fn(struct work_struct *work);\n'
     'static DECLARE_DELAYED_WORK(lumia_refresh_work, lumia_refresh_fn);\n'
     '\n'
     '/* Lumia #37: GPU-driven refresh and its statistics */\n'
     'struct drm_gem_object *lumia_refresh_obj;\n'
     'static bool lumia_refresh_gpu_seen;\t/* the GPU has drawn into the current shadow fb */\n'
     'static atomic_t lumia_refresh_gpu_kicks;\n'
     'static atomic_t lumia_refresh_kicked;\t/* a GPU submit came in since this run started */\n'
     'static u64 lumia_last_commit_ns;\n'
     'static u64 lumia_stat_start_ns, lumia_stat_commit_ns, lumia_stat_commit_max_ns;\n'
     'static unsigned int lumia_stat_frames, lumia_stat_waits;\n'
     '\n'
     'void lumia_refresh_gpu_kick(void)\n'
     '{\n'
     '\tWRITE_ONCE(lumia_refresh_gpu_seen, true);\n'
     '\tatomic_inc(&lumia_refresh_gpu_kicks);\n'
     '\tatomic_set(&lumia_refresh_kicked, 1);\n'
     '\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work, 0);\n'
     '}\n'
     '\n'
     'static void lumia_refresh_stats(u32 fb_id, u64 commit_ns)\n'
     '{\n'
     '\tu64 now = ktime_get_ns();\n'
     '\n'
     '\tif (!lumia_stat_start_ns) {\n'
     '\t\tlumia_stat_start_ns = now;\n'
     '\t\tatomic_set(&lumia_refresh_gpu_kicks, 0);\n'
     '\t}\n'
     '\tlumia_stat_frames++;\n'
     '\tlumia_stat_commit_ns += commit_ns;\n'
     '\tlumia_stat_commit_max_ns = max(lumia_stat_commit_max_ns, commit_ns);\n'
     '\tif (now - lumia_stat_start_ns < 10 * NSEC_PER_SEC)\n'
     '\t\treturn;\n'
     '\tpr_info("lumia: fb%u refresh: %u frames in %llu ms (%u GPU submits, %u fence waits), commit avg %llu.%llu max %llu.%llu ms\\n",\n'
     '\t\tfb_id, lumia_stat_frames, div_u64(now - lumia_stat_start_ns, NSEC_PER_MSEC),\n'
     '\t\tatomic_xchg(&lumia_refresh_gpu_kicks, 0), lumia_stat_waits,\n'
     '\t\tdiv64_u64(lumia_stat_commit_ns, lumia_stat_frames * 1000000ULL),\n'
     '\t\tdiv64_u64(lumia_stat_commit_ns, lumia_stat_frames * 100000ULL) % 10,\n'
     '\t\tdiv_u64(lumia_stat_commit_max_ns, 1000000), div_u64(lumia_stat_commit_max_ns, 100000) % 10);\n'
     '\tlumia_stat_start_ns = now;\n'
     '\tlumia_stat_frames = lumia_stat_waits = 0;\n'
     '\tlumia_stat_commit_ns = lumia_stat_commit_max_ns = 0;\n'
     '}\n')
edit('msm_fb.c',
     '\tif (!fb) {\n'
     '\t\tif (lumia_refresh_fb_id) {\n'
     '\t\t\tpr_info("lumia: periodic refresh of fb%u stopped\\n", lumia_refresh_fb_id);\n'
     '\t\t\tlumia_refresh_fb_id = 0;\n'
     '\t\t}\n'
     '\t\treturn;\n'
     '\t}\n',
     '\tif (!fb) {\n'
     '\t\tWRITE_ONCE(lumia_refresh_obj, NULL);\t/* Lumia #37 */\n'
     '\t\tWRITE_ONCE(lumia_refresh_gpu_seen, false);\n'
     '\t\tlumia_stat_start_ns = 0;\n'
     '\t\tif (lumia_refresh_fb_id) {\n'
     '\t\t\tpr_info("lumia: periodic refresh of fb%u stopped\\n", lumia_refresh_fb_id);\n'
     '\t\t\tlumia_refresh_fb_id = 0;\n'
     '\t\t}\n'
     '\t\treturn;\n'
     '\t}\n')
edit('msm_fb.c',
     'never gets a dirtyfb: refreshing it at 30 Hz\\n",\n',
     'never gets a dirtyfb: refreshing it after each GPU submit into it,\\n"\n'
     '\t\t\t"lumia: or at 30 Hz while nothing but the CPU draws into it\\n",\n')
edit('msm_fb.c',
     '\t\tlumia_refresh_fb_id = fb->base.id;\n'
     '\t}\n'
     '\tdrm_atomic_helper_dirtyfb(fb, NULL, 0, 0, NULL, 0);\n'
     '\tdrm_framebuffer_put(fb);\n'
     '\tstart = jiffies - start;\t/* the commit waited for the frame */\n'
     '\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work, start < period ? period - start : 0);\n'
     '}\n',
     '\t\tlumia_refresh_fb_id = fb->base.id;\n'
     '\t\tlumia_stat_start_ns = 0;\n'
     '\t\tWRITE_ONCE(lumia_refresh_gpu_seen, false);\n'
     '\t}\n'
     '\t/* Lumia #37: GPU submits into this BO kick the refresh; the shown content is the GPU\'s finished work */\n'
     '\tWRITE_ONCE(lumia_refresh_obj, msm_framebuffer_bo(fb, 0));\n'
     '\tif (lumia_refresh_obj && !dma_resv_test_signaled(lumia_refresh_obj->resv, DMA_RESV_USAGE_READ)) {\n'
     '\t\tlumia_stat_waits++;\n'
     '\t\tdma_resv_wait_timeout(lumia_refresh_obj->resv, DMA_RESV_USAGE_READ, false, msecs_to_jiffies(100));\n'
     '\t}\n'
     '\t{\n'
     '\t\tu64 t0 = ktime_get_ns();\n'
     '\n'
     '\t\tlumia_last_commit_ns = t0;\n'
     '\t\tdrm_atomic_helper_dirtyfb(fb, NULL, 0, 0, NULL, 0);\n'
     '\t\tlumia_refresh_stats(fb->base.id, ktime_get_ns() - t0);\n'
     '\t}\n'
     '\tdrm_framebuffer_put(fb);\n'
     '\tif (READ_ONCE(lumia_refresh_gpu_seen))\n'
     '\t\tperiod = msecs_to_jiffies(500);\t/* GPU submits drive it; this is only a safety net */\n'
     '\tstart = jiffies - start;\t/* the commit waited for the frame */\n'
     '\t/* mod_: overrides the 200 ms look-again that this commit\'s own attach queued (#30) */\n'
     '\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work, start < period ? period - start : 0);\n'
     '\tsmp_mb();\n'
     '\tif (atomic_read(&lumia_refresh_kicked))\t/* a GPU submit came in during this run: again now */\n'
     '\t\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work, 0);\n'
     '}\n')
edit('msm_fb.c',
     '\tif (!lumia_refresh_dev)\n'
     '\t\treturn;\n'
     '\tdrm_for_each_plane(plane, lumia_refresh_dev) {\n',
     '\tif (!lumia_refresh_dev)\n'
     '\t\treturn;\n'
     '\t/* Lumia #37: at most 60 frames/s, the panel\'s own refresh rate */\n'
     '\tif (ktime_get_ns() - lumia_last_commit_ns < 16666667) {\n'
     '\t\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work,\n'
     '\t\t\t\t nsecs_to_jiffies(16666667 - (ktime_get_ns() - lumia_last_commit_ns)) ?: 1);\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tatomic_set(&lumia_refresh_kicked, 0);\n'
     '\tsmp_mb();\n'
     '\tdrm_for_each_plane(plane, lumia_refresh_dev) {\n')
edit('msm_gem_submit.c',
     '\tsubmit_attach_object_fences(submit);\n',
     '\tsubmit_attach_object_fences(submit);\n'
     '\n'
     '\t/* Lumia #37: the GPU draws into the shadow framebuffer that msm refreshes: refresh the panel now */\n'
     '\tif (READ_ONCE(lumia_refresh_obj)) {\n'
     '\t\tfor (unsigned int i = 0; i < submit->nr_bos; i++) {\n'
     '\t\t\tif (submit->bos[i].obj == READ_ONCE(lumia_refresh_obj)) {\n'
     '\t\t\t\tlumia_refresh_gpu_kick();\n'
     '\t\t\t\tbreak;\n'
     '\t\t\t}\n'
     '\t\t}\n'
     '\t}\n')

# 38. GMEM in OCMEM for the A418 (design: research of 2026-12-15; the stock ocmem driver already probes on every
#     boot: "4 ports, 3 regions, 16 macros, interleaved"). Upstream a4xx looks the "sram" phandle up on the DRM
#     (MDSS) device, not on the GPU ("msm_dpu ...: Cannot look up sram phandle"), so the OCMEM was never used and
#     Mesa had to render in system memory (no depth buffer). Look it up on the GPU's node (as a3xx does), only
#     with lumia_gmem=1, and never let an OCMEM error fail the bind of the whole msm device (the display would go
#     with it): log it and run without GMEM. lumia_gmem_ok (read-only) is 1 only when the allocation, which
#     includes the TrustZone lock of the graphics partition (ocmem.ko, patched: scripts/patch-ocmem.py),
#     succeeded; userspace keeps FD_MESA_DEBUG=sysmem otherwise. RB_GMEM_BASE_ADDR stays 0 either way: the GPU
#     gets an OCMEM offset, and the graphics partition starts at 0.
edit('adreno/a4xx_gpu.c',
     'static int lumia_gpu_stop;\t/* Lumia #32 */\n',
     'static int lumia_gmem;\t/* Lumia #38 */\n'
     'module_param(lumia_gmem, int, 0400);\n'
     'MODULE_PARM_DESC(lumia_gmem, "Lumia: 1 = give the GPU its GMEM in OCMEM (needs the patched ocmem.ko)");\n'
     'static int lumia_gmem_ok;\n'
     'module_param(lumia_gmem_ok, int, 0444);\n'
     'MODULE_PARM_DESC(lumia_gmem_ok, "Lumia: 1 = GMEM allocated and locked in OCMEM (Mesa may render in GMEM)");\n'
     '\n'
     'static int lumia_gpu_stop;\t/* Lumia #32 */\n')
edit('adreno/a4xx_gpu.c',
     '\t/* if needed, allocate gmem: */\n'
     '\tret = adreno_gpu_ocmem_init(dev->dev, adreno_gpu,\n'
     '\t\t\t\t    &a4xx_gpu->ocmem);\n'
     '\tif (ret)\n'
     '\t\tgoto fail;\n',
     '\t/* Lumia #38: GMEM in OCMEM, looked up on the GPU node; an OCMEM error never fails the bind */\n'
     '\tif (lumia_gmem) {\n'
     '\t\tret = adreno_gpu_ocmem_init(&pdev->dev, adreno_gpu, &a4xx_gpu->ocmem);\n'
     '\t\tif (ret || !a4xx_gpu->ocmem.hdl) {\n'
     '\t\t\tdev_warn(&pdev->dev, "Lumia GMEM: no OCMEM (%d): userspace must render to system memory\\n", ret);\n'
     '\t\t\tmemset(&a4xx_gpu->ocmem, 0, sizeof(a4xx_gpu->ocmem));\n'
     '\t\t} else {\n'
     '\t\t\tlumia_gmem_ok = 1;\n'
     '\t\t\tdev_info(&pdev->dev, "Lumia GMEM: %lu KiB of OCMEM at offset 0x%lx, locked for the GPU\\n",\n'
     '\t\t\t\t ((struct ocmem_buf *)a4xx_gpu->ocmem.hdl)->len / 1024, a4xx_gpu->ocmem.base);\n'
     '\t\t}\n'
     '\t\tret = 0;\n'
     '\t} else {\n'
     '\t\tdev_info(&pdev->dev, "Lumia GMEM: off (lumia_gmem=0): userspace must render to system memory\\n");\n'
     '\t}\n')
edit('adreno/a4xx_gpu.c',
     '#include <linux/firmware/qcom/qcom_scm.h>\t/* Lumia #34 */\n',
     '#include <linux/firmware/qcom/qcom_scm.h>\t/* Lumia #34 */\n'
     '#include <soc/qcom/ocmem.h>\t/* Lumia #38 */\n')

# 39. GPU clock test (frequency scaling, step 1). The core clock is the RPM's gfx3d_clk_src, held since #33 at
#     300 MHz, the vendor's initial level. The vendor MSM8992 tables (bullhead msm8992-gpu.dtsi) have
#     600/490/450/367/300/180/27 MHz, and the vendor kernel votes no VDD_GFX corner per GPU level: the GPU's
#     rail is only switched on (gdsc_oxili_gx parent-supply = pmi8994_s2_corner), so the RPM picks the voltage
#     from the gfx3d rate itself. The boot logs agree: Linux set pmi8994 s2 to 980 mV at 0.6 s and it read
#     945 mV after the 300 MHz request. Writing a vendor level in Hz to msm.lumia_gpu_clk sends that rate to the
#     RPM (clk_set_rate on the held clock: one active-set and one sleep-set request), keeps the GPU powered,
#     and measures the rate the GPU really runs at: CP perf counter 0 counts core cycles (CP_ALWAYS_COUNT,
#     selected by hw_init) over 100 ms of ktime, next to the 19.2 MHz always-on counter. Only vendor levels are
#     accepted, in Hz or divided by 1000 (GPU clock test 1: the counter read 600 MHz at every level and VDD_GFX
#     never moved; if this RPM firmware reads the gfx3d value in MHz, every kHz value clamps to its maximum, and
#     600000..27000 Hz reach it as 600..27). Nothing else changes: devfreq still has the single 300 MHz OPP (its OPP state stays at 300 MHz,
#     so it never sends the clock anywhere itself).
edit('adreno/a4xx_gpu.c',
     'static int lumia_gpu_stop;\t/* Lumia #32 */\n',
     'static struct msm_gpu *lumia_clk_gpu;\t/* Lumia #39: set by the first A418 hw_init (core clock held) */\n'
     'static const unsigned long lumia_gpu_levels[] = {\t/* vendor msm8992-gpu.dtsi, Hz */\n'
     '\t600000000, 490000000, 450000000, 367000000, 300000000, 180000000, 27000000\n'
     '};\n'
     '\n'
     'static int lumia_gpu_clk_set(const char *val, const struct kernel_param *kp)\n'
     '{\n'
     '\tstruct msm_gpu *gpu = READ_ONCE(lumia_clk_gpu);\n'
     '\tu64 c0 = 0, c1 = 0, a0 = 0, a1 = 0;\n'
     '\tktime_t t, t0 = 0, t1 = 0;\n'
     '\ts64 req_us, dt_us = 1;\n'
     '\tunsigned long rate;\n'
     '\tint i, ret, hw;\n'
     '\n'
     '\tif (!gpu)\n'
     '\t\treturn -ENODEV;\n'
     '\tret = kstrtoul(val, 0, &rate);\n'
     '\tif (ret)\n'
     '\t\treturn ret;\n'
     '\tfor (i = 0; i < ARRAY_SIZE(lumia_gpu_levels) && lumia_gpu_levels[i] != rate &&\n'
     '\t\t    lumia_gpu_levels[i] / 1000 != rate; i++)\n'
     '\t\t;\n'
     '\tif (i == ARRAY_SIZE(lumia_gpu_levels))\n'
     '\t\treturn -EINVAL;\t/* vendor levels only (Hz, or Hz / 1000) */\n'
     '\n'
     '\tpm_runtime_get_sync(&gpu->pdev->dev);\n'
     '\tmutex_lock(&gpu->lock);\n'
     '\thw = msm_gpu_hw_init(gpu);\t/* after a power collapse: counters selected again */\n'
     '\tmutex_unlock(&gpu->lock);\n'
     '\tt = ktime_get();\n'
     '\tret = clk_set_rate(gpu->core_clk, rate);\n'
     '\treq_us = ktime_us_delta(ktime_get(), t);\n'
     '\tif (!hw) {\n'
     '\t\tusleep_range(2000, 3000);\n'
     '\t\tc0 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_CP_0_LO);\n'
     '\t\ta0 = gpu_read64(gpu, REG_A4XX_RBBM_ALWAYSON_COUNTER_LO);\n'
     '\t\tt0 = ktime_get();\n'
     '\t\tmsleep(100);\n'
     '\t\tc1 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_CP_0_LO);\n'
     '\t\ta1 = gpu_read64(gpu, REG_A4XX_RBBM_ALWAYSON_COUNTER_LO);\n'
     '\t\tt1 = ktime_get();\n'
     '\t\tdt_us = max_t(s64, ktime_us_delta(t1, t0), 1);\n'
     '\t}\n'
     '\tpm_runtime_mark_last_busy(&gpu->pdev->dev);\n'
     '\tpm_runtime_put_autosuspend(&gpu->pdev->dev);\n'
     '\n'
     '\tdev_info(&gpu->pdev->dev, "Lumia GPU clock: %lu Hz requested, the RPM gets %lu: %s (%d) in %lld us; clock framework %lu Hz; "\n'
     '\t\t "measured %llu kHz (CP cycles %llu in %lld us), always-on counter %llu kHz (hw_init %d)\\n",\n'
     '\t\t rate, DIV_ROUND_UP(rate, 1000), ret ? "the RPM did NOT answer" : "the RPM answered", ret, req_us,\n'
     '\t\t clk_get_rate(gpu->core_clk), div64_u64((c1 - c0) * 1000, dt_us), c1 - c0, dt_us,\n'
     '\t\t div64_u64((a1 - a0) * 1000, dt_us), hw);\n'
     '\treturn ret;\n'
     '}\n'
     '\n'
     'static const struct kernel_param_ops lumia_gpu_clk_ops = { .set = lumia_gpu_clk_set };\n'
     'module_param_cb(lumia_gpu_clk, &lumia_gpu_clk_ops, NULL, 0200);\n'
     'MODULE_PARM_DESC(lumia_gpu_clk, "Lumia: request a vendor GPU level (Hz, or Hz / 1000) from the RPM and measure the GPU clock");\n'
     '\n'
     'static int lumia_gpu_stop;\t/* Lumia #32 */\n')
edit('adreno/a4xx_gpu.c',
     '\tgpu_write(gpu, REG_A4XX_CP_PERFCTR_CP_SEL_0, CP_ALWAYS_COUNT);\n',
     '\tgpu_write(gpu, REG_A4XX_CP_PERFCTR_CP_SEL_0, CP_ALWAYS_COUNT);\n'
     '\tif (adreno_is_a418(adreno_gpu) && !lumia_clk_gpu)\t/* Lumia #39 */\n'
     '\t\tWRITE_ONCE(lumia_clk_gpu, gpu);\n')

# 40. GPU frequency scaling (2026-12-16). With ocmem.ko #18 the RPM runs the GPU at its own vote, so devfreq
#     (simple_ondemand, 50 ms, upthreshold 50) picks the level from the vendor OPP table in talkman-gpu.dtso. Its
#     load comes from gpu_busy(). Upstream a4xx reads RBBM_PERFCTR_RBBM_1 without selecting what it counts
#     (RBBM_PERFCTR_RBBM_SEL_1 is never written); the vendor kernel (kgsl a3xx/a4xx) takes busy cycles from
#     power counter 1, RBBM_PERFCTR_PWR_1, which hw_init already enables (RBBM_RBBM_CTL = 0x30). The A418 reads
#     PWR_1. Scaling test 1: both count busy cycles (55567702 vs 55485781 in 100 ms under full load, 0 / 0 idle),
#     so upstream's counter works too; PWR_1 is what that test ran. msm.lumia_gpu_clk=0 measures only (no rate
#     change) and #39's log line gives both counters over the 100 ms.
edit('adreno/a4xx_gpu.c',
     '\tbusy_cycles = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_RBBM_1_LO);\n',
     '\tif (adreno_is_a418(to_adreno_gpu(gpu)))\t/* Lumia #40: the vendor busy counter */\n'
     '\t\tbusy_cycles = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_PWR_1_LO);\n'
     '\telse\n'
     '\t\tbusy_cycles = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_RBBM_1_LO);\n')
edit('adreno/a4xx_gpu.c',
     '\tu64 c0 = 0, c1 = 0, a0 = 0, a1 = 0;\n',
     '\tu64 c0 = 0, c1 = 0, a0 = 0, a1 = 0, p0 = 0, p1 = 0, r0 = 0, r1 = 0;\n')
edit('adreno/a4xx_gpu.c',
     '\tif (i == ARRAY_SIZE(lumia_gpu_levels))\n\t\treturn -EINVAL;\t/* vendor levels only (Hz, or Hz / 1000) */\n',
     '\tif (i == ARRAY_SIZE(lumia_gpu_levels) && rate)\t/* Lumia #40: 0 = measure only */\n'
     '\t\treturn -EINVAL;\t/* vendor levels only (Hz, or Hz / 1000) */\n')
edit('adreno/a4xx_gpu.c',
     '\tret = clk_set_rate(gpu->core_clk, rate);\n\treq_us',
     '\tret = rate ? clk_set_rate(gpu->core_clk, rate) : 0;\n\treq_us')
edit('adreno/a4xx_gpu.c',
     '\t\tc0 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_CP_0_LO);\n',
     '\t\tc0 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_CP_0_LO);\n'
     '\t\tp0 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_PWR_1_LO);\n'
     '\t\tr0 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_RBBM_1_LO);\n')
edit('adreno/a4xx_gpu.c',
     '\t\tc1 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_CP_0_LO);\n',
     '\t\tc1 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_CP_0_LO);\n'
     '\t\tp1 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_PWR_1_LO);\n'
     '\t\tr1 = gpu_read64(gpu, REG_A4XX_RBBM_PERFCTR_RBBM_1_LO);\n')
edit('adreno/a4xx_gpu.c',
     '\t\t "measured %llu kHz (CP cycles %llu in %lld us), always-on counter %llu kHz (hw_init %d)\\n",\n',
     '\t\t "measured %llu kHz (CP cycles %llu in %lld us), always-on counter %llu kHz (hw_init %d); "\n'
     '\t\t "busy counters: PWR_1 %llu, RBBM_1 %llu cycles\\n",\n')
edit('adreno/a4xx_gpu.c',
     '\t\t div64_u64((a1 - a0) * 1000, dt_us), hw);\n',
     '\t\t div64_u64((a1 - a0) * 1000, dt_us), hw, p1 - p0, r1 - r0);\n')

# 41. GPU frequency scaling, idle (scaling test 1, 2026-12-16). devfreq scaled as expected under load (600 MHz at
#     945 mV under full load, 180 MHz at 700 mV at 30 frames/s), but an idle GPU kept the level it had when it
#     went idle: msm_devfreq_target() only stashes a new target while the GPU is idle (applied at the next
#     submit), and upstream drops the clock at power-down instead (disable_clk: 27 MHz), which #33 skips while
#     the core clock is held. After the full load devfreq showed 180 MHz while the GPU measured 600 MHz at
#     945 mV for 15 s of idle. So, while held: at power-down the core clock goes to the lowest OPP (clk_set_rate,
#     past the OPP core, which keeps the old rate as its current rate), and at power-up the saved rate comes back
#     the same way, so the OPP core and the clock agree again before devfreq resumes. That is two RPM requests
#     per power cycle (the GPU powers down about twice a second when idle). msm.lumia_idle_low=0 turns it off at
#     run time; lumia_idle_low_count and lumia_idle_low_fails count the power-down drops and failed requests.
edit('msm_gpu.c',
     'static int enable_clk(struct msm_gpu *gpu)\n{\n',
     'static bool lumia_idle_low = true;\t/* Lumia #41 */\n'
     'module_param(lumia_idle_low, bool, 0644);\n'
     'MODULE_PARM_DESC(lumia_idle_low, "Lumia: lowest GPU clock level (and voltage) while the GPU is powered down");\n'
     'static unsigned int lumia_idle_low_count, lumia_idle_low_fails;\n'
     'module_param(lumia_idle_low_count, uint, 0444);\n'
     'module_param(lumia_idle_low_fails, uint, 0444);\n'
     'static unsigned long lumia_saved_rate;\n'
     '\n'
     'static void lumia_clk_low(struct msm_gpu *gpu)\n'
     '{\n'
     '\tstruct device *dev = &gpu->pdev->dev;\n'
     '\tunsigned long low = 0, rate = clk_get_rate(gpu->core_clk);\n'
     '\tstruct dev_pm_opp *opp = dev_pm_opp_find_freq_ceil(dev, &low);\t/* the lowest OPP */\n'
     '\n'
     '\tif (IS_ERR(opp))\n'
     '\t\treturn;\n'
     '\tdev_pm_opp_put(opp);\n'
     '\tif (rate <= low)\n'
     '\t\treturn;\n'
     '\tif (clk_set_rate(gpu->core_clk, low)) {\n'
     '\t\tlumia_idle_low_fails++;\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tlumia_saved_rate = rate;\n'
     '\tif (lumia_idle_low_count++ == 0)\n'
     '\t\tdev_info(dev, "Lumia GPU: powered down, core clock %lu -> %lu Hz until power-up (lumia_idle_low)\\n", rate, low);\n'
     '}\n'
     '\n'
     'static void lumia_clk_restore(struct msm_gpu *gpu)\n'
     '{\n'
     '\tunsigned long rate = lumia_saved_rate;\n'
     '\n'
     '\tif (!rate)\n'
     '\t\treturn;\n'
     '\tlumia_saved_rate = 0;\n'
     '\tif (clk_set_rate(gpu->core_clk, rate)) {\n'
     '\t\tlumia_idle_low_fails++;\n'
     '\t\tdev_warn_ratelimited(&gpu->pdev->dev, "Lumia GPU: core clock not restored to %lu Hz at power-up\\n", rate);\n'
     '\t}\n'
     '}\n'
     '\n'
     'static int enable_clk(struct msm_gpu *gpu)\n{\n')
edit('msm_gpu.c',
     '\t\t\t\t clk_get_rate(gpu->core_clk), ret);\n\t\t}\n\t} else if (gpu->core_clk && gpu->fast_rate)\n',
     '\t\t\t\t clk_get_rate(gpu->core_clk), ret);\n'
     '\t\t} else {\n'
     '\t\t\tlumia_clk_restore(gpu);\t/* Lumia #41 */\n'
     '\t\t}\n'
     '\t} else if (gpu->core_clk && gpu->fast_rate)\n')
edit('msm_gpu.c',
     '\tif (gpu->core_clk && !lumia_core_held)\t/* Lumia #33: no RPM request while held */\n'
     '\t\tdev_pm_opp_set_rate(&gpu->pdev->dev, 27000000);\n',
     '\tif (gpu->core_clk && !lumia_core_held)\t/* Lumia #33: no RPM request while held */\n'
     '\t\tdev_pm_opp_set_rate(&gpu->pdev->dev, 27000000);\n'
     '\telse if (gpu->core_clk && READ_ONCE(lumia_idle_low))\t/* Lumia #41 */\n'
     '\t\tlumia_clk_low(gpu);\n')

# 42. Memory clock scaling, step 1 (2026-12-16; design in HANDOFF, GPU power management item 3). With
#     talkman-memscale.dtb the GPU and MDSS are consumers of qnoc-msm8992.ko's interconnect providers:
#     - GPU: the OPP table carries opp-peak-kBps (vendor kgsl bus levels), so the OPP core votes the DDR
#       bandwidth with every rate change. a4xx's fixed vote (fast_rate x 8 = 4.8 GB/s, never changed) would
#       hold DDR at 691 MHz, so it is skipped when the OPP table has bandwidth. #41 lowers the held core clock
#       with clk_set_rate() at power-down, past the OPP core, so the bandwidth would stay; here the OPP table is
#       disabled at power-down (rate 0: the OPP core votes 0 on every path, the clock is not touched) and
#       enabled again at power-up (the same rate: the clock framework sends nothing, the OPP core votes again).
#       msm.lumia_bw_off_count / lumia_bw_fails count it.
#     - Display (DPU, #4): MDSS votes 400 MB/s peak while powered; DPU adds its own vote per frame setup (average
#       from the planes, peak = the catalog's min_dram_ib, 800 MB/s = DDR 100 MHz) and 0 when suspended. With
#       "lumia,mdp-peak-kBps" on the MDSS node, MDSS votes that value instead while powered (0 when not): a floor
#       of 1.6 GB/s = DDR 200 MHz, inside the margin bus test 1 ran without display errors (150 MHz).
#     Without these DT properties (talkman-gpu.dtb, talkman-display.dtb) nothing changes.
edit('msm_gpu.c',
     'static bool lumia_idle_low = true;\t/* Lumia #41 */\n',
     'static bool lumia_opp_bw;\t/* Lumia #42: the GPU OPP table votes DDR bandwidth */\n'
     'static bool lumia_bw_dropped;\n'
     'static unsigned int lumia_bw_off_count, lumia_bw_fails;\n'
     'module_param(lumia_bw_off_count, uint, 0444);\n'
     'module_param(lumia_bw_fails, uint, 0444);\n'
     '\n'
     'static bool lumia_opp_has_bw(struct device *dev)\n'
     '{\n'
     '\tunsigned int bw = 0;\n'
     '\tstruct dev_pm_opp *opp = dev_pm_opp_find_bw_ceil(dev, &bw, 0);\n'
     '\n'
     '\tif (IS_ERR(opp))\n'
     '\t\treturn false;\n'
     '\tdev_pm_opp_put(opp);\n'
     '\treturn true;\n'
     '}\n'
     '\n'
     'static void lumia_bw_off(struct msm_gpu *gpu)\n'
     '{\n'
     '\tif (!lumia_opp_bw || lumia_bw_dropped)\n'
     '\t\treturn;\n'
     '\tif (dev_pm_opp_set_rate(&gpu->pdev->dev, 0)) {\t/* rate 0: bandwidth 0 on every path, clock untouched */\n'
     '\t\tlumia_bw_fails++;\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tlumia_bw_dropped = true;\n'
     '\tif (lumia_bw_off_count++ == 0)\n'
     '\t\tdev_info(&gpu->pdev->dev, "Lumia GPU: powered down, DDR bandwidth vote 0 until power-up (#42)\\n");\n'
     '}\n'
     '\n'
     'static void lumia_bw_on(struct msm_gpu *gpu)\n'
     '{\n'
     '\tunsigned long rate = clk_get_rate(gpu->core_clk);\n'
     '\n'
     '\tif (!lumia_bw_dropped)\n'
     '\t\treturn;\n'
     '\tlumia_bw_dropped = false;\n'
     '\tif (dev_pm_opp_set_rate(&gpu->pdev->dev, rate)) {\t/* same rate: only the bandwidth is voted again */\n'
     '\t\tlumia_bw_fails++;\n'
     '\t\tdev_warn_ratelimited(&gpu->pdev->dev, "Lumia GPU: bandwidth vote for %lu Hz failed at power-up\\n", rate);\n'
     '\t}\n'
     '}\n'
     '\n'
     'static bool lumia_idle_low = true;\t/* Lumia #41 */\n')
edit('msm_gpu.c',
     '\t\t\tWRITE_ONCE(lumia_held_gpu, gpu);\n',
     '\t\t\tWRITE_ONCE(lumia_held_gpu, gpu);\n'
     '\t\t\tlumia_opp_bw = lumia_opp_has_bw(&gpu->pdev->dev);\t/* Lumia #42 */\n'
     '\t\t\tif (lumia_opp_bw)\n'
     '\t\t\t\tdev_info(&gpu->pdev->dev, "Lumia GPU: the OPP table votes DDR bandwidth per level (#42)\\n");\n')
edit('msm_gpu.c',
     '\t\t\tlumia_clk_restore(gpu);\t/* Lumia #41 */\n',
     '\t\t\tlumia_clk_restore(gpu);\t/* Lumia #41 */\n'
     '\t\t\tlumia_bw_on(gpu);\t/* Lumia #42 */\n')
edit('msm_gpu.c',
     '\telse if (gpu->core_clk && READ_ONCE(lumia_idle_low))\t/* Lumia #41 */\n\t\tlumia_clk_low(gpu);\n',
     '\telse if (gpu->core_clk && READ_ONCE(lumia_idle_low))\t/* Lumia #41 */\n\t\tlumia_clk_low(gpu);\n'
     '\tif (gpu->core_clk && lumia_core_held)\t/* Lumia #42 */\n'
     '\t\tlumia_bw_off(gpu);\n')
edit('adreno/a4xx_gpu.c',
     '\ticc_set_bw(icc_path, 0, Bps_to_icc(gpu->fast_rate) * 8);\n'
     '\ticc_set_bw(ocmem_icc_path, 0, Bps_to_icc(gpu->fast_rate) * 8);\n',
     '\t{\t/* Lumia #42: no fixed vote when the OPP table votes per level */\n'
     '\t\tstruct dev_pm_opp *lumia_opp = dev_pm_opp_find_bw_ceil(&pdev->dev, &(unsigned int){ 0 }, 0);\n'
     '\n'
     '\t\tif (IS_ERR(lumia_opp)) {\n'
     '\t\t\ticc_set_bw(icc_path, 0, Bps_to_icc(gpu->fast_rate) * 8);\n'
     '\t\t\ticc_set_bw(ocmem_icc_path, 0, Bps_to_icc(gpu->fast_rate) * 8);\n'
     '\t\t} else {\n'
     '\t\t\tdev_pm_opp_put(lumia_opp);\n'
     '\t\t\tdev_info(&pdev->dev, "Lumia: no fixed gfx-mem vote, the GPU OPP table votes DDR bandwidth (#42)\\n");\n'
     '\t\t}\n'
     '\t}\n')
edit('msm_mdss.c',
     'static int msm_mdss_parse_data_bus_icc_path(struct device *dev,\n',
     'static u32 lumia_mdp_peak_kbps;\t/* Lumia #42: DT lumia,mdp-peak-kBps, voted while MDSS is powered */\n'
     '\n'
     'static int msm_mdss_parse_data_bus_icc_path(struct device *dev,\n')
edit('msm_mdss.c',
     '\tmsm_mdss->num_mdp_paths = 1;\n',
     '\tmsm_mdss->num_mdp_paths = 1;\n'
     '\tif (!of_property_read_u32(dev->of_node, "lumia,mdp-peak-kBps", &lumia_mdp_peak_kbps))\t/* Lumia #42 */\n'
     '\t\tdev_info(dev, "Lumia: MDSS votes %u kBps peak to DDR while powered (#42)\\n", lumia_mdp_peak_kbps);\n')
edit('msm_mdss.c',
     '\t\ticc_set_bw(msm_mdss->mdp_path[i], 0, Bps_to_icc(MIN_IB_BW));\n',
     '\t\ticc_set_bw(msm_mdss->mdp_path[i], 0, lumia_mdp_peak_kbps ?: Bps_to_icc(MIN_IB_BW));\t/* Lumia #42 */\n')

# 44. Buffers under memory pressure (GPU IOMMU test 1 boot, 2026-12-17). The shrinker purges Mesa's cached
#     (DONTNEED) buffers with msm_gem_purge, which unmaps their VMAs but keeps them (put_iova_spaces, close=false:
#     the GPU address range stays reserved until userspace closes the handle) and then gives the pages back.
#     With #31 the GPU address is the physical address: CMA hands that memory to the next buffer, which needs that
#     exact GPU address, and msm_gem_vma_new fails with -ENOSPC (kwin: "submit failed: -28", 11 times, CMA at
#     33 MiB free, then a GPU lockup). A purged buffer never comes back (one-way __MSM_MADV_PURGED), so on the
#     physical VM purge closes the VMAs too. with_vm_locks holds each VM's reservation (msm_gem_vma_close
#     asserts it) and the object lock, as msm_gem_close does. Evict already skips contiguous buffers (#24).
edit('msm_gem.c',
     '\tput_iova_spaces(obj, NULL, false, "purge");\n',
     '\tput_iova_spaces(obj, NULL, lumia_gpu_phys_vm != NULL, "purge");\t/* Lumia #44: free the range too */\n')

# 45. GPU hang recovery (same boot): recover_worker -> msm_gpu_crashstate_capture -> adreno_gpu_state_get read
#     a4xx_registers and the read of 0x1000 (VMIDMT, byte offset 0x4000, TrustZone's) was a synchronous external
#     abort: an oops in gpu-worker, no recovery, the GPU stuck until a restart. On the A418 the crash dump (and
#     debugfs/hang_debug dumps, adreno_dump) read only the ranges that read fine in that hung state: RBBM, CP,
#     VSC, GRAS, RB, PC, VFD, VPC, UCHE (0x0000-0x0E95). Not VMIDMT, GRAS/PC/VFD context, XPU, VBIF, 0x4000+, 0x6000+.
edit('adreno/a4xx_gpu.c',
     'static const unsigned int a405_registers[] = {\n',
     '/* Lumia #45: the A418 ranges that read without an abort (a4xx_registers up to UCHE) */\n'
     'static const unsigned int lumia_a418_registers[] = {\n'
     '\t/* RBBM */\n'
     '\t0x0000, 0x0002, 0x0004, 0x0021, 0x0023, 0x0024, 0x0026, 0x0026,\n'
     '\t0x0028, 0x002B, 0x002E, 0x0034, 0x0037, 0x0044, 0x0047, 0x0066,\n'
     '\t0x0068, 0x0095, 0x009C, 0x0170, 0x0174, 0x01AF,\n'
     '\t/* CP */\n'
     '\t0x0200, 0x0233, 0x0240, 0x0250, 0x04C0, 0x04DD, 0x0500, 0x050B,\n'
     '\t0x0578, 0x058F,\n'
     '\t/* VSC */\n'
     '\t0x0C00, 0x0C03, 0x0C08, 0x0C41, 0x0C50, 0x0C51,\n'
     '\t/* GRAS */\n'
     '\t0x0C80, 0x0C81, 0x0C88, 0x0C8F,\n'
     '\t/* RB */\n'
     '\t0x0CC0, 0x0CC0, 0x0CC4, 0x0CD2,\n'
     '\t/* PC */\n'
     '\t0x0D00, 0x0D0C, 0x0D10, 0x0D17, 0x0D20, 0x0D23,\n'
     '\t/* VFD */\n'
     '\t0x0E40, 0x0E4A,\n'
     '\t/* VPC */\n'
     '\t0x0E60, 0x0E61, 0x0E63, 0x0E68,\n'
     '\t/* UCHE */\n'
     '\t0x0E80, 0x0E84, 0x0E88, 0x0E95,\n'
     '\t~0 /* sentinel */\n'
     '};\n'
     '\n'
     'static const unsigned int a405_registers[] = {\n')
edit('adreno/a4xx_gpu.c',
     '\tadreno_gpu->registers = adreno_is_a405(adreno_gpu) ? a405_registers :\n'
     '\t\t\t\t\t\t\t     a4xx_registers;\n',
     '\tadreno_gpu->registers = adreno_is_a405(adreno_gpu) ? a405_registers :\n'
     '\t\t\t\t\t\t\t     a4xx_registers;\n'
     '\tif (adreno_is_a418(adreno_gpu))\t/* Lumia #45: no TrustZone registers in crash dumps */\n'
     '\t\tadreno_gpu->registers = lumia_a418_registers;\n')
