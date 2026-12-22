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
#     they show the aftermath. On the 8992 skip the CTL reset after a timeout (first a diagnostic, so the
#     stall stayed as the first frame left it). Kept on purpose in the 2026-12-19 clean-up: every working
#     display since has run with it, and upstream's reset after a timeout (stuck at 1 in test 18) is untested.
edit('disp/dpu1/dpu_encoder.c',
     '\tif (!ctl->ops.reset)\n\t\treturn;\n\n\tDRM_DEBUG_KMS("id:%u ctl %d reset\\n", DRMID(drm_enc),\n',
     '\tif (!ctl->ops.reset)\n\t\treturn;\n\n'
     '\tif (phys_enc->dpu_kms->catalog == &dpu_msm8992_cfg) {\t/* Lumia #17: no CTL reset after a timeout */\n'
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

# 19. (Removed 2026-12-19 in the clean-up: the diagnostic option msm.lumia_fb_phys, default off, that
#     scanned out the bootloader framebuffer in test 21.)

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

# 25. (Removed 2026-12-19 in the clean-up: the "lumia: encoder enable/disable, by <task>" log lines added
#     for desktop test 1.)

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

# 43. GPU SMMU translation (GPU IOMMU test 1, 2026-12-17; design in HANDOFF, GPU item 5). The GPU SMMU
#     (msm-iommu-v1, 0xfdb10000) lies in the GPU register space and power domain. TrustZone owns its global space
#     (stream mapping: SIDs 0 and 1 -> context bank 0) and restores it on every power-up (#34); context banks 0
#     ("user", +0x18000) and 1 ("priv", +0x19000) are non-secure and lose their settings with the GPU's power. Upstream
#     qcom_iommu (built in) programs a bank once at attach and invalidates the TLB on any unmap, also while the GPU is
#     off or not yet restored, when the bank's registers abort or are lost. So msm runs the two banks itself: one
#     stage-1 page table (io-pgtable ARM 32-bit LPAE, non-coherent walk), written to both banks after each
#     successful restore and before the CP starts; bank registers are touched only while "live" (from then until the
#     next pm_suspend or hw_init). With msm parameter lumia_gpu_smmu=1 (test 1) the buffers stay as in #31
#     (contiguous, GPU address = physical address) and the page table maps each buffer at its own physical address:
#     translated or not, every mapped access reaches the same memory as before, while unmapped addresses fault
#     (reads give zero, writes are dropped; no stall, no interrupt) instead of reaching RAM. Checks: register
#     read-back and three hardware address translations (ATS1PR) at every power-up; at the first, self-test 3 (a write
#     to phys(Q) mapped to P must land in P: in Q means the stream bypasses the banks, as the MDP's does, #24) and
#     self-test 4 (a write to unmapped phys(R) must fault and not land). Every test write targets a page msm owns.
#     A failed check turns translation off for the boot (physical mode as before). Faults are logged at power-down.
#     Read-only parameters lumia_smmu_state (1 translating, 0 unused, < 0 off), lumia_smmu_faults, _powerups, _flushes.
#     Test 1 (2026-12-17): read-back right, the unmapped address faulted at level 1 (TF), but both mapped addresses
#     gave access flag faults at level 3 (PAR 0x380000005), so translation went off at the first power-up. Test 2:
#     the SCTLR values in lumia_sctlr_try are tried in turn (then with AFFD, access flag fault disable) until the
#     translations are right (parameter lumia_smmu_sctlr: the one in use); every try's read-back SCTLR and PARs are
#     logged, and on an access flag fault also the ring's and memptrs' page-table entries as the CPU sees them.
#     Test 2 (2026-12-17): every SCTLR value failed (0x7: access flag fault at level 3; with AFFD: permission fault on
#     a privileged read), although the CPU sees AF and AP 01/11 in the leaves. Test 3: the vendor's SCTLR values
#     first (M, then M | ASIDPNE; no TRE, no AFE), and at the first power-up, before the tries, a probe that only uses
#     hardware address translations (ATS1PR and ATS1UR through bank 0, no GPU traffic): a scratch page mapped at
#     0xfe000000 (above RAM: its L2/L3 entries are private), its leaf overwritten from the CPU with raw values
#     (io-pgtable's 0xe43, the vendor's non-shareable 0xc43, privileged 0x403, bits 4/5 set 0x473, AF clear 0x003),
#     under SCTLR 0x7 and 0x1, with the L1/L2 table entries as io-pgtable wrote them, without bit 55 (SW_SYNC), and
#     without it under TTBCR EAE only. Everything is put back, the scratch page unmapped; every PAR is logged.
#     Test 3 (2026-12-18): every leaf with the access flag (bit 10) set gave an access flag fault at level 3, in all
#     6 groups; the AF-clear leaf P|0x003 translated right for a privileged read (and a user read gave a permission
#     fault, right for AP 00). Test 4: the same probe with AF-clear leaves of every AP value, plus nG / SH variants and
#     one AF-set control; all four ATS operations (privileged/user read/write); SCTLR M, M|TRE|AFE, M|AFFD; the leaf
#     read back after each (does the walker write it?); and both banks' ACTLR logged (read-only).
#     Test 4 (2026-12-18): the access flag is honoured backwards (set = access flag fault unless AFFD; clear = fine;
#     under M|AFFD the AF-set 0x403 acts like 0x003), and a privileged access to a user-accessible page (AP 01/11)
#     is refused, as with ARM's PAN; AP 00/10 privileged only. No leaf allows both; nG/SH make no difference; the
#     walker never writes the leaf; ACTLR 0x70000000. Test 5: SCTLR M|AFFD (then M|TRE|AFFD), so io-pgtable's AF-set
#     leaves are accepted; two page tables, bank 0 (user) with io-pgtable's user leaves (AP 01/11), bank 1 (priv)
#     with IOMMU_PRIV leaves (AP 00/10), as the vendor's msm_iommu maps privileged buffers; every buffer in both. The
#     power-up check is ATS1UR through bank 0 and ATS1PR through bank 1. Every fault is logged with FSYNR0 decoded
#     (privileged or user, read or write), so self-test 4's expected fault says which bank and privilege the CP's
#     writes use. If the CP fails while translating (CP init or a self-test does not finish), the faults are logged,
#     translation goes off, the GPU core is reset (RBBM_SW_RESET, as a4xx_recover) and a4xx_hw_init runs again on
#     physical addresses, once per boot. The test 3/4 probe only runs with lumia_gpu_smmu_probe=1.
#     Test 5 (2026-12-18): bank 0 translated right under M|AFFD (ATS1UR of ring and memptrs; NOVA faulted), so AFFD
#     fixes the access flag problem for io-pgtable's leaves; bank 1's ATS1PR gave a permission fault at level 3 on
#     both mapped addresses, with both SCTLR values, and translation went off before any GPU traffic. Likely cause:
#     both banks ran ASID 0 with ASIDPNE clear (one ASID namespace for banks with the same VMID; the leaves are nG),
#     and bank 0's ATS1UR ran first, so bank 1's privileged read hit bank 0's cached user leaf (AP 01), which this
#     SMMU refuses to privileged accesses. Test 6: SCTLR M|AFFD|ASIDPNE (then with TRE), each bank its own ASID
#     (TTBR0[55:48] = bank number), the TLB invalidated before each bank's check and bank 1 checked first, both
#     banks' SCTLR read back, and at the first power-up (or on a failure) both banks' L1-L3 entries logged.
#     Test 6 (2026-12-18): PASSED. Both banks right under 0x1009, self-tests 3/4 passed with GPU traffic (the CP writes
#     through bank 0 as unprivileged accesses: FSYNR0 0x593), 54 power-ups translating, 0 faults, no hangs; but the
#     full-screen glxgears run gave 93-100 FPS against 145-168 untranslated. Test 7 measures that cost: read-only
#     counters of the GPU address space mapped in 2 MiB blocks and in 4 KiB pages (bank 0's table; live KiB) and of
#     map calls, and lumia_gpu_smmu_off (write 1): translation goes off at the GPU's next power-up (never while it
#     runs; the banks are only touched while powered), so the same boot can measure translated and untranslated.
edit('adreno/adreno_gpu.c',
     '#include "adreno_gpu.h"\n#include "a6xx_gpu.h"\n',
     '#include <linux/io-pgtable.h>\t/* Lumia #43 */\n#include <linux/dma-mapping.h>\n#include "adreno_gpu.h"\n#include "a6xx_gpu.h"\n')
LUMIA_SMMU = r'''/* Lumia patch #43: the MSM8992 GPU SMMU's context banks 0 and 1, run by msm (see patch-msm.py #43). */
int lumia_smmu_on;	/* parameter lumia_gpu_smmu (a4xx_gpu.c has a function lumia_gpu_smmu) */
module_param_named(lumia_gpu_smmu, lumia_smmu_on, int, 0400);
MODULE_PARM_DESC(lumia_gpu_smmu, "Lumia: translate GPU addresses in the GPU SMMU (1 = tests 1-2: each buffer at its physical address)");
static int lumia_smmu_state;	/* 0 = not used, 1 = translating, < 0 = turned off for this boot */
module_param(lumia_smmu_state, int, 0444);
static unsigned int lumia_smmu_faults;	/* context faults found at power-down (self-test faults not counted) */
module_param(lumia_smmu_faults, uint, 0444);
static unsigned int lumia_smmu_powerups;	/* power-ups that started translating */
module_param(lumia_smmu_powerups, uint, 0444);
static unsigned int lumia_smmu_flushes;	/* TLB invalidations */
module_param(lumia_smmu_flushes, uint, 0444);
/* Test 7: bank 0's table, live KiB mapped as 2 MiB blocks and as 4 KiB pages, and map calls (both tables alike) */
static atomic_t lumia_smmu_kib_2m, lumia_smmu_kib_4k, lumia_smmu_maps;
static int lumia_atomic_get(char *buf, const struct kernel_param *kp)
{
	return scnprintf(buf, PAGE_SIZE, "%d\n", atomic_read((atomic_t *)kp->arg));
}
static const struct kernel_param_ops lumia_atomic_ops = { .get = lumia_atomic_get };
module_param_cb(lumia_smmu_kib_2m, &lumia_atomic_ops, &lumia_smmu_kib_2m, 0444);
module_param_cb(lumia_smmu_kib_4k, &lumia_atomic_ops, &lumia_smmu_kib_4k, 0444);
module_param_cb(lumia_smmu_maps, &lumia_atomic_ops, &lumia_smmu_maps, 0444);
/* Test 7: write 1 to turn translation off at the GPU's next power-up (for the rest of the boot) */
static bool lumia_smmu_off_req;
module_param_named(lumia_gpu_smmu_off, lumia_smmu_off_req, bool, 0600);
MODULE_PARM_DESC(lumia_gpu_smmu_off, "Lumia: 1 = stop translating GPU addresses at the GPU's next power-up");

#define LUMIA_CB(n)		(0x18000 + (n) * 0x1000)	/* in the GPU register space (0xfdb00000) */
#define LUMIA_CB_SCTLR		0x000
#define LUMIA_CB_TTBR0		0x020
#define LUMIA_CB_TTBR1		0x028
#define LUMIA_CB_TTBCR		0x030
#define LUMIA_CB_CONTEXTIDR	0x034
#define LUMIA_CB_MAIR0		0x038
#define LUMIA_CB_MAIR1		0x03c
#define LUMIA_CB_PAR		0x050
#define LUMIA_CB_FSR		0x058
#define LUMIA_CB_FAR		0x060
#define LUMIA_CB_FSYNR0		0x068
#define LUMIA_CB_TLBIALL	0x618
#define LUMIA_CB_TLBSYNC	0x7f0
#define LUMIA_CB_TLBSTATUS	0x7f4
#define LUMIA_CB_ACTLR		0x004
#define LUMIA_CB_ATS1PR		0x800
#define LUMIA_CB_ATS1PW		0x808
#define LUMIA_CB_ATS1UR		0x810
#define LUMIA_CB_ATS1UW		0x818
#define LUMIA_CB_ATSR		0x8f0
#define LUMIA_SCTLR_M		BIT(0)
#define LUMIA_SCTLR_TRE		BIT(1)
#define LUMIA_SCTLR_AFE		BIT(2)
#define LUMIA_SCTLR_AFFD	BIT(3)	/* access flag fault disable */
#define LUMIA_SCTLR_ASIDPNE	BIT(12)
#define LUMIA_TTBCR_EAE		BIT(31)
#define LUMIA_TTBCR_EPD1	BIT(23)
#define LUMIA_SMMU_NOVA		0xfffff000u	/* outside the GPU address range: never mapped */
#define LUMIA_SMMU_SCRATCH	0xfe000000u	/* test 3/4 probe: above RAM (ends 0xdfa00000), never a buffer */

/*
 * SCTLR values, tried in turn at a power-up until the hardware translations are right. No CFRE/CFIE/CFCFG: faults
 * read 0 / drop. Test 4 showed that this SMMU raises an access flag fault on leaves WITH the access flag (which
 * io-pgtable always sets) unless AFFD is on; TRE/AFE/ASIDPNE made no difference.
 */
static const u32 lumia_sctlr_try[] = {	/* test 6: ASIDPNE, each bank's ASIDs private (upstream arm-smmu sets it) */
	LUMIA_SCTLR_M | LUMIA_SCTLR_AFFD | LUMIA_SCTLR_ASIDPNE,
	LUMIA_SCTLR_M | LUMIA_SCTLR_TRE | LUMIA_SCTLR_AFFD | LUMIA_SCTLR_ASIDPNE,
};
#define LUMIA_SCTLR_TRIES	ARRAY_SIZE(lumia_sctlr_try)
static unsigned int lumia_sctlr_pick;	/* the first value to try: the one that worked at the last power-up */
static unsigned int lumia_smmu_sctlr;	/* the SCTLR value translating with (0: none yet) */
module_param(lumia_smmu_sctlr, uint, 0444);

static struct {
	struct io_pgtable_ops *ops;	/* bank 0 (user): io-pgtable's user leaves, AP 01/11 */
	struct io_pgtable_cfg cfg;
	struct io_pgtable_ops *ops_priv;	/* bank 1 (priv): IOMMU_PRIV leaves, AP 00/10 (test 5) */
	struct io_pgtable_cfg cfg_priv;
	void __iomem *mmio;	/* the GPU register space */
	spinlock_t lock;
	bool live;		/* banks restored and set up at this power-up: their registers may be touched */
	u32 ttbcr;
} lumia_smmu = { .lock = __SPIN_LOCK_UNLOCKED(lumia_smmu.lock) };

static inline u32 lumia_cb_rd(int cb, u32 off)
{
	return readl(lumia_smmu.mmio + LUMIA_CB(cb) + off);
}

static inline void lumia_cb_wr(int cb, u32 off, u32 v)
{
	writel(v, lumia_smmu.mmio + LUMIA_CB(cb) + off);
}

/* Invalidate both banks' TLBs and wait for it; lock held, live. false on a timeout. */
static bool lumia_smmu_tlbi_locked(void)
{
	bool ok = true;
	int cb, n;

	for (cb = 0; cb < 2; cb++) {
		lumia_cb_wr(cb, LUMIA_CB_TLBIALL, 0);
		lumia_cb_wr(cb, LUMIA_CB_TLBSYNC, 0);
		for (n = 0; n < 1000 && (lumia_cb_rd(cb, LUMIA_CB_TLBSTATUS) & 1); n++)
			udelay(1);
		if (lumia_cb_rd(cb, LUMIA_CB_TLBSTATUS) & 1)
			ok = false;
	}
	lumia_smmu_flushes++;
	return ok;
}

/* After a page-table change: invalidate while the banks are live (a power-up starts with an empty TLB anyway) */
static void lumia_smmu_flush(void)
{
	unsigned long flags;
	bool ok = true;

	spin_lock_irqsave(&lumia_smmu.lock, flags);
	if (lumia_smmu.live)
		ok = lumia_smmu_tlbi_locked();
	spin_unlock_irqrestore(&lumia_smmu.lock, flags);
	if (!ok)
		pr_err_ratelimited("msm8992 GPU SMMU: TLB invalidation did not complete\n");
}

static void lumia_smmu_tlb_flush_all(void *cookie)
{
	lumia_smmu_flush();
}

static void lumia_smmu_tlb_flush_walk(unsigned long iova, size_t size, size_t granule, void *cookie)
{
	lumia_smmu_flush();
}

static void lumia_smmu_tlb_add_page(struct iommu_iotlb_gather *gather, unsigned long iova, size_t granule,
				    void *cookie)
{
}

static const struct iommu_flush_ops lumia_smmu_tlb_ops = {
	.tlb_flush_all = lumia_smmu_tlb_flush_all,
	.tlb_flush_walk = lumia_smmu_tlb_flush_walk,
	.tlb_add_page = lumia_smmu_tlb_add_page,
};

bool lumia_smmu_translating(void)
{
	return lumia_smmu_state == 1 && READ_ONCE(lumia_smmu.live);
}

/* Translation off for the rest of the boot: GPU addresses are physical again (#31) */
void lumia_smmu_give_up(int why, const char *what)
{
	unsigned long flags;
	int cb;

	spin_lock_irqsave(&lumia_smmu.lock, flags);
	if (lumia_smmu.live) {
		for (cb = 0; cb < 2; cb++)
			lumia_cb_wr(cb, LUMIA_CB_SCTLR, 0);
		lumia_smmu_tlbi_locked();
	}
	if (lumia_smmu_state >= 0)
		lumia_smmu_state = why < 0 ? why : -EIO;
	spin_unlock_irqrestore(&lumia_smmu.lock, flags);
	pr_err("msm8992 GPU SMMU: %s; translation off for this boot, GPU addresses are physical again\n", what);
}

/* FSR and FSYNR0 in words: the fault type, and the access that faulted (privilege, read or write, walk level) */
static int lumia_fault_fmt(char *b, size_t n, u32 fsr, u32 syn)
{
	static const char *const fs[8] = { "", "TF", "AFF", "PF", "EF", "TLBMCF", "TLBLKF", "ASF" };
	int k = 0, i;

	for (i = 1; i < 8; i++)
		if (fsr & BIT(i))
			k += scnprintf(b + k, n - k, "%s%s", k ? "|" : "", fs[i]);
	return k + scnprintf(b + k, n - k, "%s; FSYNR0 0x%08x: %s %s, level %u%s", k ? "" : "?", syn,
			     syn & BIT(5) ? "privileged" : "user", syn & BIT(4) ? "write" : "read", syn & 3,
			     syn & BIT(10) ? ", during the page-table walk" : "");
}

/* Read, log and clear both banks' fault status (live only); returns the first bank's FSR, its FAR in *far */
u32 lumia_smmu_take_fault(u64 *far)
{
	u32 fsr[2] = { 0, 0 }, syn[2] = { 0, 0 }, first = 0;
	u64 fa[2] = { 0, 0 };
	unsigned long flags;
	char txt[160];
	int cb;

	*far = 0;
	spin_lock_irqsave(&lumia_smmu.lock, flags);
	for (cb = 0; lumia_smmu.live && cb < 2; cb++) {
		fsr[cb] = lumia_cb_rd(cb, LUMIA_CB_FSR);
		if (!fsr[cb])
			continue;
		fa[cb] = lumia_cb_rd(cb, LUMIA_CB_FAR) | (u64)lumia_cb_rd(cb, LUMIA_CB_FAR + 4) << 32;
		syn[cb] = lumia_cb_rd(cb, LUMIA_CB_FSYNR0);
		lumia_cb_wr(cb, LUMIA_CB_FSR, fsr[cb]);
		if (!first) {
			first = fsr[cb];
			*far = fa[cb];
		}
	}
	spin_unlock_irqrestore(&lumia_smmu.lock, flags);
	for (cb = 0; cb < 2; cb++) {
		if (!fsr[cb])
			continue;
		lumia_fault_fmt(txt, sizeof(txt), fsr[cb], syn[cb]);
		pr_info("msm8992 GPU SMMU: fault in CB%d (%s) at 0x%llx: FSR 0x%08x %s\n",
			cb, cb ? "priv" : "user", fa[cb], fsr[cb], txt);
	}
	return first;
}

/*
 * At pm_suspend, and at a hw_init that follows another without a power-down: log and clear faults, set both banks
 * back to pass-through (so #34's check finds them so even if the power stayed on), and stop touching them.
 */
void lumia_smmu_stop(struct msm_gpu *gpu)
{
	u32 fsr[2] = { 0, 0 }, syn[2] = { 0, 0 };
	u64 far[2] = { 0, 0 };
	unsigned long flags;
	int cb;

	spin_lock_irqsave(&lumia_smmu.lock, flags);
	if (lumia_smmu.live) {
		for (cb = 0; cb < 2; cb++) {
			fsr[cb] = lumia_cb_rd(cb, LUMIA_CB_FSR);
			if (fsr[cb]) {
				far[cb] = lumia_cb_rd(cb, LUMIA_CB_FAR) | (u64)lumia_cb_rd(cb, LUMIA_CB_FAR + 4) << 32;
				syn[cb] = lumia_cb_rd(cb, LUMIA_CB_FSYNR0);
				lumia_cb_wr(cb, LUMIA_CB_FSR, fsr[cb]);
			}
			lumia_cb_wr(cb, LUMIA_CB_SCTLR, 0);
		}
		lumia_smmu_tlbi_locked();
		lumia_smmu.live = false;
	}
	spin_unlock_irqrestore(&lumia_smmu.lock, flags);
	for (cb = 0; cb < 2; cb++) {
		if (!fsr[cb])
			continue;
		lumia_smmu_faults++;
		if (lumia_smmu_faults <= 20) {
			char txt[160];

			lumia_fault_fmt(txt, sizeof(txt), fsr[cb], syn[cb]);
			dev_err(&gpu->pdev->dev, "Lumia GPU SMMU fault (CB%d): FSR 0x%08x FAR 0x%llx %s (fault %u%s)\n",
				cb, fsr[cb], far[cb], txt, lumia_smmu_faults,
				lumia_smmu_faults == 20 ? "; later faults only counted" : "");
		}
	}
}

/* Hardware address translation op (ATS1PR, ATS1UR) through bank cb (lock held, live): PAR, or U64_MAX if unfinished */
static u64 lumia_smmu_ats_op_locked(int cb, u32 op, u32 va)
{
	int n;

	lumia_cb_wr(cb, op, va & ~0xfffu);
	for (n = 0; n < 1000 && (lumia_cb_rd(cb, LUMIA_CB_ATSR) & 1); n++)
		udelay(1);
	if (lumia_cb_rd(cb, LUMIA_CB_ATSR) & 1)
		return U64_MAX;
	return lumia_cb_rd(cb, LUMIA_CB_PAR) | (u64)lumia_cb_rd(cb, LUMIA_CB_PAR + 4) << 32;
}

/* The three translations (two mapped addresses, one unmapped) against the page table: NULL if right */
static const char *lumia_smmu_ats_bad(const u64 *par, const u64 *want, bool *none)
{
	int i;

	*none = false;
	if (par[0] == U64_MAX || par[1] == U64_MAX || par[2] == U64_MAX)
		return "a hardware address translation did not finish";
	if (!par[0] && !par[1] && !par[2]) {
		*none = true;	/* no answer at all: no address translation operations; the self-tests decide */
		return NULL;
	}
	if (!(par[2] & 1))
		return "the unmapped address translated";
	for (i = 0; i < 2; i++)
		if ((par[i] & 1) || (par[i] & GENMASK_ULL(39, 12)) != (want[i] & GENMASK_ULL(39, 12)))
			return "a mapped address translated wrongly";
	return NULL;
}

/* The entries for va (levels 1-3) in the table at ttbr, as the CPU sees them; 0 below the level where the walk stops */
static void lumia_smmu_cpu_walk(u64 ttbr, u32 va, u64 d[3])
{
	static const unsigned int shift[3] = { 30, 21, 12 };
	phys_addr_t table = ttbr & GENMASK_ULL(39, 4);
	int l;

	d[0] = d[1] = d[2] = 0;
	for (l = 0; l < 3; l++) {
		const u64 *t;

		if (!pfn_valid(PHYS_PFN(table)))
			return;
		t = phys_to_virt(table);
		d[l] = READ_ONCE(t[(va >> shift[l]) & (l ? 0x1ff : 0x3)]);
		if (l < 2 && (d[l] & 3) != 3)
			return;	/* invalid, or a block */
		table = d[l] & GENMASK_ULL(39, 12);
	}
}

/*
 * Test 4 probe (first power-up only, before the SCTLR tries; hardware address translations only, no GPU traffic):
 * which leaf entries the walker accepts, for each access type. A scratch page is mapped at LUMIA_SMMU_SCRATCH with
 * io-pgtable (so its L1/L2 tables exist; its L2 and L3 entries are private, the L1 entry is shared and put back
 * exactly), then its leaf is overwritten from the CPU and translated through bank 0 (bank 1 stays at SCTLR 0) with
 * ATS1PR, ATS1PW, ATS1UR and ATS1UW, and read back. Everything is put back. Test 3 found AF-set leaves faulting.
 * Leaves: 0x403 (AF set: the control), then AF clear with AP 00/01/10/11, nG + AP 00, nG + AP 01, and io-pgtable's
 * 0xe43 without AF (nG, SH outer, AP 01).
 */
static const u64 lumia_probe_leaf[] = { 0x403, 0x003, 0x043, 0x083, 0x0c3, 0x803, 0x843, 0xa43 };
#define LUMIA_PROBE_LEAVES	ARRAY_SIZE(lumia_probe_leaf)
static const u32 lumia_probe_sctlr[] = {
	LUMIA_SCTLR_M,
	LUMIA_SCTLR_M | LUMIA_SCTLR_TRE | LUMIA_SCTLR_AFE,
	LUMIA_SCTLR_M | LUMIA_SCTLR_AFFD,
};
#define LUMIA_PROBE_GROUPS	ARRAY_SIZE(lumia_probe_sctlr)
static const u32 lumia_probe_op[4] = { LUMIA_CB_ATS1PR, LUMIA_CB_ATS1PW, LUMIA_CB_ATS1UR, LUMIA_CB_ATS1UW };
static const char *const lumia_probe_opname[4] = { "PR", "PW", "UR", "UW" };
static struct {
	struct page *page;
	phys_addr_t phys;
	u64 *pte[3];		/* the scratch address's L1, L2 and L3 entries (CPU addresses) */
	u64 orig[3];		/* as io-pgtable wrote them */
	bool tried, ready, ran;
	u32 actlr[2];
	u64 par[LUMIA_PROBE_GROUPS][LUMIA_PROBE_LEAVES][4];
	u64 back[LUMIA_PROBE_GROUPS][LUMIA_PROBE_LEAVES];	/* the leaf as read back after its four ATS */
} lumia_probe;
static bool lumia_probe_on;	/* test 3/4 probe: off since test 5 */
module_param_named(lumia_gpu_smmu_probe, lumia_probe_on, bool, 0400);

static int lumia_smmu_map(u64 iova, phys_addr_t phys, size_t len, int prot);

/* One page-table entry written from the CPU and cleaned to memory for the walker, as io-pgtable does */
static void lumia_probe_pte(int l, u64 v)
{
	WRITE_ONCE(*lumia_probe.pte[l], v);
	dma_sync_single_for_device(lumia_smmu.cfg.iommu_dev, (dma_addr_t)virt_to_phys(lumia_probe.pte[l]),
				   sizeof(u64), DMA_TO_DEVICE);
}

/* The leaf as it is in memory now (the walker may have written it): drop the CPU's cached copy first */
static u64 lumia_probe_leaf_read(void)
{
	dma_sync_single_for_cpu(lumia_smmu.cfg.iommu_dev, (dma_addr_t)virt_to_phys(lumia_probe.pte[2]),
				sizeof(u64), DMA_FROM_DEVICE);
	return READ_ONCE(*lumia_probe.pte[2]);
}

/* Map the scratch page and find its three entries (may sleep: before the bank lock) */
static void lumia_smmu_probe_prepare(struct device *dev)
{
	static const unsigned int shift[3] = { 30, 21, 12 };
	phys_addr_t table = lumia_smmu.cfg.arm_lpae_s1_cfg.ttbr & GENMASK_ULL(39, 4);
	const u32 va = LUMIA_SMMU_SCRATCH;
	int l;

	if (!lumia_probe_on || lumia_probe.tried)
		return;
	lumia_probe.tried = true;	/* once per boot */
	if (lumia_smmu.ops->iova_to_phys(lumia_smmu.ops, va)) {
		dev_warn(dev, "Lumia GPU SMMU probe (#43 test 4): the scratch address 0x%08x is mapped; not run\n", va);
		return;
	}
	lumia_probe.page = alloc_page(GFP_KERNEL | __GFP_ZERO);
	if (!lumia_probe.page)
		return;
	lumia_probe.phys = page_to_phys(lumia_probe.page);
	if (lumia_smmu_map(va, lumia_probe.phys, SZ_4K, IOMMU_READ | IOMMU_WRITE))
		goto free;
	for (l = 0; l < 3; l++) {
		u64 *t;

		if (!pfn_valid(PHYS_PFN(table)))
			goto unmap;
		t = phys_to_virt(table);
		lumia_probe.pte[l] = &t[(va >> shift[l]) & (l ? 0x1ff : 0x3)];
		lumia_probe.orig[l] = READ_ONCE(*lumia_probe.pte[l]);
		if ((lumia_probe.orig[l] & 3) != 3)
			goto unmap;	/* L1/L2: a table entry; L3: a page entry */
		table = lumia_probe.orig[l] & GENMASK_ULL(39, 12);
	}
	if ((lumia_probe.orig[2] & GENMASK_ULL(39, 12)) != lumia_probe.phys)
		goto unmap;
	lumia_probe.ready = true;
	return;
unmap:
	dev_warn(dev, "Lumia GPU SMMU probe (#43 test 4): the scratch page's entries are not as expected; not run\n");
	lumia_smmu_test_unmap_range(va, SZ_4K);
free:
	__free_page(lumia_probe.page);
	lumia_probe.page = NULL;
}

/* Under the bank lock, live, both banks set up with SCTLR 0: the probe groups through bank 0, then all put back */
static void lumia_smmu_probe_locked(void)
{
	const u32 va = LUMIA_SMMU_SCRATCH;
	int g, i, o;

	lumia_probe.actlr[0] = lumia_cb_rd(0, LUMIA_CB_ACTLR);
	lumia_probe.actlr[1] = lumia_cb_rd(1, LUMIA_CB_ACTLR);
	for (g = 0; g < (int)LUMIA_PROBE_GROUPS; g++) {
		lumia_cb_wr(0, LUMIA_CB_SCTLR, 0);
		lumia_cb_wr(0, LUMIA_CB_SCTLR, lumia_probe_sctlr[g]);
		for (i = 0; i < (int)LUMIA_PROBE_LEAVES; i++) {
			lumia_probe_pte(2, lumia_probe.phys | lumia_probe_leaf[i]);
			lumia_smmu_tlbi_locked();
			for (o = 0; o < 4; o++)
				lumia_probe.par[g][i][o] = lumia_smmu_ats_op_locked(0, lumia_probe_op[o], va);
			lumia_probe.back[g][i] = lumia_probe_leaf_read();
		}
	}
	lumia_cb_wr(0, LUMIA_CB_SCTLR, 0);
	lumia_cb_wr(0, LUMIA_CB_FSR, lumia_cb_rd(0, LUMIA_CB_FSR));
	for (i = 0; i < 3; i++)
		lumia_probe_pte(i, lumia_probe.orig[i]);
	lumia_smmu_tlbi_locked();
	lumia_probe.ready = false;
	lumia_probe.ran = true;
}

static bool lumia_probe_good(u64 par)
{
	return par != U64_MAX && !(par & 1) && (par & GENMASK_ULL(39, 12)) == lumia_probe.phys;
}

/*
 * A PAR in a few characters: "ok" = translated to the scratch page; a fault = its bits (TF, AFF, PF, EF, TLBMCF,
 * TLBLKF; test 3 checked this decode against an unmapped address and an AP 00 user read) and the level (PAR 33:32).
 */
static int lumia_probe_fmt(char *buf, size_t len, u64 par)
{
	static const char *const fs[6] = { "TF", "AFF", "PF", "EF", "TLBMCF", "TLBLKF" };
	int n = 0, b;

	if (par == U64_MAX)
		return scnprintf(buf, len, "timeout");
	if (!(par & 1))
		return lumia_probe_good(par) ? scnprintf(buf, len, "ok") :
			scnprintf(buf, len, "pa%llx", par & GENMASK_ULL(39, 12));
	for (b = 1; b <= 6; b++)
		if (par & BIT_ULL(b))
			n += scnprintf(buf + n, len - n, "%s", fs[b - 1]);
	return n + scnprintf(buf + n, len - n, "%s%llu", n ? "" : "F?", (par >> 32) & 3);
}

/* After the lock: log the probe, one line per SCTLR value and leaf; unmap and free the scratch page */
static void lumia_smmu_probe_report(struct device *dev)
{
	char txt[192], raw[96];
	int g, i, o, ok = 0;
	size_t n, r;

	if (!lumia_probe.page || lumia_probe.ready)
		return;		/* not prepared, or prepared but the banks failed their read-back: report nothing yet */
	if (lumia_probe.ran) {
		dev_info(dev, "Lumia GPU SMMU probe (#43 test 4): scratch 0x%08x -> page 0x%llx; io-pgtable wrote L1 %016llx "
			 "L2 %016llx L3 %016llx; ACTLR CB0 0x%08x CB1 0x%08x; TTBCR 0x%08x; per leaf: ATS1PR/PW/UR/UW (ok = "
			 "translated to the page, else fault bits and level), the leaf read back after them, the raw PARs\n",
			 LUMIA_SMMU_SCRATCH, (u64)lumia_probe.phys, lumia_probe.orig[0], lumia_probe.orig[1], lumia_probe.orig[2],
			 lumia_probe.actlr[0], lumia_probe.actlr[1], lumia_smmu.ttbcr);
		for (g = 0; g < (int)LUMIA_PROBE_GROUPS; g++) {
			for (i = 0; i < (int)LUMIA_PROBE_LEAVES; i++) {
				const u64 want = lumia_probe.phys | lumia_probe_leaf[i];

				n = 0;
				r = 0;
				for (o = 0; o < 4; o++) {
					const u64 par = lumia_probe.par[g][i][o];

					n += scnprintf(txt + n, sizeof(txt) - n, "%s%s ", o ? ", " : "", lumia_probe_opname[o]);
					n += lumia_probe_fmt(txt + n, sizeof(txt) - n, par);
					r += scnprintf(raw + r, sizeof(raw) - r, " %llx", par);
					ok += lumia_probe_good(par);
				}
				if (lumia_probe.back[g][i] == want)
					dev_info(dev, "Lumia GPU SMMU probe: SCTLR 0x%x, leaf P|0x%03llx: %s; leaf unchanged; raw%s\n",
						 lumia_probe_sctlr[g], lumia_probe_leaf[i], txt, raw);
				else
					dev_info(dev, "Lumia GPU SMMU probe: SCTLR 0x%x, leaf P|0x%03llx: %s; leaf CHANGED to %016llx; raw%s\n",
						 lumia_probe_sctlr[g], lumia_probe_leaf[i], txt, lumia_probe.back[g][i], raw);
			}
		}
		dev_info(dev, "Lumia GPU SMMU probe: done, all entries put back (%d of %d translations right)\n",
			 ok, (int)(LUMIA_PROBE_GROUPS * LUMIA_PROBE_LEAVES * 4));
	}
	lumia_smmu_test_unmap_range(LUMIA_SMMU_SCRATCH, SZ_4K);
	__free_page(lumia_probe.page);
	lumia_probe.page = NULL;
}

/*
 * a4xx_hw_init, after TrustZone restored the SMMU at this power-up (#34) and before the CP starts: set up both
 * banks and turn translation on, unless a check fails. va1/va2: two mapped GPU addresses (ring, memptrs) for the
 * hardware translation check. Returns 1 when translating.
 */
int lumia_smmu_power_up(struct msm_gpu *gpu, u64 va1, u64 va2)
{
	static const u32 ats_op[2] = { LUMIA_CB_ATS1UR, LUMIA_CB_ATS1PR };	/* bank 0: user, bank 1: privileged */
	static u64 last_par[2][3];
	static int last_v = -1;
	struct device *dev = &gpu->pdev->dev;
	/* test 6: ASID = bank number (TTBR0 bits 55:48), so the banks never share TLB entries */
	const u64 ttbr[2] = { lumia_smmu.cfg.arm_lpae_s1_cfg.ttbr, lumia_smmu.cfg_priv.arm_lpae_s1_cfg.ttbr | 1ULL << 48 };
	const u64 mair = lumia_smmu.cfg.arm_lpae_s1_cfg.mair;
	const u32 va[3] = { va1, va2, LUMIA_SMMU_NOVA };
	u64 tries[LUMIA_SCTLR_TRIES][2][3] = { }, want[3];
	u32 rb[2][5] = { }, sctlr_rb[LUMIA_SCTLR_TRIES][2] = { };
	const char *bad = NULL;
	bool tlb_ok, ats_none = false, none[2] = { false, false }, show, af = false;
	unsigned long flags;
	int cb, i, v = -1, first = lumia_sctlr_pick, last = -1;
	char txt[640];
	size_t n = 0;

	if (!lumia_smmu.ops || !lumia_smmu.ops_priv || lumia_smmu_state < 0)
		return 0;
	if (READ_ONCE(lumia_smmu_off_req)) {	/* test 7: the banks were stopped at power-down, nothing is live */
		lumia_smmu_give_up(-ECANCELED, "turned off on request (lumia_gpu_smmu_off) at a GPU power-up");
		return 0;
	}
	for (i = 0; i < 3; i++)
		want[i] = i < 2 ? lumia_smmu.ops->iova_to_phys(lumia_smmu.ops, va[i]) : 0;
	if (!want[0] || !want[1] ||
	    lumia_smmu.ops_priv->iova_to_phys(lumia_smmu.ops_priv, va[0]) != want[0] ||
	    lumia_smmu.ops_priv->iova_to_phys(lumia_smmu.ops_priv, va[1]) != want[1]) {
		lumia_smmu_give_up(-EINVAL, "the ring or memptrs is not in both GPU page tables");
		return 0;
	}
	if (lumia_smmu.cfg_priv.arm_lpae_s1_cfg.mair != mair) {
		lumia_smmu_give_up(-EINVAL, "the two GPU page tables want different MAIRs");
		return 0;
	}
	lumia_smmu_probe_prepare(dev);	/* the test 3/4 probe, only with lumia_gpu_smmu_probe=1 */

	spin_lock_irqsave(&lumia_smmu.lock, flags);
	for (cb = 0; cb < 2; cb++) {
		lumia_cb_wr(cb, LUMIA_CB_SCTLR, 0);
		lumia_cb_wr(cb, LUMIA_CB_TTBR1, 0);
		lumia_cb_wr(cb, LUMIA_CB_TTBR1 + 4, 0);
		lumia_cb_wr(cb, LUMIA_CB_TTBR0, lower_32_bits(ttbr[cb]));
		lumia_cb_wr(cb, LUMIA_CB_TTBR0 + 4, upper_32_bits(ttbr[cb]));	/* ASID in bits 55:48 */
		lumia_cb_wr(cb, LUMIA_CB_TTBCR, lumia_smmu.ttbcr);
		lumia_cb_wr(cb, LUMIA_CB_MAIR0, lower_32_bits(mair));
		lumia_cb_wr(cb, LUMIA_CB_MAIR1, upper_32_bits(mair));
		lumia_cb_wr(cb, LUMIA_CB_CONTEXTIDR, 0);
		lumia_cb_wr(cb, LUMIA_CB_FSR, lumia_cb_rd(cb, LUMIA_CB_FSR));
	}
	lumia_smmu.live = true;
	tlb_ok = lumia_smmu_tlbi_locked();
	for (cb = 0; cb < 2; cb++) {
		rb[cb][0] = lumia_cb_rd(cb, LUMIA_CB_TTBR0);
		rb[cb][1] = lumia_cb_rd(cb, LUMIA_CB_TTBR0 + 4);
		rb[cb][2] = lumia_cb_rd(cb, LUMIA_CB_TTBCR);
		rb[cb][3] = lumia_cb_rd(cb, LUMIA_CB_MAIR0);
		rb[cb][4] = lumia_cb_rd(cb, LUMIA_CB_MAIR1);
		if (rb[cb][0] != lower_32_bits(ttbr[cb]) || rb[cb][1] != upper_32_bits(ttbr[cb]) ||
		    rb[cb][2] != lumia_smmu.ttbcr || rb[cb][3] != lower_32_bits(mair) || rb[cb][4] != upper_32_bits(mair))
			bad = "a context bank did not keep its settings";
	}
	if (!tlb_ok)
		bad = "the TLB invalidation did not complete";
	if (!bad && lumia_probe.ready)
		lumia_smmu_probe_locked();	/* test 3/4 probe: ATS only, bank 0 back to SCTLR 0 afterwards */
	if (!bad) {
		/* Translation on with each SCTLR value in turn (from the last one that worked) until the checks pass */
		for (v = first; v < (int)LUMIA_SCTLR_TRIES; v++) {
			for (cb = 0; cb < 2; cb++)
				lumia_cb_wr(cb, LUMIA_CB_SCTLR, lumia_sctlr_try[v]);
			for (cb = 0; cb < 2; cb++)
				sctlr_rb[v][cb] = lumia_cb_rd(cb, LUMIA_CB_SCTLR);
			last = v;
			bad = NULL;
			for (cb = 1; cb >= 0; cb--) {	/* test 6: bank 1 first, the TLB empty before each bank's check */
				const char *b;

				lumia_smmu_tlbi_locked();
				for (i = 0; i < 3; i++)
					tries[v][cb][i] = lumia_smmu_ats_op_locked(cb, ats_op[cb], va[i]);
				if ((tries[v][cb][0] & 5) == 5 || (tries[v][cb][1] & 5) == 5)
					af = true;	/* F and AFF: an access flag fault on a mapped page */
				b = lumia_smmu_ats_bad(tries[v][cb], want, &none[cb]);
				if (b && !bad)
					bad = b;
			}
			lumia_smmu_tlbi_locked();
			ats_none = none[0] && none[1];
			if (!bad)
				break;
		}
		if (bad) {
			for (cb = 0; cb < 2; cb++)
				lumia_cb_wr(cb, LUMIA_CB_SCTLR, 0);
			lumia_smmu_tlbi_locked();
		}
	}
	spin_unlock_irqrestore(&lumia_smmu.lock, flags);
	if (lumia_probe.ready) {	/* prepared, but the banks failed their read-back: no probe this boot */
		lumia_probe.ready = false;
		lumia_probe.ran = false;
	}
	lumia_smmu_probe_report(dev);

	show = !lumia_smmu_powerups || bad || last != last_v ||
	       (last >= 0 && memcmp(last_par, tries[last], sizeof(last_par)));
	if (last >= 0)
		memcpy(last_par, tries[last], sizeof(last_par));
	last_v = last;
	for (v = first; last >= 0 && v <= last; v++)
		n += scnprintf(txt + n, sizeof(txt) - n,
			       "%sSCTLR 0x%x (reads 0x%x/0x%x): CB1 PR 0x%llx 0x%llx 0x%llx, then CB0 UR 0x%llx 0x%llx 0x%llx",
			       v == first ? "" : "; ", lumia_sctlr_try[v], sctlr_rb[v][0], sctlr_rb[v][1],
			       tries[v][1][0], tries[v][1][1], tries[v][1][2], tries[v][0][0], tries[v][0][1],
			       tries[v][0][2]);
	if (!n)
		scnprintf(txt, sizeof(txt), "not tried");
	if (show)
		dev_info(dev, "Lumia GPU SMMU (#43): TTBR0 CB0 0x%llx CB1 0x%llx TTBCR 0x%08x MAIR 0x%08x/0x%08x; read back "
			 "CB0 %08x%08x %08x %08x/%08x, CB1 %08x%08x %08x %08x/%08x; ATS of 0x%08x (want 0x%llx), 0x%08x "
			 "(want 0x%llx), 0x%08x (want fault): %s%s\n",
			 ttbr[0], ttbr[1], lumia_smmu.ttbcr, lower_32_bits(mair), upper_32_bits(mair),
			 rb[0][1], rb[0][0], rb[0][2], rb[0][3], rb[0][4], rb[1][1], rb[1][0], rb[1][2], rb[1][3], rb[1][4],
			 va[0], want[0], va[1], want[1], va[2], txt,
			 ats_none ? "; no address translation answers, the self-tests decide" : "");
	if (show && (af || bad || !lumia_smmu_powerups)) {	/* test 6: both banks' tables, at the first power-up too */
		for (cb = 0; cb < 2; cb++) {
			u64 d[2][3];

			lumia_smmu_cpu_walk(ttbr[cb], va[0], d[0]);
			lumia_smmu_cpu_walk(ttbr[cb], va[1], d[1]);
			dev_info(dev, "Lumia GPU SMMU (#43): bank %d's page table as the CPU sees it: 0x%08x: L1 %016llx L2 %016llx "
				 "L3 %016llx; 0x%08x: L1 %016llx L2 %016llx L3 %016llx (leaf AF bit 10, AP bits 7:6)\n", cb,
				 va[0], d[0][0], d[0][1], d[0][2], va[1], d[1][0], d[1][1], d[1][2]);
		}
	}
	if (bad) {
		lumia_smmu_give_up(-EIO, bad);
		return 0;
	}
	if (last != first || !lumia_smmu_sctlr)
		dev_info(dev, "Lumia GPU SMMU (#43): translations right with SCTLR 0x%x in both banks\n", lumia_sctlr_try[last]);
	lumia_sctlr_pick = last;
	lumia_smmu_sctlr = lumia_sctlr_try[last];
	if (!lumia_smmu_powerups++)
		dev_info(dev, "Lumia GPU SMMU (#43): translating (bank 0: user leaves, ASID 0; bank 1: privileged leaves, ASID 1; faults read 0 / drop)\n");
	lumia_smmu_state = 1;
	return 1;
}

/* Unmap [iova, iova + len) from one page table (no TLB invalidation) */
static void lumia_smmu_unmap_ops(struct io_pgtable_ops *ops, u64 iova, size_t len)
{
	while (len) {
		size_t pgsize = (!(iova & (SZ_2M - 1)) && len >= SZ_2M) ? SZ_2M : SZ_4K;
		size_t count = pgsize == SZ_2M ? len / SZ_2M :
			       min_t(size_t, len, SZ_2M - (iova & (SZ_2M - 1))) / SZ_4K;
		size_t done = ops->unmap_pages(ops, iova, pgsize, count, NULL);

		if (!done) {
			pr_err_ratelimited("msm8992 GPU SMMU: nothing mapped at 0x%llx\n", iova);
			done = SZ_4K;
		} else if (ops == lumia_smmu.ops) {	/* test 7 */
			atomic_sub(done / SZ_1K, pgsize == SZ_2M ? &lumia_smmu_kib_2m : &lumia_smmu_kib_4k);
		}
		iova += done;
		len -= min_t(size_t, len, done);
	}
}

/* Map [iova, iova + len) to phys in one page table (4K and 2M pages) */
static int lumia_smmu_map_ops(struct io_pgtable_ops *ops, u64 iova, phys_addr_t phys, size_t len, int prot)
{
	const u64 start = iova;

	while (len) {
		size_t pgsize, count, mapped = 0;
		int ret;

		if (!((iova | phys) & (SZ_2M - 1)) && len >= SZ_2M) {
			pgsize = SZ_2M;
			count = len / SZ_2M;
		} else {
			pgsize = SZ_4K;
			count = ((iova ^ phys) & (SZ_2M - 1)) ? len / SZ_4K :
				min_t(size_t, len, SZ_2M - (iova & (SZ_2M - 1))) / SZ_4K;
		}
		ret = ops->map_pages(ops, iova, phys, pgsize, count, prot, GFP_KERNEL, &mapped);
		if (mapped && ops == lumia_smmu.ops)	/* test 7 */
			atomic_add(mapped / SZ_1K, pgsize == SZ_2M ? &lumia_smmu_kib_2m : &lumia_smmu_kib_4k);
		iova += mapped;
		phys += mapped;
		len -= mapped;
		if (ret || !mapped) {
			if (iova > start)
				lumia_smmu_unmap_ops(ops, start, iova - start);
			return ret ? ret : -EINVAL;
		}
	}
	return 0;
}

/* Map [iova, iova + len) to phys in both page tables: bank 0's with user leaves, bank 1's with privileged ones */
static int lumia_smmu_map(u64 iova, phys_addr_t phys, size_t len, int prot)
{
	int ret = lumia_smmu_map_ops(lumia_smmu.ops, iova, phys, len, prot & ~IOMMU_PRIV);

	atomic_inc(&lumia_smmu_maps);	/* test 7 */
	if (!ret && lumia_smmu.ops_priv) {
		ret = lumia_smmu_map_ops(lumia_smmu.ops_priv, iova, phys, len, prot | IOMMU_PRIV);
		if (ret)
			lumia_smmu_unmap_ops(lumia_smmu.ops, iova, len);
	}
	return ret;
}

/* Unmap [iova, iova + len) from both page tables and invalidate */
void lumia_smmu_test_unmap_range(u64 iova, size_t len)
{
	lumia_smmu_unmap_ops(lumia_smmu.ops, iova, len);
	if (lumia_smmu.ops_priv)
		lumia_smmu_unmap_ops(lumia_smmu.ops_priv, iova, len);
	lumia_smmu_flush();
}

/* Self-tests (a4xx_gpu.c): one page at iova -> phys */
int lumia_smmu_test_map(u64 iova, phys_addr_t phys)
{
	int ret = lumia_smmu_map(iova, phys, SZ_4K, IOMMU_READ | IOMMU_WRITE);

	lumia_smmu_flush();
	return ret;
}

/* The GPU VM's two page tables (test 5: bank 0 user leaves, bank 1 privileged); the banks are set up at power-ups */
static void lumia_smmu_create(struct msm_gpu *gpu, struct platform_device *pdev)
{
	const typeof(lumia_smmu.cfg.arm_lpae_s1_cfg.tcr) *t;

	lumia_smmu.cfg = (struct io_pgtable_cfg) {
		.pgsize_bitmap = SZ_4K | SZ_2M,
		.ias = 32,
		.oas = 40,
		.coherent_walk = false,
		.tlb = &lumia_smmu_tlb_ops,
		.iommu_dev = &pdev->dev,
	};
	lumia_smmu.cfg_priv = lumia_smmu.cfg;
	lumia_smmu.ops = alloc_io_pgtable_ops(ARM_32_LPAE_S1, &lumia_smmu.cfg, &lumia_smmu);
	lumia_smmu.ops_priv = lumia_smmu.ops ? alloc_io_pgtable_ops(ARM_32_LPAE_S1, &lumia_smmu.cfg_priv, &lumia_smmu) : NULL;
	if (!lumia_smmu.ops_priv) {
		if (lumia_smmu.ops)
			free_io_pgtable_ops(lumia_smmu.ops);
		lumia_smmu.ops = NULL;
		lumia_smmu_state = -ENOMEM;
		DRM_DEV_ERROR(&pdev->dev, "Lumia GPU SMMU (#43): no page tables; GPU addresses stay physical\n");
		return;
	}
	lumia_smmu.mmio = gpu->mmio;
	t = &lumia_smmu.cfg.arm_lpae_s1_cfg.tcr;
	/* AArch32 long-descriptor format: T0SZ 0 (the whole 4 GiB through TTBR0, as the vendor kernel), no TTBR1 walks */
	lumia_smmu.ttbcr = LUMIA_TTBCR_EAE | LUMIA_TTBCR_EPD1 | (t->sh << 12) | (t->orgn << 10) | (t->irgn << 8);
	DRM_DEV_INFO(&pdev->dev, "Lumia GPU SMMU (#43): page tables at 0x%llx (bank 0, user leaves) and 0x%llx (bank 1, "
		     "privileged leaves) (TTBCR 0x%08x, MAIR 0x%016llx); buffers keep their physical addresses\n",
		     lumia_smmu.cfg.arm_lpae_s1_cfg.ttbr, lumia_smmu.cfg_priv.arm_lpae_s1_cfg.ttbr, lumia_smmu.ttbcr,
		     lumia_smmu.cfg.arm_lpae_s1_cfg.mair);
}

static void lumia_smmu_destroy(void)
{
	lumia_smmu_give_up(0, "the GPU VM is going away");
	free_io_pgtable_ops(lumia_smmu.ops_priv);
	free_io_pgtable_ops(lumia_smmu.ops);
	lumia_smmu.ops_priv = NULL;
	lumia_smmu.ops = NULL;
}

static int lumia_phys_map(struct msm_mmu *mmu, uint64_t iova, struct sg_table *sgt,
'''
edit('adreno/adreno_gpu.c',
     'static int lumia_phys_map(struct msm_mmu *mmu, uint64_t iova, struct sg_table *sgt,\n',
     LUMIA_SMMU)
edit('adreno/adreno_gpu.c',
     '\t\tnext = sg_phys(sg) + sg->length;\n\t}\n\treturn 0;\n}\n\nstatic int lumia_phys_unmap(struct msm_mmu *mmu, uint64_t iova, size_t len)\n{\n\treturn 0;\n}\n',
     '\t\tnext = sg_phys(sg) + sg->length;\n\t}\n'
     '\tif (lumia_smmu.ops && lumia_smmu_state >= 0) {\t/* Lumia #43: the same address in the GPU page table */\n'
     '\t\tint ret = lumia_smmu_map(iova, iova, len, prot & ~IOMMU_PRIV);\n'
     '\n'
     '\t\tif (ret)\n'
     '\t\t\tlumia_smmu_give_up(ret, "a buffer could not be put in the GPU page table");\n'
     '\t}\n'
     '\treturn 0;\n}\n\n'
     'static int lumia_phys_unmap(struct msm_mmu *mmu, uint64_t iova, size_t len)\n{\n'
     '\tif (lumia_smmu.ops && lumia_smmu_state >= 0)\t/* Lumia #43 */\n'
     '\t\tlumia_smmu_test_unmap_range(iova, len);\n'
     '\treturn 0;\n}\n')
edit('adreno/adreno_gpu.c',
     'static void lumia_phys_destroy(struct msm_mmu *mmu)\n{\n\tlumia_gpu_phys_vm = NULL;\n',
     'static void lumia_phys_destroy(struct msm_mmu *mmu)\n{\n'
     '\tif (lumia_smmu.ops)\t/* Lumia #43 */\n'
     '\t\tlumia_smmu_destroy();\n'
     '\tlumia_gpu_phys_vm = NULL;\n')
edit('adreno/adreno_gpu.c',
     '\t\tlumia_phys_dev = &pdev->dev;\t/* contiguous blocks: CMA through a device without IOMMU */\n',
     '\t\tlumia_phys_dev = &pdev->dev;\t/* contiguous blocks: CMA through a device without IOMMU */\n'
     '\tif (lumia_smmu_on && !lumia_smmu.ops)\t/* Lumia #43: before the first buffer is mapped */\n'
     '\t\tlumia_smmu_create(gpu, pdev);\n')
edit('msm_gem.h',
     'extern struct drm_gpuvm *lumia_gpu_phys_vm;\t/* Lumia #31: the GPU VM whose addresses are physical */\n',
     'extern struct drm_gpuvm *lumia_gpu_phys_vm;\t/* Lumia #31: the GPU VM whose addresses are physical */\n'
     '/* Lumia #43: the MSM8992 GPU SMMU, run by msm (adreno_gpu.c) */\n'
     'extern int lumia_smmu_on;\t/* parameter lumia_gpu_smmu */\n'
     'void lumia_smmu_stop(struct msm_gpu *gpu);\n'
     'int lumia_smmu_power_up(struct msm_gpu *gpu, u64 va1, u64 va2);\n'
     'bool lumia_smmu_translating(void);\n'
     'void lumia_smmu_give_up(int why, const char *what);\n'
     'u32 lumia_smmu_take_fault(u64 *far);\n'
     'int lumia_smmu_test_map(u64 iova, phys_addr_t phys);\n'
     'void lumia_smmu_test_unmap_range(u64 iova, size_t len);\n')

# a4xx: stop at power-down and at a repeated hw_init, set up after the #34 restore and check, self-tests 3 and 4
edit('adreno/a4xx_gpu.c',
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop != 1 &&\n'
     '\t    lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm)\t/* Lumia #34: before any GPU memory access */\n'
     '\t\tlumia_gpu_restore_sec(gpu);\n',
     '\tif (adreno_is_a418(adreno_gpu))\t/* Lumia #43: a hw_init without a power-down since the last: pass-through first */\n'
     '\t\tlumia_smmu_stop(gpu);\n'
     '\tif (adreno_is_a418(adreno_gpu) && lumia_gpu_stop != 1 &&\n'
     '\t    lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm)\t/* Lumia #34: before any GPU memory access */\n'
     '\t\tlumia_gpu_restore_sec(gpu);\n')
edit('adreno/a4xx_gpu.c',
     '\t\tdev_info(&gpu->pdev->dev, "Lumia GPU SMMU: restored, context banks 0/1 not translating "\n'
     '\t\t\t "(SCTLR 0x%08x/0x%08x): starting the CP\\n", s0, s1);\n'
     '\t}\n',
     '\t\tdev_info(&gpu->pdev->dev, "Lumia GPU SMMU: restored, context banks 0/1 not translating "\n'
     '\t\t\t "(SCTLR 0x%08x/0x%08x): starting the CP\\n", s0, s1);\n'
     '\t\tif (lumia_smmu_on)\t/* Lumia #43: translation on before the CP starts */\n'
     '\t\t\tlumia_smmu_power_up(gpu, gpu->rb[0]->iova, gpu->rb[0]->memptrs_iova);\n'
     '\t}\n')
edit('adreno/a4xx_gpu.c',
     '\tif (adreno_is_a418(adreno_gpu) && lumia_sptp_on) {\t/* Lumia #31/#32: SW_COLLAPSE while the clocks run */\n',
     '\tif (adreno_is_a418(adreno_gpu))\t/* Lumia #43: faults logged, banks to pass-through, not touched until restored */\n'
     '\t\tlumia_smmu_stop(gpu);\n'
     '\tif (adreno_is_a418(adreno_gpu) && lumia_sptp_on) {\t/* Lumia #31/#32: SW_COLLAPSE while the clocks run */\n')
LUMIA_SMMU_SELFTEST = r'''/*
 * Lumia #43 test 5: the CP failed while the GPU SMMU translated (CP init or a self-test did not finish). Log both
 * banks' faults (privileged or user, read or write), turn translation off for the boot, reset the GPU core as
 * a4xx_recover does, and let a4xx_hw_init run again on physical addresses: once per boot. false: done already.
 */
static bool lumia_smmu_retry_physical(struct msm_gpu *gpu, const char *what)
{
	static bool done;
	u64 far;

	if (done)
		return false;
	done = true;
	dev_err(&gpu->pdev->dev, "Lumia GPU SMMU (#43): %s did not finish while translating (CP_RB_RPTR 0x%x, "
		"RBBM_STATUS 0x%08x); faults below; resetting the GPU core, starting again on physical addresses\n",
		what, gpu_read(gpu, REG_A4XX_CP_RB_RPTR), gpu_read(gpu, REG_A4XX_RBBM_STATUS));
	lumia_smmu_take_fault(&far);
	lumia_smmu_give_up(-EIO, "the CP did not finish while translating");
	gpu_write(gpu, REG_A4XX_RBBM_SW_RESET_CMD, 1);
	gpu_read(gpu, REG_A4XX_RBBM_SW_RESET_CMD);
	gpu_write(gpu, REG_A4XX_RBBM_SW_RESET_CMD, 0);
	return true;
}

/*
 * Lumia patch #43, self-tests 3 and 4 (first power-up, translating): three own pages P, Q, R. 3: the address phys(Q)
 * is mapped to P; a CP write to it must land in P (in Q: the GPU stream bypasses the context banks). 4: a CP write
 * to the unmapped address phys(R) must not land and must leave a fault. Translated or not, every write lands in one
 * of the three pages. A failed check turns translation off; only a CP that does not finish keeps the GPU off.
 */
static int lumia_a4xx_smmu_selftest(struct msm_gpu *gpu)
{
	const u32 magic3 = 0x534d4d55, magic4 = 0x46415554;
	struct msm_ringbuffer *ring = gpu->rb[0];
	struct device *dev = &gpu->pdev->dev;
	u32 *p, p0, q0, r0, fsr;
	dma_addr_t pa;
	u64 far;
	int i;

	p = dma_alloc_coherent(dev, 3 * SZ_4K, &pa, GFP_KERNEL);
	if (!p) {
		dev_err(dev, "Lumia GPU SMMU self-tests 3/4: no memory, not run\n");
		return 0;
	}
	memset(p, 0, 3 * SZ_4K);
	wmb();
	dev_info(dev, "Lumia GPU SMMU self-tests: P 0x%llx, Q 0x%llx, R 0x%llx (physical)\n",
		 (u64)pa, (u64)pa + SZ_4K, (u64)pa + 2 * SZ_4K);
	if (lumia_smmu_test_map(pa + SZ_4K, pa)) {
		lumia_smmu_give_up(-ENOMEM, "self-test 3 could not map its page");
		goto out;
	}
	lumia_smmu_take_fault(&far);

	OUT_PKT3(ring, CP_MEM_WRITE, 2);
	OUT_RING(ring, lower_32_bits(pa + SZ_4K));
	OUT_RING(ring, magic3);
	OUT_PKT3(ring, CP_WAIT_FOR_IDLE, 1);
	OUT_RING(ring, 0x00000000);
	adreno_flush(gpu, ring, REG_A4XX_CP_RB_WPTR);
	if (!a4xx_idle(gpu)) {
		dev_err(dev, "Lumia GPU SMMU self-test 3 FAILED: the CP did not finish the write; the GPU stays off\n");
		return -EIO;	/* the pages are not freed: the GPU may still write */
	}
	for (i = 0; i < 100; i++) {
		rmb();
		if (READ_ONCE(p[0]) == magic3 || READ_ONCE(p[SZ_4K / 4]) == magic3)
			break;
		udelay(100);
	}
	p0 = READ_ONCE(p[0]);
	q0 = READ_ONCE(p[SZ_4K / 4]);
	fsr = lumia_smmu_take_fault(&far);
	lumia_smmu_test_unmap_range(pa + SZ_4K, SZ_4K);
	if (p0 == magic3 && q0 == 0) {
		dev_info(dev, "Lumia GPU SMMU self-test 3 passed: the GPU write to 0x%llx landed in the page mapped there "
			 "(0x%llx), not at that physical address: GPU addresses are translated\n", (u64)pa + SZ_4K, (u64)pa);
	} else if (q0 == magic3) {
		lumia_smmu_give_up(-ENXIO, "self-test 3: the write landed at its physical address, the GPU stream bypasses the context banks");
		goto out;
	} else {
		dev_err(dev, "Lumia GPU SMMU self-test 3: P 0x%08x, Q 0x%08x, FSR 0x%08x FAR 0x%llx\n", p0, q0, fsr, far);
		lumia_smmu_give_up(-EIO, "self-test 3: the write landed nowhere");
		goto out;
	}

	OUT_PKT3(ring, CP_MEM_WRITE, 2);
	OUT_RING(ring, lower_32_bits(pa + 2 * SZ_4K));
	OUT_RING(ring, magic4);
	OUT_PKT3(ring, CP_WAIT_FOR_IDLE, 1);
	OUT_RING(ring, 0x00000000);
	adreno_flush(gpu, ring, REG_A4XX_CP_RB_WPTR);
	if (!a4xx_idle(gpu)) {
		dev_err(dev, "Lumia GPU SMMU self-test 4 FAILED: the CP did not finish the write to an unmapped address; the GPU stays off\n");
		return -EIO;
	}
	udelay(1000);
	rmb();
	r0 = READ_ONCE(p[2 * SZ_4K / 4]);
	fsr = lumia_smmu_take_fault(&far);
	if (r0 == magic4)
		lumia_smmu_give_up(-ENXIO, "self-test 4: a write to an unmapped address landed");
	else if (!fsr)
		dev_warn(dev, "Lumia GPU SMMU self-test 4: the write to unmapped 0x%llx was dropped, but no fault was recorded\n",
			 (u64)pa + 2 * SZ_4K);
	else
		dev_info(dev, "Lumia GPU SMMU self-test 4 passed: the write to unmapped 0x%llx was blocked (FSR 0x%08x, FAR 0x%llx%s)\n",
			 (u64)pa + 2 * SZ_4K, fsr, far, far == pa + 2 * SZ_4K ? "" : ", not that address");
out:
	dma_free_coherent(dev, 3 * SZ_4K, p, pa);
	return 0;
}

static int lumia_a4xx_selftest(struct msm_gpu *gpu)
'''
edit('adreno/a4xx_gpu.c', 'static int lumia_a4xx_selftest(struct msm_gpu *gpu)\n', LUMIA_SMMU_SELFTEST)
edit('adreno/a4xx_gpu.c',
     '\tdev_info(dev, "Lumia GPU self-test 2 passed: GPU memory writes land at their physical address\\n");\n'
     '\tlumia_st_result = 0;\n',
     '\tdev_info(dev, "Lumia GPU self-test 2 passed: GPU memory writes land at their physical address\\n");\n'
     '\tif (lumia_smmu_translating() && lumia_a4xx_smmu_selftest(gpu))\t/* Lumia #43 */\n'
     '\t\treturn lumia_st_result;\t/* the CP did not finish: the GPU stays off */\n'
     '\tlumia_st_result = 0;\n')

# 43, test 5: the CP falls back to physical addresses once if it fails while translating (lumia_smmu_retry_physical).
#     The anchors are the text as #31, #32 and #34 leave it.
edit('adreno/a4xx_gpu.c',
     '\tif (!a4xx_me_init(gpu)) {\n\t\tif (lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm) {\t/* Lumia #31 */\n',
     '\tif (!a4xx_me_init(gpu)) {\n'
     '\t\tif (lumia_smmu_translating()) {\t/* Lumia #43 test 5 */\n'
     '\t\t\tlumia_gpu_regs(gpu, "after ME_INIT failed while translating");\n'
     '\t\t\tif (lumia_smmu_retry_physical(gpu, "CP init (ME_INIT)"))\n'
     '\t\t\t\treturn a4xx_hw_init(gpu);\n'
     '\t\t}\n'
     '\t\tif (lumia_gpu_phys_vm && lumia_gpu_phys_vm == gpu->vm) {\t/* Lumia #31 */\n')
edit('adreno/a4xx_gpu.c',
     '\t\tbool first = lumia_st_result > 0;\n'
     '\n'
     '\t\tret = lumia_a4xx_selftest(gpu);\n'
     '\t\tif (first)\t/* Lumia #34: fault status of the first GPU memory accesses */\n'
     '\t\t\tlumia_gpu_smmu(gpu, ret ? "after the failed self-test" : "after the self-test");\n'
     '\t\treturn ret;\n',
     '\t\tbool first = lumia_st_result > 0;\n'
     '\t\tbool smmu = lumia_smmu_translating();\t/* Lumia #43 test 5 */\n'
     '\n'
     '\t\tret = lumia_a4xx_selftest(gpu);\n'
     '\t\tif (first)\t/* Lumia #34: fault status of the first GPU memory accesses */\n'
     '\t\t\tlumia_gpu_smmu(gpu, ret ? "after the failed self-test" : "after the self-test");\n'
     '\t\tif (ret < 0 && smmu && lumia_smmu_retry_physical(gpu, "a GPU self-test")) {\t/* Lumia #43 test 5 */\n'
     '\t\t\tlumia_st_result = 1;\t/* self-tests 1/2 again, on physical addresses */\n'
     '\t\t\treturn a4xx_hw_init(gpu);\n'
     '\t\t}\n'
     '\t\treturn ret;\n')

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

# 46. Counters for #44 (GPU IOMMU test 3): read-only msm parameters lumia_phys_purged / lumia_phys_purged_kib
#     (buffers on the physical VM purged by the shrinker, and their size) and lumia_phys_nospc (GPU address
#     allocations on the physical VM that failed with -ENOSPC, the failure #44 fixed; the first five are logged with
#     the range asked for).
edit('msm_gem.c',
     '\tput_iova_spaces(obj, NULL, lumia_gpu_phys_vm != NULL, "purge");\t/* Lumia #44: free the range too */\n',
     '\tput_iova_spaces(obj, NULL, lumia_gpu_phys_vm != NULL, "purge");\t/* Lumia #44: free the range too */\n'
     '\tif (lumia_gpu_phys_vm) {\t/* Lumia #46 */\n'
     '\t\tWRITE_ONCE(lumia_phys_purged, READ_ONCE(lumia_phys_purged) + 1);\n'
     '\t\tWRITE_ONCE(lumia_phys_purged_kib, READ_ONCE(lumia_phys_purged_kib) + (obj->size >> 10));\n'
     '\t}\n')
edit('msm_gem.c',
     'void msm_gem_purge(struct drm_gem_object *obj)\n',
     '/* Lumia #46: counters for #44 (purged buffers on the physical VM, -ENOSPC GPU address allocations there) */\n'
     'unsigned int lumia_phys_purged, lumia_phys_purged_kib, lumia_phys_nospc;\n'
     'module_param(lumia_phys_purged, uint, 0444);\n'
     'module_param(lumia_phys_purged_kib, uint, 0444);\n'
     'module_param(lumia_phys_nospc, uint, 0444);\n'
     '\n'
     'void lumia_phys_nospc_seen(u64 start, u64 end, size_t size)\n'
     '{\n'
     '\tunsigned int n = READ_ONCE(lumia_phys_nospc) + 1;\n'
     '\n'
     '\tWRITE_ONCE(lumia_phys_nospc, n);\n'
     '\tif (n <= 5)\n'
     '\t\tpr_warn("msm8992 GPU: no free GPU address for a %zu KiB buffer in 0x%llx-0x%llx on the physical VM (-ENOSPC, %u)\\n",\n'
     '\t\t\tsize >> 10, start, end, n);\n'
     '}\n'
     '\n'
     'void msm_gem_purge(struct drm_gem_object *obj)\n')
edit('msm_gem.h',
     'extern struct drm_gpuvm *lumia_gpu_phys_vm;\t/* Lumia #31: the GPU VM whose addresses are physical */\n',
     'extern struct drm_gpuvm *lumia_gpu_phys_vm;\t/* Lumia #31: the GPU VM whose addresses are physical */\n'
     'extern unsigned int lumia_phys_purged, lumia_phys_purged_kib, lumia_phys_nospc;\t/* Lumia #46 */\n'
     'void lumia_phys_nospc_seen(u64 start, u64 end, size_t size);\n')
edit('msm_gem_vma.c',
     '\t\tif (ret)\n\t\t\tgoto err_free_vma;\n\n\t\trange_start = vma->node.start;\n',
     '\t\tif (ret) {\n'
     '\t\t\tif (ret == -ENOSPC && gpuvm == lumia_gpu_phys_vm)\t/* Lumia #46 */\n'
     '\t\t\t\tlumia_phys_nospc_seen(range_start, range_end, obj->size);\n'
     '\t\t\tgoto err_free_vma;\n'
     '\t\t}\n\n\t\trange_start = vma->node.start;\n')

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

# 47. GPU IOMMU tests 8/9: where the translated frame-rate cost comes from. Test 7: glxgears 103 FPS translated,
#     149 FPS physical at the same GPU clock, while a GPU-bound offscreen load (lumia-gl-test) did not slow down.
#     Every GPU address is the buffer's physical address, so only a buffer's 2 MiB-aligned middle maps with
#     2 MiB blocks: buffers under 2 MiB and the ends of bigger ones use 4 KiB pages. Test 8 also started big
#     buffers on a 2 MiB boundary (1 MiB more CMA each, lumia_gpu_align_2m): its only boot had a GPU hang after a
#     read from an unmapped 2 MiB block at the start of a moved buffer, then KWin restarted compositing for the
#     rest of the boot (0 hangs in 28 other desktop boots). That alignment is REMOVED (test 9); only counters stay:
#     contiguous allocations of 2 MiB or more and how many start on 2 MiB (msm_gem.c), and the live mapped
#     buffers under 2 MiB (count, KiB) and of 2 MiB or more (count, KiB of their ends in 4 KiB pages).
LUMIA_CONTIG_COUNT = r'''/* Lumia patch #47 (GPU IOMMU test 9): contiguous allocations of 2 MiB or more, and how many start on a
 * 2 MiB boundary (their middles map with 2 MiB blocks in the GPU SMMU, where GPU address = physical address) */
static atomic_t lumia_contig_big, lumia_contig_big_2m;
static int lumia_contig_get(char *buf, const struct kernel_param *kp)
{
	return scnprintf(buf, PAGE_SIZE, "%d\n", atomic_read((atomic_t *)kp->arg));
}
static const struct kernel_param_ops lumia_contig_ops = { .get = lumia_contig_get };
module_param_cb(lumia_contig_big, &lumia_contig_ops, &lumia_contig_big, 0444);
module_param_cb(lumia_contig_big_2m, &lumia_contig_ops, &lumia_contig_big_2m, 0444);

'''
LUMIA_ACCOUNT = r'''/* Lumia #47 (test 8): live GPU buffers in the page table, under 2 MiB (all in 4 KiB pages) and of 2 MiB or
 * more (KiB of their ends outside the 2 MiB-aligned middle, in 4 KiB pages) */
static atomic_t lumia_smmu_bufs_small, lumia_smmu_kib_small, lumia_smmu_bufs_big, lumia_smmu_kib_4k_big;
module_param_cb(lumia_smmu_bufs_small, &lumia_atomic_ops, &lumia_smmu_bufs_small, 0444);
module_param_cb(lumia_smmu_kib_small, &lumia_atomic_ops, &lumia_smmu_kib_small, 0444);
module_param_cb(lumia_smmu_bufs_big, &lumia_atomic_ops, &lumia_smmu_bufs_big, 0444);
module_param_cb(lumia_smmu_kib_4k_big, &lumia_atomic_ops, &lumia_smmu_kib_4k_big, 0444);
static void lumia_smmu_account(u64 iova, size_t len, int sign)
{
	size_t ends;

	if (len < SZ_2M) {
		atomic_add(sign, &lumia_smmu_bufs_small);
		atomic_add(sign * (int)(len / SZ_1K), &lumia_smmu_kib_small);
		return;
	}
	ends = ((SZ_2M - (iova & (SZ_2M - 1))) & (SZ_2M - 1)) + ((iova + len) & (SZ_2M - 1));
	atomic_add(sign, &lumia_smmu_bufs_big);
	atomic_add(sign * (int)(min_t(size_t, ends, len) / SZ_1K), &lumia_smmu_kib_4k_big);
}
'''
edit('msm_gem.c',
     '#include <linux/dma-mapping.h>\t/* Lumia #24 */\n',
     '#include <linux/dma-mapping.h>\t/* Lumia #24 */\n#include <linux/sizes.h>\t/* Lumia #47 */\n')
edit('msm_gem.c',
     '/* Lumia patch #24: the MSM8992 MDP fetch bypasses its IOMMU, so a scanout buffer is one physically\n',
     LUMIA_CONTIG_COUNT +
     '/* Lumia patch #24: the MSM8992 MDP fetch bypasses its IOMMU, so a scanout buffer is one physically\n')
edit('msm_gem.c',
     '\tmsm_obj->lumia_contig = true;\n\tphys = page_to_phys(first);\n',
     '\tmsm_obj->lumia_contig = true;\n\tphys = page_to_phys(first);\n'
     '\tif (obj->size >= SZ_2M) {\t/* Lumia #47: counted only */\n'
     '\t\tatomic_inc(&lumia_contig_big);\n'
     '\t\tif (!(phys & (SZ_2M - 1)))\n'
     '\t\t\tatomic_inc(&lumia_contig_big_2m);\n'
     '\t}\n')
edit('adreno/adreno_gpu.c',
     'module_param_cb(lumia_smmu_maps, &lumia_atomic_ops, &lumia_smmu_maps, 0444);\n',
     'module_param_cb(lumia_smmu_maps, &lumia_atomic_ops, &lumia_smmu_maps, 0444);\n' + LUMIA_ACCOUNT)
edit('adreno/adreno_gpu.c',
     '\t\tif (ret)\n\t\t\tlumia_smmu_give_up(ret, "a buffer could not be put in the GPU page table");\n\t}\n',
     '\t\tif (ret)\n\t\t\tlumia_smmu_give_up(ret, "a buffer could not be put in the GPU page table");\n'
     '\t\telse\n\t\t\tlumia_smmu_account(iova, len, 1);\t/* Lumia #47 */\n\t}\n')
edit('adreno/adreno_gpu.c',
     '\tif (lumia_smmu.ops && lumia_smmu_state >= 0)\t/* Lumia #43 */\n\t\tlumia_smmu_test_unmap_range(iova, len);\n',
     '\tif (lumia_smmu.ops && lumia_smmu_state >= 0) {\t/* Lumia #43 */\n'
     '\t\tlumia_smmu_test_unmap_range(iova, len);\n'
     '\t\tlumia_smmu_account(iova, len, -1);\t/* Lumia #47 */\n\t}\n')

# 48. GPU IOMMU: a shared buffer was unmapped under a queued GPU job (tests 8 and 11: a GPU hang during desktop
#     start, then an SMMU fault "user read, level 2" inside a 16 MiB screen buffer that was just freed and made
#     again, then KWin re-initialising GL all boot). The A4xx has no per-process VMs, so every context uses the
#     one physical VM (#31). msm_gem_close() waits for the buffer's fences WITHOUT locks, then takes the VM and
#     object locks and unmaps it from ctx->vm. A submit from another context (it locks the objects, pins, attaches
#     its fence and queues the job in one locked section) that runs in between leaves a GPU job reading a buffer
#     that close then unmaps: harmless on physical addresses, a translation fault with the SMMU on. Skipping the
#     teardown is not possible (the VMA's drm_gpuvm_bo holds a GEM reference: the buffer would never be freed).
#     Fix: on the physical VM, check again under the locks; if a fence is still pending, drop the locks, wait and
#     retry, so the buffer is unmapped only when idle under the lock (a later submit maps it again). msm
#     parameter lumia_close_rewait counts the races caught.
LUMIA_CLOSE_REWAIT = r'''/* Lumia patch #48: on the physical VM (one VM for every context, #31) close must not unmap a buffer that a
 * submit from another context pinned after close's unlocked wait; lumia_close_rewait counts those races */
static atomic_t lumia_close_rewait;
static int lumia_close_rewait_get(char *buf, const struct kernel_param *kp)
{
	return scnprintf(buf, PAGE_SIZE, "%d\n", atomic_read(&lumia_close_rewait));
}
static const struct kernel_param_ops lumia_close_rewait_ops = { .get = lumia_close_rewait_get };
module_param_cb(lumia_close_rewait, &lumia_close_rewait_ops, NULL, 0444);

'''
edit('msm_gem.c',
     'static void msm_gem_close(struct drm_gem_object *obj, struct drm_file *file)\n{\n',
     LUMIA_CLOSE_REWAIT +
     'static void msm_gem_close(struct drm_gem_object *obj, struct drm_file *file)\n{\n')
edit('msm_gem.c',
     '\tdma_resv_wait_timeout(obj->resv, DMA_RESV_USAGE_BOOKKEEP, false,\n'
     '\t\t\t      MAX_SCHEDULE_TIMEOUT);\n'
     '\n'
     '\tmsm_gem_lock_vm_and_obj(&exec, obj, ctx->vm);\n'
     '\tput_iova_spaces(obj, ctx->vm, true, "close");\n',
     '\tfor (;;) {\t/* Lumia #48 */\n'
     '\t\tdma_resv_wait_timeout(obj->resv, DMA_RESV_USAGE_BOOKKEEP, false,\n'
     '\t\t\t\t      MAX_SCHEDULE_TIMEOUT);\n'
     '\n'
     '\t\tmsm_gem_lock_vm_and_obj(&exec, obj, ctx->vm);\n'
     '\t\tif (ctx->vm != lumia_gpu_phys_vm ||\n'
     '\t\t    dma_resv_test_signaled(obj->resv, DMA_RESV_USAGE_BOOKKEEP))\n'
     '\t\t\tbreak;\n'
     '\t\t/* a submit from another context got in after the wait: wait for its job too */\n'
     '\t\tdrm_exec_fini(&exec);\n'
     '\t\tatomic_inc(&lumia_close_rewait);\n'
     '\t}\n'
     '\tput_iova_spaces(obj, ctx->vm, true, "close");\n')

# 49. Clean-up (2026-12-19): the "[dpu error]invalid vbif" lines at DPU start and at every modeset. #5 leaves
#     hw_vbif NULL on the 8992 on purpose (the VBIF is not CPU-accessible: reading it hung the SoC), and
#     dpu_vbif_set_qos_remap logs an error for that before it returns. On the 8992 it now returns quietly;
#     nothing else changes (the QoS remap stays as the bootloader set it, as before).
edit('disp/dpu1/dpu_vbif.c',
     '\tvbif = dpu_kms->hw_vbif;\n\n\tif (!vbif || !vbif->cap) {\n\t\tDPU_ERROR("invalid vbif\\n");\n\t\treturn;\n\t}\n',
     '\tvbif = dpu_kms->hw_vbif;\n\n'
     '\tif (!vbif && dpu_kms->catalog == &dpu_msm8992_cfg)\t/* Lumia #49: no VBIF on purpose (#5) */\n'
     '\t\treturn;\n'
     '\tif (!vbif || !vbif->cap) {\n\t\tDPU_ERROR("invalid vbif\\n");\n\t\treturn;\n\t}\n')

# 50. GPU IOMMU step 2 (2026-12-19; design in HANDOFF, GPU item 5; user: "Yes, build it"). With msm parameter
#     lumia_gpu_smmu=2, GPU buffers come from ordinary (shmem) pages and get their GPU address from the VM's allocator
#     instead of their physical address; only scanout buffers stay one contiguous CMA block (#24: the MDP fetches
#     physically). That lets cma= shrink later. There is no physical fallback in this mode: a buffer in scattered pages
#     cannot be reached physically, and an untranslated GPU address would reach whatever physical memory has that
#     number. So in step 2:
#     - the CP starts only after lumia_smmu_power_up has both banks translating and checked (address translations of
#       the ring and memptrs through both banks against the page tables); otherwise hw_init fails, the GPU stays off;
#     - lumia_smmu_give_up leaves the banks translating while the GPU is powered (SCTLR 0 would send GPU addresses to
#       physical memory); the next power-up then refuses to start the CP;
#     - a CP failure while translating (ME_INIT, self-tests 1-4) halts the ME and resets the GPU core, and the GPU
#       stays off for the boot (instead of #43's one retry on physical addresses);
#     - lumia_gpu_smmu_off is ignored, and buffer maps and unmaps keep both page tables right whatever the state.
#     Self-test 3 still writes to GPU address phys(Q) mapped to P (a stream that bypassed the banks would write into Q,
#     a page msm owns) and self-test 4 to the unmapped phys(R): the three pages are allocated when the VM is made and
#     the VM's address range is put beside them (the larger of [1 MiB, P) and [after R, 0xfe000000)), so no buffer
#     ever gets those GPU addresses. Big buffers are mostly mapped in 4 KiB pages now (scattered pages), which the
#     test boot measures against test 17.
LUMIA_SMMU2 = r'''/* Lumia patch #50: GPU IOMMU step 2 (lumia_gpu_smmu=2), see patch-msm.py #50 */
u32 *lumia_st3_ptr;		/* self-test 3/4 pages P, Q, R, kept for the boot */
dma_addr_t lumia_st3_pa;

/* Map len bytes of sgt, from byte off, at iova in both page tables, piece by piece as the pages come */
static int lumia_smmu2_map(u64 iova, struct sg_table *sgt, size_t off, size_t len, int prot)
{
	const u64 start = iova;
	struct scatterlist *sg;
	size_t left = len;
	unsigned int i;
	int ret = 0;

	if (!lumia_smmu.ops || !lumia_smmu.ops_priv)
		return -ENODEV;
	for_each_sgtable_sg(sgt, sg, i) {
		phys_addr_t phys = sg_phys(sg);
		size_t n = sg->length;

		if (!left)
			break;
		if (off >= n) {
			off -= n;
			continue;
		}
		phys += off;
		n = min_t(size_t, n - off, left);
		off = 0;
		ret = lumia_smmu_map(iova, phys, n, prot);
		if (ret)
			break;
		iova += n;
		left -= n;
	}
	if (!ret && left)
		ret = -EINVAL;
	if (ret) {
		if (iova > start)
			lumia_smmu_test_unmap_range(start, iova - start);
		pr_err_ratelimited("msm8992 GPU SMMU (#50): a %zu KiB buffer could not be mapped at GPU address 0x%llx (%d)\n",
				   len >> 10, start, ret);
	}
	return ret;
}

/* The step-2 GPU VM: the self-test pages first, then an address range that leaves their addresses out */
static struct drm_gpuvm *lumia_smmu2_create_vm(struct msm_gpu *gpu, struct platform_device *pdev, struct msm_mmu *mmu)
{
	u64 lo = SZ_1M, hi = LUMIA_SMMU_SCRATCH;	/* 0xfe000000 and up stay out (probe scratch, never-mapped NOVA) */

	if (!lumia_st3_ptr)
		lumia_st3_ptr = dma_alloc_coherent(&pdev->dev, 3 * SZ_4K, &lumia_st3_pa, GFP_KERNEL);
	if (lumia_st3_ptr) {
		u64 below = round_down((u64)lumia_st3_pa, SZ_1M);
		u64 above = round_up((u64)lumia_st3_pa + 3 * SZ_4K, SZ_1M);
		u64 sz_lo = below > lo ? below - lo : 0, sz_hi = above < hi ? hi - above : 0;

		if (!sz_lo && !sz_hi) {
			dma_free_coherent(&pdev->dev, 3 * SZ_4K, lumia_st3_ptr, lumia_st3_pa);
			lumia_st3_ptr = NULL;	/* self-tests 3/4 cannot run: the GPU will stay off */
		} else if (sz_lo >= sz_hi) {
			hi = below;
		} else {
			lo = above;
		}
	}
	DRM_DEV_INFO(&pdev->dev, "msm8992 GPU (#50, IOMMU step 2): GPU buffers from ordinary memory at GPU addresses "
		     "0x%llx-0x%llx, only scanout buffers contiguous; self-test pages %s0x%llx\n", lo, hi - 1,
		     lumia_st3_ptr ? "at " : "missing, ", lumia_st3_ptr ? (u64)lumia_st3_pa : 0ULL);
	return msm_gem_vm_create(gpu->dev, mmu, "gpu", lo, hi - lo, true);
}

static int lumia_phys_map(struct msm_mmu *mmu, uint64_t iova, struct sg_table *sgt,
'''
edit('adreno/adreno_gpu.c',
     'static int lumia_phys_map(struct msm_mmu *mmu, uint64_t iova, struct sg_table *sgt,\n',
     LUMIA_SMMU2)
edit('adreno/adreno_gpu.c',
     '\tphys_addr_t next = 0;\n\tunsigned int i;\n\n\tfor_each_sgtable_sg(sgt, sg, i) {\n',
     '\tphys_addr_t next = 0;\n\tunsigned int i;\n\n'
     '\tif (lumia_smmu_on == 2) {\t/* Lumia #50: ordinary pages at an allocated GPU address */\n'
     '\t\tint ret = lumia_smmu2_map(iova, sgt, off, len, prot & ~IOMMU_PRIV);\n'
     '\n'
     '\t\tif (!ret)\n'
     '\t\t\tlumia_smmu_account(iova, len, 1);\t/* Lumia #47 */\n'
     '\t\treturn ret;\n'
     '\t}\n'
     '\tfor_each_sgtable_sg(sgt, sg, i) {\n')
edit('adreno/adreno_gpu.c',
     '\tif (lumia_smmu.ops && lumia_smmu_state >= 0) {\t/* Lumia #43 */\n\t\tlumia_smmu_test_unmap_range(iova, len);\n',
     '\tif (lumia_smmu.ops && (lumia_smmu_state >= 0 || lumia_smmu_on == 2)) {\t/* Lumia #43; #50: always in step 2 */\n'
     '\t\tlumia_smmu_test_unmap_range(iova, len);\n')
edit('adreno/adreno_gpu.c',
     '\tvm = msm_gem_vm_create(gpu->dev, mmu, "gpu", SZ_1M, 0x100000000ULL - SZ_1M, true);\n',
     '\tif (lumia_smmu_on == 2)\t/* Lumia #50 */\n'
     '\t\tvm = lumia_smmu2_create_vm(gpu, pdev, mmu);\n'
     '\telse\n'
     '\t\tvm = msm_gem_vm_create(gpu->dev, mmu, "gpu", SZ_1M, 0x100000000ULL - SZ_1M, true);\n')
edit('adreno/adreno_gpu.c',
     '\tDRM_DEV_INFO(&pdev->dev, "msm8992 GPU: no IOMMU, GPU buffers are contiguous and addressed physically\\n");\n',
     '\tif (lumia_smmu_on != 2)\t/* Lumia #50: step 2 logs its own line */\n'
     '\t\tDRM_DEV_INFO(&pdev->dev, "msm8992 GPU: no IOMMU, GPU buffers are contiguous and addressed physically\\n");\n')
edit('adreno/adreno_gpu.c',
     '\tif (lumia_smmu.live) {\n\t\tfor (cb = 0; cb < 2; cb++)\n\t\t\tlumia_cb_wr(cb, LUMIA_CB_SCTLR, 0);\n'
     '\t\tlumia_smmu_tlbi_locked();\n\t}\n\tif (lumia_smmu_state >= 0)\n\t\tlumia_smmu_state = why < 0 ? why : -EIO;\n'
     '\tspin_unlock_irqrestore(&lumia_smmu.lock, flags);\n'
     '\tpr_err("msm8992 GPU SMMU: %s; translation off for this boot, GPU addresses are physical again\\n", what);\n',
     '\tif (lumia_smmu.live && lumia_smmu_on != 2) {\t/* Lumia #50: step 2 keeps translating while powered */\n'
     '\t\tfor (cb = 0; cb < 2; cb++)\n\t\t\tlumia_cb_wr(cb, LUMIA_CB_SCTLR, 0);\n'
     '\t\tlumia_smmu_tlbi_locked();\n\t}\n\tif (lumia_smmu_state >= 0)\n\t\tlumia_smmu_state = why < 0 ? why : -EIO;\n'
     '\tspin_unlock_irqrestore(&lumia_smmu.lock, flags);\n'
     '\tif (lumia_smmu_on == 2)\n'
     '\t\tpr_err("msm8992 GPU SMMU (#50): %s; the CP is not started again this boot (step 2 has no physical fallback)\\n",\n'
     '\t\t       what);\n'
     '\telse\n'
     '\t\tpr_err("msm8992 GPU SMMU: %s; translation off for this boot, GPU addresses are physical again\\n", what);\n')
edit('adreno/adreno_gpu.c',
     '\tif (READ_ONCE(lumia_smmu_off_req)) {\t/* test 7: the banks were stopped at power-down, nothing is live */\n',
     '\tif (READ_ONCE(lumia_smmu_off_req) && lumia_smmu_on != 2) {\t/* test 7 (#50: ignored in step 2): banks stopped at power-down */\n')
edit('adreno/adreno_gpu.c',
     '"privileged leaves) (TTBCR 0x%08x, MAIR 0x%016llx); buffers keep their physical addresses\\n",\n'
     '\t\t     lumia_smmu.cfg.arm_lpae_s1_cfg.ttbr, lumia_smmu.cfg_priv.arm_lpae_s1_cfg.ttbr, lumia_smmu.ttbcr,\n'
     '\t\t     lumia_smmu.cfg.arm_lpae_s1_cfg.mair);\n',
     '"privileged leaves) (TTBCR 0x%08x, MAIR 0x%016llx); %s\\n",\n'
     '\t\t     lumia_smmu.cfg.arm_lpae_s1_cfg.ttbr, lumia_smmu.cfg_priv.arm_lpae_s1_cfg.ttbr, lumia_smmu.ttbcr,\n'
     '\t\t     lumia_smmu.cfg.arm_lpae_s1_cfg.mair, lumia_smmu_on == 2 ?\n'
     '\t\t     "step 2 (#50): buffers at allocated GPU addresses" : "buffers keep their physical addresses");\n')
edit('adreno/adreno_gpu.c',
     '"Lumia: translate GPU addresses in the GPU SMMU (1 = tests 1-2: each buffer at its physical address)");',
     '"Lumia: translate GPU addresses in the GPU SMMU (1 = each buffer at its physical address; '
     '2 = step 2, #50: ordinary pages at allocated GPU addresses, no physical fallback)");')
edit('msm_gem.c',
     '\t\tif (lumia_phys_dev && (lumia_gpu_phys_vm || (msm_obj->flags & MSM_BO_SCANOUT)))\t/* Lumia #24, #31 */\n',
     '\t\tif (lumia_phys_dev && ((lumia_gpu_phys_vm && lumia_smmu_on != 2) ||\t/* Lumia #24, #31, #50 */\n'
     '\t\t\t\t       (msm_obj->flags & MSM_BO_SCANOUT)))\n')
edit('msm_gem.c',
     '\t\tif (vm && vm == lumia_gpu_phys_vm) {\t/* Lumia #31: GPU address = physical address */\n',
     '\t\tif (vm && vm == lumia_gpu_phys_vm && lumia_smmu_on != 2) {\t/* Lumia #31 (#50: not in step 2) */\n')
edit('msm_gem.h',
     'void lumia_smmu_test_unmap_range(u64 iova, size_t len);\n',
     'void lumia_smmu_test_unmap_range(u64 iova, size_t len);\n'
     'extern u32 *lumia_st3_ptr;\t/* Lumia #50: self-test 3/4 pages in step 2 */\n'
     'extern dma_addr_t lumia_st3_pa;\n')
edit('adreno/a4xx_gpu.c',
     '\t\tif (lumia_smmu_on)\t/* Lumia #43: translation on before the CP starts */\n'
     '\t\t\tlumia_smmu_power_up(gpu, gpu->rb[0]->iova, gpu->rb[0]->memptrs_iova);\n',
     '\t\tif (lumia_smmu_on && !lumia_smmu_power_up(gpu, gpu->rb[0]->iova, gpu->rb[0]->memptrs_iova) &&\n'
     '\t\t    lumia_smmu_on == 2) {\t/* Lumia #43 (translation on before the CP starts); #50: no CP without it */\n'
     '\t\t\tlumia_st_result = -EIO;\n'
     '\t\t\tDRM_DEV_ERROR(&gpu->pdev->dev, "Lumia GPU SMMU (#50): not translating at this power-up; step 2 GPU "\n'
     '\t\t\t\t      "buffers are not reachable physically, so the CP is not started, the GPU stays off\\n");\n'
     '\t\t\treturn -EIO;\n'
     '\t\t}\n')
edit('adreno/a4xx_gpu.c',
     '\tstatic bool done;\n\tu64 far;\n\n\tif (done)\n\t\treturn false;\n',
     '\tstatic bool done;\n\tu64 far;\n\n'
     '\tif (lumia_smmu_on == 2) {\t/* Lumia #50: no physical fallback in step 2: halt the CP, the GPU stays off */\n'
     '\t\tdev_err(&gpu->pdev->dev, "Lumia GPU SMMU (#50): %s did not finish while translating (CP_RB_RPTR 0x%x, "\n'
     '\t\t\t"RBBM_STATUS 0x%08x); faults below; no physical fallback in step 2: CP halted, GPU core reset, "\n'
     '\t\t\t"the GPU stays off\\n", what, gpu_read(gpu, REG_A4XX_CP_RB_RPTR), gpu_read(gpu, REG_A4XX_RBBM_STATUS));\n'
     '\t\tlumia_smmu_take_fault(&far);\n'
     '\t\tlumia_smmu_give_up(-EIO, "the CP did not finish while translating");\n'
     '\t\tgpu_write(gpu, REG_A4XX_CP_ME_CNTL, AXXX_CP_ME_CNTL_HALT);\n'
     '\t\tgpu_write(gpu, REG_A4XX_RBBM_SW_RESET_CMD, 1);\n'
     '\t\tgpu_read(gpu, REG_A4XX_RBBM_SW_RESET_CMD);\n'
     '\t\tgpu_write(gpu, REG_A4XX_RBBM_SW_RESET_CMD, 0);\n'
     '\t\tgpu_write(gpu, REG_A4XX_CP_ME_CNTL, AXXX_CP_ME_CNTL_HALT);\n'
     '\t\tlumia_st_result = -EIO;\n'
     '\t\treturn false;\n'
     '\t}\n'
     '\tif (done)\n\t\treturn false;\n')
edit('adreno/a4xx_gpu.c',
     '\tp = dma_alloc_coherent(dev, 3 * SZ_4K, &pa, GFP_KERNEL);\n\tif (!p) {\n'
     '\t\tdev_err(dev, "Lumia GPU SMMU self-tests 3/4: no memory, not run\\n");\n\t\treturn 0;\n\t}\n',
     '\tif (lumia_smmu_on == 2) {\t/* Lumia #50: the pages made with the VM (their GPU addresses are outside its range) */\n'
     '\t\tp = lumia_st3_ptr;\n'
     '\t\tpa = lumia_st3_pa;\n'
     '\t} else {\n'
     '\t\tp = dma_alloc_coherent(dev, 3 * SZ_4K, &pa, GFP_KERNEL);\n'
     '\t}\n'
     '\tif (!p) {\n'
     '\t\tdev_err(dev, "Lumia GPU SMMU self-tests 3/4: no memory, not run\\n");\n'
     '\t\tif (lumia_smmu_on == 2) {\t/* Lumia #50: translation unproven: the GPU stays off */\n'
     '\t\t\tlumia_smmu_give_up(-ENOMEM, "self-tests 3/4 have no pages, translation is unproven");\n'
     '\t\t\treturn -EIO;\n'
     '\t\t}\n'
     '\t\treturn 0;\n'
     '\t}\n')
edit('adreno/a4xx_gpu.c',
     'out:\n\tdma_free_coherent(dev, 3 * SZ_4K, p, pa);\n\treturn 0;\n}\n',
     'out:\n'
     '\tif (lumia_smmu_on == 2)\t/* Lumia #50: pages kept for the boot; a failed check keeps the GPU off */\n'
     '\t\treturn lumia_smmu_translating() ? 0 : -EIO;\n'
     '\tdma_free_coherent(dev, 3 * SZ_4K, p, pa);\n'
     '\treturn 0;\n}\n')
# 50, continued: in step 2 both page tables use 4 KiB pages only. Scattered pages rarely allow a 2 MiB block anyway,
#     and the unmap side cannot see how a range was mapped: a 2 MiB unmap over 4 KiB pages frees the whole level-3
#     table (correct, the range is the buffer's) but would book it as 2 MiB blocks in #47's counters.
edit('adreno/adreno_gpu.c',
     '\t\tsize_t pgsize = (!(iova & (SZ_2M - 1)) && len >= SZ_2M) ? SZ_2M : SZ_4K;\n',
     '\t\tsize_t pgsize = (lumia_smmu_on != 2 &&\t/* Lumia #50: 4 KiB only in step 2 */\n'
     '\t\t\t\t  !(iova & (SZ_2M - 1)) && len >= SZ_2M) ? SZ_2M : SZ_4K;\n')
edit('adreno/adreno_gpu.c',
     '\t\tif (!((iova | phys) & (SZ_2M - 1)) && len >= SZ_2M) {\n',
     '\t\tif (lumia_smmu_on != 2 && !((iova | phys) & (SZ_2M - 1)) && len >= SZ_2M) {\t/* Lumia #50 */\n')

# 51: the scanout safety net (user 2026-12-19 "Build the safety net"). The MDP fetches physically (#24), so only a
#     buffer whose pages are one physical block may reach the pipes. (1) Step 2: a scanout buffer that finds no
#     contiguous block (CMA full, or the test limit) gets ordinary pages instead of failing: the GPU can use it
#     through the translator, it just cannot be scanned out. (2) Every mode: a framebuffer is accepted (AddFB) and
#     pinned for scanout (prepare_fb) only if each plane's pages are one physical block (msm's CMA block, or an
#     imported buffer that is one); otherwise -EINVAL, counted (lumia_fb_refused). Before this, a non-contiguous
#     buffer made into a framebuffer would have given the pipes an IOMMU address they read as physical. (3) Test:
#     lumia_scanout_limit_kib (step 2 only) makes "no block" happen once that many KiB of contiguous scanout buffers
#     are in use; lumia_scanout_live_kib and lumia_scanout_fallbacks count.
edit('msm_gem.c',
     'module_param_cb(lumia_contig_big_2m, &lumia_contig_ops, &lumia_contig_big_2m, 0444);\n',
     'module_param_cb(lumia_contig_big_2m, &lumia_contig_ops, &lumia_contig_big_2m, 0444);\n'
     '\n'
     '/* Lumia patch #51: the scanout safety net (step 2). Contiguous scanout buffers in use (bytes), scanout buffers that\n'
     ' * got ordinary pages because no contiguous block was left, and a test limit that makes "no block" happen on purpose. */\n'
     'static atomic64_t lumia_scanout_live;\n'
     'static atomic_t lumia_scanout_fallbacks;\n'
     'static int lumia_scanout_limit_kib;\n'
     'module_param_named(lumia_scanout_limit_kib, lumia_scanout_limit_kib, int, 0644);\n'
     'MODULE_PARM_DESC(lumia_scanout_limit_kib, "Lumia #51 test (step 2 only): a scanout buffer gets no contiguous block "\n'
     '\t\t "once this many KiB of contiguous scanout buffers are in use (0 = off)");\n'
     'static int lumia_scanout_live_get(char *buf, const struct kernel_param *kp)\n'
     '{\n'
     '\treturn scnprintf(buf, PAGE_SIZE, "%lld\\n", (long long)(atomic64_read(&lumia_scanout_live) >> 10));\n'
     '}\n'
     'static const struct kernel_param_ops lumia_scanout_live_ops = { .get = lumia_scanout_live_get };\n'
     'module_param_cb(lumia_scanout_live_kib, &lumia_scanout_live_ops, NULL, 0444);\n'
     'module_param_cb(lumia_scanout_fallbacks, &lumia_contig_ops, &lumia_scanout_fallbacks, 0444);\n')
edit('msm_gem.c',
     '\tfirst = dma_alloc_pages(lumia_phys_dev, obj->size, &dma, DMA_BIDIRECTIONAL, GFP_KERNEL);\n'
     '\tif (!first) {\n'
     '\t\tkvfree(p);\n'
     '\t\tDRM_DEV_ERROR(obj->dev->dev, "msm8992: no contiguous %zu KiB for a scanout buffer\\n",\n'
     '\t\t\t      obj->size >> 10);\n'
     '\t\treturn ERR_PTR(-ENOMEM);\n'
     '\t}\n',
     '\tif (lumia_smmu_on == 2 && (msm_obj->flags & MSM_BO_SCANOUT) && lumia_scanout_limit_kib > 0 &&\n'
     '\t    (atomic64_read(&lumia_scanout_live) + obj->size) >> 10 > lumia_scanout_limit_kib) {\t/* Lumia #51 test */\n'
     '\t\tkvfree(p);\n'
     '\t\tpr_info_ratelimited("msm8992 (#51 test): scanout limit %d KiB reached (%lld KiB in use): no contiguous block "\n'
     '\t\t\t\t    "for %zu KiB\\n", lumia_scanout_limit_kib,\n'
     '\t\t\t\t    (long long)(atomic64_read(&lumia_scanout_live) >> 10), obj->size >> 10);\n'
     '\t\treturn ERR_PTR(-ENOMEM);\n'
     '\t}\n'
     '\tfirst = dma_alloc_pages(lumia_phys_dev, obj->size, &dma, DMA_BIDIRECTIONAL, GFP_KERNEL);\n'
     '\tif (!first) {\n'
     '\t\tkvfree(p);\n'
     '\t\tif (lumia_smmu_on == 2 && (msm_obj->flags & MSM_BO_SCANOUT))\t/* Lumia #51: get_pages falls back */\n'
     '\t\t\tpr_info_ratelimited("msm8992 (#51): no contiguous %zu KiB for a scanout buffer\\n", obj->size >> 10);\n'
     '\t\telse\n'
     '\t\t\tDRM_DEV_ERROR(obj->dev->dev, "msm8992: no contiguous %zu KiB for a scanout buffer\\n",\n'
     '\t\t\t\t      obj->size >> 10);\n'
     '\t\treturn ERR_PTR(-ENOMEM);\n'
     '\t}\n')
edit('msm_gem.c',
     '\tmsm_obj->lumia_contig = true;\n',
     '\tmsm_obj->lumia_contig = true;\n'
     '\tif (msm_obj->flags & MSM_BO_SCANOUT)\t/* Lumia #51 */\n'
     '\t\tatomic64_add(obj->size, &lumia_scanout_live);\n')
edit('msm_gem.c',
     '\t\tif (msm_obj->lumia_contig) {\t/* Lumia #24 */\n'
     '\t\t\tdma_free_pages(lumia_phys_dev, obj->size, msm_obj->pages[0],\n',
     '\t\tif (msm_obj->lumia_contig) {\t/* Lumia #24 */\n'
     '\t\t\tif (msm_obj->flags & MSM_BO_SCANOUT)\t/* Lumia #51 */\n'
     '\t\t\t\tatomic64_sub(obj->size, &lumia_scanout_live);\n'
     '\t\t\tdma_free_pages(lumia_phys_dev, obj->size, msm_obj->pages[0],\n')
edit('msm_gem.c',
     '\t\t\tp = lumia_get_contig_pages(obj);\n'
     '\t\telse\n'
     '\t\t\tp = drm_gem_get_pages(obj);\n',
     '\t\t\tp = lumia_get_contig_pages(obj);\n'
     '\t\telse\n'
     '\t\t\tp = drm_gem_get_pages(obj);\n'
     '\t\tif (IS_ERR(p) && PTR_ERR(p) == -ENOMEM && lumia_smmu_on == 2 && lumia_phys_dev &&\n'
     '\t\t    (msm_obj->flags & MSM_BO_SCANOUT)) {\t/* Lumia #51: ordinary pages; refused as a framebuffer */\n'
     '\t\t\tp = drm_gem_get_pages(obj);\n'
     '\t\t\tif (!IS_ERR(p)) {\n'
     '\t\t\t\tatomic_inc(&lumia_scanout_fallbacks);\n'
     '\t\t\t\tpr_info_ratelimited("msm8992 (#51): a %zu KiB scanout buffer gets ordinary pages: the GPU can use "\n'
     '\t\t\t\t\t\t    "it, the display cannot show it directly\\n", obj->size >> 10);\n'
     '\t\t\t}\n'
     '\t\t}\n')
edit('msm_gem.c',
     '\t\tupdate_lru(obj);\n\t}\n\n\treturn msm_obj->pages;\n}\n',
     '\t\tupdate_lru(obj);\n\t}\n\n\treturn msm_obj->pages;\n}\n'
     '\n'
     '/* Lumia patch #51: the MSM8992 MDP fetches physically (#24), so a buffer can be scanned out only if its pages are\n'
     ' * one physical block: msm\'s CMA block, or an imported buffer that happens to be one. Gets the pages if there are\n'
     ' * none yet (a scanout buffer gets its CMA block then, or ordinary pages in step 2 when none is left). Returns 0 and\n'
     ' * the block\'s physical address; otherwise counts, logs (rate-limited) and returns -EINVAL. */\n'
     'static atomic_t lumia_fb_refused_cnt;\n'
     'module_param_cb(lumia_fb_refused, &lumia_contig_ops, &lumia_fb_refused_cnt, 0444);\n'
     'int lumia_fb_check(struct drm_gem_object *obj, phys_addr_t *phys, const char *where)\n'
     '{\n'
     '\tstruct msm_gem_object *msm_obj = to_msm_bo(obj);\n'
     '\tsize_t i, npages = obj->size >> PAGE_SHIFT;\n'
     '\tstruct page **p;\n'
     '\tint ret = 0;\n'
     '\n'
     '\tmsm_gem_lock(obj);\n'
     '\tif (msm_obj->madv != MSM_MADV_WILLNEED) {\n'
     '\t\tret = -EBUSY;\n'
     '\t\tgoto out;\n'
     '\t}\n'
     '\tp = get_pages(obj);\n'
     '\tif (IS_ERR(p)) {\n'
     '\t\tret = PTR_ERR(p);\n'
     '\t\tgoto out;\n'
     '\t}\n'
     '\tif (!msm_obj->lumia_contig)\n'
     '\t\tfor (i = 1; i < npages; i++)\n'
     '\t\t\tif (page_to_pfn(p[i]) != page_to_pfn(p[0]) + i) {\n'
     '\t\t\t\tret = -EINVAL;\n'
     '\t\t\t\tbreak;\n'
     '\t\t\t}\n'
     '\tif (!ret && phys)\n'
     '\t\t*phys = page_to_phys(p[0]);\n'
     'out:\n'
     '\tmsm_gem_unlock(obj);\n'
     '\tif (ret) {\n'
     '\t\tatomic_inc(&lumia_fb_refused_cnt);\n'
     '\t\tpr_info_ratelimited("msm8992 (#51): %s refused: a %zu KiB buffer that is not one physical block (%d); the "\n'
     '\t\t\t\t    "display reads physical addresses\\n", where, obj->size >> 10, ret);\n'
     '\t\tret = -EINVAL;\n'
     '\t}\n'
     '\treturn ret;\n'
     '}\n')
edit('msm_gem.h',
     'void lumia_phys_nospc_seen(u64 start, u64 end, size_t size);\n',
     'void lumia_phys_nospc_seen(u64 start, u64 end, size_t size);\n'
     'int lumia_fb_check(struct drm_gem_object *obj, phys_addr_t *phys, const char *where);\t/* Lumia #51 */\n')
edit('msm_fb.c',
     '\tint ret, i, n = fb->format->num_planes;\n\n\tif (needs_dirtyfb)\n\t\trefcount_inc(&msm_fb->dirtyfb);\n',
     '\tint ret, i, n = fb->format->num_planes;\n'
     '\tphys_addr_t lumia_phys[4] = {};\t/* Lumia #51 */\n'
     '\n'
     '\tif (lumia_phys_dev)\t/* Lumia #51: never give the pipes a buffer that is not one physical block */\n'
     '\t\tfor (i = 0; i < n; i++) {\n'
     '\t\t\tret = lumia_fb_check(fb->obj[i], &lumia_phys[i], "scanout");\n'
     '\t\t\tif (ret)\n'
     '\t\t\t\treturn ret;\n'
     '\t\t}\n'
     '\tif (needs_dirtyfb)\n\t\trefcount_inc(&msm_fb->dirtyfb);\n')
edit('msm_fb.c',
     '\t\tif (!ret && to_msm_bo(fb->obj[i])->lumia_contig)\t/* Lumia #24: the pipes fetch physically */\n'
     '\t\t\tmsm_fb->iova[i] = page_to_phys(to_msm_bo(fb->obj[i])->pages[0]);\n',
     '\t\tif (!ret && lumia_phys_dev)\t/* Lumia #24: the pipes fetch physically; #51: one block, checked above */\n'
     '\t\t\tmsm_fb->iova[i] = lumia_phys[i];\n')
edit('msm_fb.c',
     '\t\tif (to_msm_bo(bos[i])->flags & MSM_BO_NO_SHARE) {\n'
     '\t\t\tret = UERR(EINVAL, dev, "Cannot map _NO_SHARE to kms vm");\n'
     '\t\t\tgoto fail;\n'
     '\t\t}\n',
     '\t\tif (to_msm_bo(bos[i])->flags & MSM_BO_NO_SHARE) {\n'
     '\t\t\tret = UERR(EINVAL, dev, "Cannot map _NO_SHARE to kms vm");\n'
     '\t\t\tgoto fail;\n'
     '\t\t}\n'
     '\n'
     '\t\tif (lumia_phys_dev && lumia_fb_check(bos[i], NULL, "framebuffer")) {\t/* Lumia #51 */\n'
     '\t\t\tret = -EINVAL;\n'
     '\t\t\tgoto fail;\n'
     '\t\t}\n')

# 52. GPU fix test 1 (2026-12-20; user: "Look into the GPU bug", then "Yes, build it"). Step 2 (#50) gave 2-3 GPU
#     hangs a boot and a hang loop after a theme change (test 9 boot: 53 hangs, the offending task always Xorg, CB0
#     translation faults, one address 14 times across 14 GPU restarts). The a4xx has no per-process VMs: every
#     context uses the one GPU VM (msm_gpu_create_private_vm returns gpu->vm). msm_gem_close unmaps the closing
#     handle's buffer from ctx->vm and frees its address range, although other handles (another process, through
#     DRI3/dma-buf: Xorg and every client window) still use it, and userspace keeps a buffer's GPU address for the
#     buffer's life (msm_gem_get_iova: "iovas are currently valid for the life of the object"; Mesa writes it into
#     its command streams). The next submit maps the buffer again at a NEW address while the other process's
#     command stream still has the old one. Under #31 the address was the physical one and came back the same, so
#     this showed only with step 2.
#     Fix (step 2, shared VM only): msm_gem_open/close count a buffer's open handles (lumia_handles); close
#     decrements it under the VM and object locks and leaves the mapping in place while other handles remain. The
#     last handle's close unmaps it as before (a VMA holds a GEM reference through its drm_gpuvm_bo, so the mapping
#     must still go at the last close or the buffer is never freed); a context that never made a VM uses the shared
#     one for that. lumia_close_keep (0644, default 1; 0 = upstream behaviour) switches it; lumia_close_shared
#     (closes with other handles left), lumia_close_kept (mappings kept), lumia_close_kept_live (buffers holding a
#     kept mapping now) count; the first 20 kept mappings are logged.
#     Diagnostics: a ring of the GPU VM's last 4096 map/unmap operations (time, operation or unmap reason, range,
#     process) filled from vm_log() (msm's own vm->log is kept only for userspace-managed VMs); at each reported
#     SMMU fault (lumia_smmu_stop, at most 24 a boot) the CPU's copy of both page tables for the fault address and
#     the ring entries covering it (newest 8) are logged.
import re


def tabs(s):
    """Leading groups of 4 spaces -> tabs (the C blocks below are written with 4-space indents)."""
    return '\n'.join(re.sub(r'^((?:    )+)', lambda m: '\t' * (len(m.group(1)) // 4), l) for l in s.split('\n'))


LUMIA_CLOSE_KEEP = tabs(r'''
/* Lumia patch #52: the a4xx has one GPU VM for every context, and userspace keeps a buffer's GPU address for the
 * buffer's life. In step 2 a closed handle must not unmap a buffer that other handles (another process, through
 * DRI3/dma-buf) still use: the mapping stays until the last handle goes. lumia_handles counts open handles and is
 * decremented under the VM and object locks, so a handle opened meanwhile either keeps the mapping alive or finds
 * it gone and gets a new address. */
static bool lumia_close_keep = true;
module_param(lumia_close_keep, bool, 0644);
MODULE_PARM_DESC(lumia_close_keep, "Lumia #52 (step 2): a closed handle leaves the GPU mapping of a buffer that "
         "other handles still use (0 = unmap it, as upstream does)");
static atomic_t lumia_close_shared, lumia_close_kept, lumia_close_kept_live, lumia_close_kept_logged;
static int lumia_close_cnt_get(char *buf, const struct kernel_param *kp)
{
    return scnprintf(buf, PAGE_SIZE, "%d\n", atomic_read((atomic_t *)kp->arg));
}
static const struct kernel_param_ops lumia_close_cnt_ops = { .get = lumia_close_cnt_get };
module_param_cb(lumia_close_shared, &lumia_close_cnt_ops, &lumia_close_shared, 0444);
module_param_cb(lumia_close_kept, &lumia_close_cnt_ops, &lumia_close_kept, 0444);
module_param_cb(lumia_close_kept_live, &lumia_close_cnt_ops, &lumia_close_kept_live, 0444);

static struct drm_gpuva *lookup_vma(struct drm_gem_object *obj, struct drm_gpuvm *vm);

/* msm_gem_close, VM and object locked: drop this handle from the count; true if the buffer's mapping in the shared
 * VM stays because other handles remain */
static bool lumia_close_keeps(struct drm_gem_object *obj, struct drm_gpuvm *vm)
{
    struct msm_gem_object *msm_obj = to_msm_bo(obj);
    int left = atomic_dec_return(&msm_obj->lumia_handles);
    struct drm_gpuva *vma;

    if (left < 0)
        pr_warn_once("msm8992 GPU (#52): a buffer's handle count went below zero\n");
    if (vm != lumia_gpu_phys_vm || lumia_smmu_on != 2)
        return false;
    if (left <= 0) {
        if (msm_obj->lumia_kept) {
            msm_obj->lumia_kept = false;
            atomic_dec(&lumia_close_kept_live);
        }
        return false;
    }
    atomic_inc(&lumia_close_shared);
    if (!READ_ONCE(lumia_close_keep))
        return false;
    vma = lookup_vma(obj, vm);
    if (!vma)
        return false;	/* not mapped in this VM: nothing to keep */
    atomic_inc(&lumia_close_kept);
    if (!msm_obj->lumia_kept) {
        msm_obj->lumia_kept = true;
        atomic_inc(&lumia_close_kept_live);
    }
    lumia_vmlog_add("keep", vma->va.addr, vma->va.range);
    if (atomic_inc_return(&lumia_close_kept_logged) <= 20)
        pr_info("msm8992 GPU (#52): %s[%d] closed its handle to a %llu KiB buffer that %d other handle%s still "
            "use%s: its GPU mapping 0x%llx-0x%llx stays\n", current->comm, task_pid_nr(current),
            vma->va.range >> 10, left, left == 1 ? "" : "s", left == 1 ? "s" : "",
            vma->va.addr, vma->va.addr + vma->va.range);
    return true;
}
''')
edit('msm_gem.c',
     'module_param_cb(lumia_close_rewait, &lumia_close_rewait_ops, NULL, 0444);\n',
     'module_param_cb(lumia_close_rewait, &lumia_close_rewait_ops, NULL, 0444);\n' + LUMIA_CLOSE_KEEP)
edit('msm_gem.c',
     '\tmsm_gem_vma_get(obj);\n\tupdate_ctx_mem(file, obj->size);\n\treturn 0;\n',
     '\tmsm_gem_vma_get(obj);\n\tupdate_ctx_mem(file, obj->size);\n'
     '\tatomic_inc(&to_msm_bo(obj)->lumia_handles);\t/* Lumia #52 */\n\treturn 0;\n')
edit('msm_gem.c',
     'static void msm_gem_close(struct drm_gem_object *obj, struct drm_file *file)\n{\n'
     '\tstruct msm_context *ctx = file->driver_priv;\n\tstruct drm_exec exec;\n',
     'static void msm_gem_close(struct drm_gem_object *obj, struct drm_file *file)\n{\n'
     '\tstruct msm_context *ctx = file->driver_priv;\n\tstruct drm_exec exec;\n'
     '\tstruct drm_gpuvm *vm;\t/* Lumia #52 */\n')
edit('msm_gem.c',
     '\t * down the mappings of shared buffers in other contexts.\n\t */\n\tif (!ctx->vm)\n\t\treturn;\n',
     '\t * down the mappings of shared buffers in other contexts.\n\t */\n'
     '\tvm = ctx->vm;\n'
     '\tif (!vm && lumia_smmu_on == 2 && !msm_context_is_vmbind(ctx))\t/* Lumia #52: the a4xx has one VM for all */\n'
     '\t\tvm = lumia_gpu_phys_vm;\t/* contexts; the last handle of a kept mapping may be in one that never made it */\n'
     '\tif (!vm) {\n'
     '\t\tatomic_dec(&to_msm_bo(obj)->lumia_handles);\t/* Lumia #52 */\n'
     '\t\treturn;\n'
     '\t}\n')
edit('msm_gem.c',
     '\t * is closed (see msm_gem_vm_close())\n\t */\n\tif (msm_context_is_vmbind(ctx))\n\t\treturn;\n',
     '\t * is closed (see msm_gem_vm_close())\n\t */\n\tif (msm_context_is_vmbind(ctx)) {\n'
     '\t\tatomic_dec(&to_msm_bo(obj)->lumia_handles);\t/* Lumia #52 */\n'
     '\t\treturn;\n'
     '\t}\n')
edit('msm_gem.c',
     '\t\tmsm_gem_lock_vm_and_obj(&exec, obj, ctx->vm);\n\t\tif (ctx->vm != lumia_gpu_phys_vm ||\n',
     '\t\tmsm_gem_lock_vm_and_obj(&exec, obj, vm);\t/* Lumia #52: vm, not ctx->vm */\n'
     '\t\tif (vm != lumia_gpu_phys_vm ||\n')
edit('msm_gem.c',
     '\tput_iova_spaces(obj, ctx->vm, true, "close");\n\tdrm_exec_fini(&exec);     /* drop locks */\n}\n',
     '\tif (!lumia_close_keeps(obj, vm))\t/* Lumia #52 */\n'
     '\t\tput_iova_spaces(obj, vm, true, "close");\n\tdrm_exec_fini(&exec);     /* drop locks */\n}\n')
edit('msm_gem.h',
     '\tbool lumia_contig;\t/* Lumia #24: pages are one CMA block from lumia_phys_dev */\n',
     '\tbool lumia_contig;\t/* Lumia #24: pages are one CMA block from lumia_phys_dev */\n'
     '\tatomic_t lumia_handles;\t/* Lumia #52: open handles (msm_gem_open/close) */\n'
     '\tbool lumia_kept;\t/* Lumia #52: a close left the shared-VM mapping for the other handles (object lock) */\n')
edit('msm_gem.h',
     'int lumia_fb_check(struct drm_gem_object *obj, phys_addr_t *phys, const char *where);\t/* Lumia #51 */\n',
     'int lumia_fb_check(struct drm_gem_object *obj, phys_addr_t *phys, const char *where);\t/* Lumia #51 */\n'
     'void lumia_vmlog_add(const char *op, u64 iova, u64 range);\t/* Lumia #52 */\n'
     'void lumia_vmlog_fault(u64 far);\t/* Lumia #52 */\n')

LUMIA_VMLOG = tabs(r'''/* Lumia patch #52: the GPU VM's last LUMIA_VMLOG_N map/unmap operations with time and process (msm's own vm->log is
 * kept only for userspace-managed VMs), so that a GPU SMMU fault can be traced to the operation that left its
 * address unmapped: lumia_vmlog_fault, called from the fault report in adreno_gpu.c. */
#define LUMIA_VMLOG_N 4096
static struct lumia_vmlog_ent {
    u64 t;		/* local_clock(): the kernel log's time base */
    u64 iova, range;
    const char *op;	/* "map", the unmap reason ("close", "evict", "purge", "free", ...), or "keep" (#52) */
    pid_t pid;
    char comm[TASK_COMM_LEN];
} lumia_vmlog[LUMIA_VMLOG_N];
static u64 lumia_vmlog_n;	/* operations logged since the driver loaded */
static DEFINE_SPINLOCK(lumia_vmlog_lock);

void lumia_vmlog_add(const char *op, u64 iova, u64 range)
{
    struct lumia_vmlog_ent *e;
    unsigned long flags;

    spin_lock_irqsave(&lumia_vmlog_lock, flags);
    e = &lumia_vmlog[lumia_vmlog_n++ % LUMIA_VMLOG_N];
    e->t = local_clock();
    e->iova = iova;
    e->range = range;
    e->op = op;
    e->pid = task_pid_nr(current);
    memcpy(e->comm, current->comm, sizeof(e->comm));
    spin_unlock_irqrestore(&lumia_vmlog_lock, flags);
}

/* At a reported GPU SMMU fault: the logged operations whose range covers far, newest first (at most 8 printed) */
void lumia_vmlog_fault(u64 far)
{
    static u64 last_page = U64_MAX, last_newest;
    struct lumia_vmlog_ent hit[8];
    u64 i, n, first, newest = 0, oldest_t = 0;
    unsigned int k = 0, total = 0, j;
    unsigned long flags;

    spin_lock_irqsave(&lumia_vmlog_lock, flags);
    n = lumia_vmlog_n;
    first = n > LUMIA_VMLOG_N ? n - LUMIA_VMLOG_N : 0;
    if (n)
        oldest_t = lumia_vmlog[first % LUMIA_VMLOG_N].t;
    for (i = n; i-- > first;) {
        struct lumia_vmlog_ent *e = &lumia_vmlog[i % LUMIA_VMLOG_N];

        if (far < e->iova || far - e->iova >= e->range)
            continue;
        if (!total++)
            newest = i + 1;
        if (k < ARRAY_SIZE(hit))
            hit[k++] = *e;
    }
    spin_unlock_irqrestore(&lumia_vmlog_lock, flags);

    if (far >> PAGE_SHIFT == last_page && newest == last_newest) {
        pr_info("msm8992 GPU SMMU (#52): 0x%llx: no map or unmap of this page since the last report\n", far);
        return;
    }
    last_page = far >> PAGE_SHIFT;
    last_newest = newest;
    if (!total) {
        pr_info("msm8992 GPU SMMU (#52): 0x%llx: none of the last %llu GPU map/unmap operations (since %llu.%06llu) "
            "covers it\n", far, n - first, oldest_t / NSEC_PER_SEC, (oldest_t % NSEC_PER_SEC) / NSEC_PER_USEC);
        return;
    }
    pr_info("msm8992 GPU SMMU (#52): 0x%llx: %u of the last %llu GPU map/unmap operations cover it, newest first:\n",
        far, total, n - first);
    for (j = 0; j < k; j++)
        pr_info("msm8992 GPU SMMU (#52):   [%5llu.%06llu] %s 0x%llx-0x%llx (%llu KiB) by %s[%d]\n",
            hit[j].t / NSEC_PER_SEC, (hit[j].t % NSEC_PER_SEC) / NSEC_PER_USEC, hit[j].op, hit[j].iova,
            hit[j].iova + hit[j].range, hit[j].range >> 10, hit[j].comm, hit[j].pid);
}

''')
edit('msm_gem_vma.c',
     '#include "linux/sync_file.h"\n',
     '#include "linux/sync_file.h"\n#include <linux/sched/clock.h>\t/* Lumia #52: local_clock */\n')
edit('msm_gem_vma.c',
     'static void\nvm_log(struct msm_gem_vm *vm, const char *op, uint64_t iova, uint64_t range, int queue_id)\n{\n',
     LUMIA_VMLOG +
     'static void\nvm_log(struct msm_gem_vm *vm, const char *op, uint64_t iova, uint64_t range, int queue_id)\n{\n')
edit('msm_gem_vma.c',
     '\tvm_dbg("%s:%p:%d: %016llx %016llx", op, vm, queue_id, iova, iova + range);\n',
     '\tvm_dbg("%s:%p:%d: %016llx %016llx", op, vm, queue_id, iova, iova + range);\n'
     '\n'
     '\tif (lumia_gpu_phys_vm && &vm->base == lumia_gpu_phys_vm)\t/* Lumia #52 */\n'
     '\t\tlumia_vmlog_add(op, iova, range);\n')

LUMIA_SMMU_EXPLAIN = tabs(r'''/* Lumia patch #52: at a reported fault, what the CPU's copy of both page tables holds for the fault address, then the
 * GPU VM's logged map/unmap operations that cover it (msm_gem_vma.c). At most 24 reports a boot. */
static atomic_t lumia_fault_reports;
static void lumia_smmu_explain(int cb, u64 far)
{
    u64 pu = 0, pp = 0;

    if (atomic_inc_return(&lumia_fault_reports) > 24)
        return;
    if (lumia_smmu.ops)
        pu = lumia_smmu.ops->iova_to_phys(lumia_smmu.ops, far);
    if (lumia_smmu.ops_priv)
        pp = lumia_smmu.ops_priv->iova_to_phys(lumia_smmu.ops_priv, far);
    pr_info("msm8992 GPU SMMU (#52): fault in CB%d at 0x%llx: CPU page tables map it to user 0x%llx, priv 0x%llx "
        "(0 = not mapped)\n", cb, far, pu, pp);
    lumia_vmlog_fault(far);
}

''')
edit('adreno/adreno_gpu.c',
     '/* Read, log and clear both banks\' fault status',
     LUMIA_SMMU_EXPLAIN + '/* Read, log and clear both banks\' fault status')
edit('adreno/adreno_gpu.c',
     '\t\t\t\tlumia_smmu_faults == 20 ? "; later faults only counted" : "");\n\t\t}\n',
     '\t\t\t\tlumia_smmu_faults == 20 ? "; later faults only counted" : "");\n'
     '\t\t\tlumia_smmu_explain(cb, far[cb]);\t/* Lumia #52 */\n\t\t}\n')

# 53. Rotation test (build 3 of the turn animation, 2026-12-20; user: "still a bit glitchy when turning ... a slight
#     black flash", then "Add the kernel fix too"). Every screen switch shows NEW framebuffers: Xorg's resize makes a
#     new front buffer and clears it, a rotation makes a new zeroed shadow, and the SetCrtc commit that shows one
#     sends the panel that black frame (command mode: a frame per commit). The picture drawn into it afterwards (the
#     turn helper's drawing, Xorg's shadow fill) reaches the panel only with Xorg's next dirtyfb (front) or, for a
#     shadow, when #30's look-again finds it 200 ms after the attach: turns to landscape showed black for most of the
#     200-340 ms switch (kmsg: "fb76 2560x2560 is shown but never gets a dirtyfb", 90 ms later "fb75 1440x2560").
#     Now an attach of a DIFFERENT screen-sized framebuffer that has had no dirtyfb records it for 500 ms: a GPU
#     submit that draws into it kicks the refresh at once (#37's path; it waits for the GPU's fence), so the black
#     lasts about a frame. Within those 500 ms the worker first waits 5 ms, so that the GPU job that usually follows
#     at once (Xorg redraws a cleared screen, then the helper's picture onto it) lands in the same frame. Logs: the
#     attach, the first refresh and the first dirtyfb, each with its ms after the attach. Only when the MDP fetches
#     physically (#24, the one path #30 runs on); no register access; the commits are #30's dirtyfb commits.
edit('msm_gem.h',
     'extern struct drm_gem_object *lumia_refresh_obj;\t/* Lumia #37: BO of the refreshed shadow fb */\n',
     'extern struct drm_gem_object *lumia_refresh_obj;\t/* Lumia #37: BO of the refreshed shadow fb */\n'
     'extern struct drm_gem_object *lumia_attach_obj;\t/* Lumia #53: BO of a new fb attached lately */\n'
     'extern u64 lumia_attach_ns;\t/* Lumia #53: when */\n')
edit('msm_fb.c',
     '#include <drm/drm_probe_helper.h>\n',
     '#include <drm/drm_probe_helper.h>\n#include <linux/delay.h>\t/* Lumia #53: usleep_range */\n')
edit('msm_fb.c',
     'static atomic_t lumia_refresh_kicked;\t/* a GPU submit came in since this run started */\n',
     'static atomic_t lumia_refresh_kicked;\t/* a GPU submit came in since this run started */\n'
     '\n'
     '/* Lumia #53: the last screen-sized fb attached to a command-mode plane (compared, never dereferenced); when it\n'
     ' * was attached with no dirtyfb yet, its BO and the time (msm_gem_submit.c kicks the refresh for 500 ms) */\n'
     'static struct drm_framebuffer *lumia_attach_last;\n'
     'struct drm_gem_object *lumia_attach_obj;\n'
     'u64 lumia_attach_ns;\n'
     'static bool lumia_first;\t/* the worker took up the attached fb: log its first refresh */\n')
edit('msm_fb.c',
     '\tatomic_set(&msm_fb->lumia_dirtied, 1);\t/* Lumia #30 */\n',
     '\tif (!atomic_xchg(&msm_fb->lumia_dirtied, 1) && fb == READ_ONCE(lumia_attach_last))\t/* Lumia #30, #53 */\n'
     '\t\tpr_info("lumia: fb%u %ux%u: first dirtyfb %llu ms after it was attached\\n", fb->base.id, fb->width,\n'
     '\t\t\tfb->height, div_u64(ktime_get_ns() - READ_ONCE(lumia_attach_ns), NSEC_PER_MSEC));\n')
edit('msm_fb.c',
     '\tatomic_set(&lumia_refresh_kicked, 0);\n',
     '\t/* Lumia #53: within 500 ms of an attach (a screen switch) Xorg may redraw a cleared screen and then the picture\n'
     '\t * onto it in two GPU jobs a few ms apart: wait 5 ms so that this frame takes both */\n'
     '\tif (ktime_get_ns() - READ_ONCE(lumia_attach_ns) < 500 * NSEC_PER_MSEC)\n'
     '\t\tusleep_range(5000, 6000);\n'
     '\tatomic_set(&lumia_refresh_kicked, 0);\n')
edit('msm_fb.c',
     '\t\tlumia_refresh_fb_id = fb->base.id;\n'
     '\t\tlumia_stat_start_ns = 0;\n'
     '\t\tWRITE_ONCE(lumia_refresh_gpu_seen, false);\n'
     '\t}\n',
     '\t\tlumia_refresh_fb_id = fb->base.id;\n'
     '\t\tlumia_stat_start_ns = 0;\n'
     '\t\tWRITE_ONCE(lumia_refresh_gpu_seen, false);\n'
     '\t\tlumia_first = fb == READ_ONCE(lumia_attach_last);\t/* Lumia #53 */\n'
     '\t}\n')
edit('msm_fb.c',
     '\t\tdrm_atomic_helper_dirtyfb(fb, NULL, 0, 0, NULL, 0);\n'
     '\t\tlumia_refresh_stats(fb->base.id, ktime_get_ns() - t0);\n',
     '\t\tdrm_atomic_helper_dirtyfb(fb, NULL, 0, 0, NULL, 0);\n'
     '\t\tlumia_refresh_stats(fb->base.id, ktime_get_ns() - t0);\n'
     '\t\tif (lumia_first) {\t/* Lumia #53 */\n'
     '\t\t\tlumia_first = false;\n'
     '\t\t\tpr_info("lumia: fb%u: first refresh sent %llu ms after it was attached\\n", fb->base.id,\n'
     '\t\t\t\tdiv_u64(ktime_get_ns() - READ_ONCE(lumia_attach_ns), NSEC_PER_MSEC));\n'
     '\t\t}\n')
edit('msm_fb.c',
     'static void lumia_refresh_kick(struct drm_framebuffer *fb)\n'
     '{\n'
     '\tlumia_refresh_dev = fb->dev;\n',
     'static void lumia_refresh_kick(struct drm_framebuffer *fb)\n'
     '{\n'
     '\tlumia_refresh_dev = fb->dev;\n'
     '\t/* Lumia #53: a different screen-sized fb with no dirtyfb yet (Xorg\'s new screen or rotation shadow): for\n'
     '\t * 500 ms a GPU job that draws into it refreshes the panel at once */\n'
     '\tif (fb->width * fb->height >= 720 * 720 && fb != READ_ONCE(lumia_attach_last)) {\n'
     '\t\tWRITE_ONCE(lumia_attach_last, fb);\n'
     '\t\tif (!atomic_read(&to_msm_framebuffer(fb)->lumia_dirtied)) {\n'
     '\t\t\tWRITE_ONCE(lumia_attach_ns, ktime_get_ns());\n'
     '\t\t\tWRITE_ONCE(lumia_attach_obj, msm_framebuffer_bo(fb, 0));\n'
     '\t\t\tpr_info("lumia: fb%u %ux%u attached with no dirtyfb yet: GPU drawing into it refreshes the panel at once\\n",\n'
     '\t\t\t\tfb->base.id, fb->width, fb->height);\n'
     '\t\t}\n'
     '\t}\n')
edit('msm_gem_submit.c',
     '\tif (READ_ONCE(lumia_refresh_obj)) {\n'
     '\t\tfor (unsigned int i = 0; i < submit->nr_bos; i++) {\n'
     '\t\t\tif (submit->bos[i].obj == READ_ONCE(lumia_refresh_obj)) {\n'
     '\t\t\t\tlumia_refresh_gpu_kick();\n'
     '\t\t\t\tbreak;\n'
     '\t\t\t}\n'
     '\t\t}\n'
     '\t}\n',
     '\t{\n'
     '\t\tstruct drm_gem_object *lr = READ_ONCE(lumia_refresh_obj), *la = READ_ONCE(lumia_attach_obj);\n'
     '\n'
     '\t\t/* Lumia #53: also the new fb attached in the last 500 ms (a screen switch) */\n'
     '\t\tif (la && ktime_get_ns() - READ_ONCE(lumia_attach_ns) >= 500 * NSEC_PER_MSEC)\n'
     '\t\t\tla = NULL;\n'
     '\t\tif (lr || la) {\n'
     '\t\t\tfor (unsigned int i = 0; i < submit->nr_bos; i++) {\n'
     '\t\t\t\tif (submit->bos[i].obj == lr || submit->bos[i].obj == la) {\n'
     '\t\t\t\t\tlumia_refresh_gpu_kick();\n'
     '\t\t\t\t\tbreak;\n'
     '\t\t\t\t}\n'
     '\t\t\t}\n'
     '\t\t}\n'
     '\t}\n')

# 54. Rotation build 5 (2026-12-21; build 4's test, then user: "Build it"). #53 cut the black after a new framebuffer
#     appears to 19-49 ms, except the rotation shadow on 2 of 4 turns to landscape: 150 and 156 ms, because no GPU job
#     into it kicked the refresh and the worker found it only through #30's look-again, ~100 ms later. Now the attach of
#     such a framebuffer also brings the look-again forward to 20 ms (it was 200 ms; then #30's 33 ms cadence until
#     GPU jobs drive it), and the first GPU job into it is logged with its ms after the attach and the submitting task,
#     to find why the kick was missing. And a destroyed framebuffer is no longer "the last attached" (#53 compares
#     pointers; build 4's log showed a new fb at a freed one's address taken for the old one).
edit('msm_gem.h',
     'extern u64 lumia_attach_ns;\t/* Lumia #53: when */\n',
     'extern u64 lumia_attach_ns;\t/* Lumia #53: when */\n'
     'extern u32 lumia_attach_id;\t/* Lumia #54: its fb id */\n'
     'extern atomic_t lumia_attach_gpu_seen;\t/* Lumia #54: its first GPU job was logged */\n')
edit('msm_fb.c',
     'static bool lumia_first;\t/* the worker took up the attached fb: log its first refresh */\n',
     'static bool lumia_first;\t/* the worker took up the attached fb: log its first refresh */\n'
     'u32 lumia_attach_id;\t/* Lumia #54 */\n'
     'atomic_t lumia_attach_gpu_seen;\t/* Lumia #54 */\n')
edit('msm_fb.c',
     '\t\t\t\tfb->base.id, fb->width, fb->height);\n'
     '\t\t}\n'
     '\t}\n',
     '\t\t\t\tfb->base.id, fb->width, fb->height);\n'
     '\t\t\tWRITE_ONCE(lumia_attach_id, fb->base.id);\t/* Lumia #54 */\n'
     '\t\t\tatomic_set(&lumia_attach_gpu_seen, 0);\n'
     '\t\t\t/* Lumia #54: look at it in 20 ms as well (it was 200 ms), in case no GPU job into it kicks the refresh */\n'
     '\t\t\tif (!delayed_work_pending(&lumia_refresh_work) ||\n'
     '\t\t\t    time_after(lumia_refresh_work.timer.expires, jiffies + msecs_to_jiffies(20)))\n'
     '\t\t\t\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work, msecs_to_jiffies(20));\n'
     '\t\t}\n'
     '\t}\n')
edit('msm_fb.c',
     'static const struct drm_framebuffer_funcs msm_framebuffer_funcs = {\n',
     '/* Lumia #54: a destroyed fb is no longer the last attached one (#53 compares pointers: a new fb may get its address) */\n'
     'static void lumia_fb_destroy(struct drm_framebuffer *fb)\n'
     '{\n'
     '\t(void)cmpxchg(&lumia_attach_last, fb, NULL);\n'
     '\t(void)cmpxchg(&lumia_attach_obj, fb->obj[0], NULL);\n'
     '\tdrm_gem_fb_destroy(fb);\n'
     '}\n'
     '\n'
     'static const struct drm_framebuffer_funcs msm_framebuffer_funcs = {\n')
edit('msm_fb.c',
     '\t.destroy = drm_gem_fb_destroy,\n',
     '\t.destroy = lumia_fb_destroy,\t/* Lumia #54 */\n')
edit('msm_gem_submit.c',
     '\t\t\t\tif (submit->bos[i].obj == lr || submit->bos[i].obj == la) {\n'
     '\t\t\t\t\tlumia_refresh_gpu_kick();\n',
     '\t\t\t\tif (submit->bos[i].obj == lr || submit->bos[i].obj == la) {\n'
     '\t\t\t\t\tif (submit->bos[i].obj == la && !atomic_xchg(&lumia_attach_gpu_seen, 1))\t/* Lumia #54 */\n'
     '\t\t\t\t\t\tpr_info("lumia: fb%u: first GPU job into it %llu ms after it was attached (%s)\\n",\n'
     '\t\t\t\t\t\t\tREAD_ONCE(lumia_attach_id),\n'
     '\t\t\t\t\t\t\tdiv_u64(ktime_get_ns() - READ_ONCE(lumia_attach_ns), NSEC_PER_MSEC),\n'
     '\t\t\t\t\t\t\tcurrent->comm);\n'
     '\t\t\t\t\tlumia_refresh_gpu_kick();\n')

# 55. Rotation build 6 (2026-12-21; build 5's test, then user: "Build it"). The blink at a turn: every new buffer a
#     screen switch attaches is empty (a cleared front, a zeroed rotation shadow) and the commit that attaches it sends
#     it, so the panel shows black until Xorg has drawn into it: two gaps per turn that has upright on one side (to
#     landscape ~40 + ~85 ms, to portrait ~25 + ~50 ms; #54's earlier look-again only sent the empty shadow sooner).
#     Now such a buffer (fresh, never dirtied, screen-sized, attached by a commit with no userspace event, i.e. not a
#     page flip) is "held": while it is, its commits program the plane with a kept earlier buffer, the picture the
#     panel shows (its own address and stride; same format and source rectangle), until the first GPU job into the
#     new buffer, its first dirtyfb, or 300 ms. The refresh worker does not send a held buffer. Kept buffers are
#     referenced here and pinned by each plane state that sends one; one that a GPU job uses after it was kept is not
#     sent again (the turn to landscape pre-draws the new picture into the square front: the older kept one is then
#     used). Dropped 400 ms after the last hold. Same registers as any commit: only the buffer address/stride differ.
edit('msm_drv.h',
     'void msm_framebuffer_cleanup(struct drm_framebuffer *fb, bool needed_dirtyfb);\n',
     'void msm_framebuffer_cleanup(struct drm_framebuffer *fb, bool needed_dirtyfb);\n'
     'struct drm_rect;\t/* Lumia #55: keep the panel\'s picture while a fresh, undrawn screen buffer is attached */\n'
     'struct drm_framebuffer *lumia_hold_prepare(struct drm_framebuffer *fb, struct drm_framebuffer *old_fb,\n'
     '\t\t\t\t\t   const struct drm_rect *src, bool user_event);\n'
     'void lumia_hold_shown(struct drm_framebuffer *fb, const struct drm_rect *src);\n')
edit('msm_gem.h',
     'void lumia_refresh_gpu_kick(void);\t/* Lumia #37: the GPU drew into lumia_refresh_obj */\n',
     'void lumia_refresh_gpu_kick(void);\t/* Lumia #37: the GPU drew into lumia_refresh_obj */\n'
     'void lumia_hold_gpu_use(struct drm_gem_object *obj);\t/* Lumia #55: a GPU job uses obj */\n')
edit('msm_fb.c',
     '#include <linux/delay.h>\t/* Lumia #53: usleep_range */\n',
     '#include <linux/delay.h>\t/* Lumia #53: usleep_range */\n'
     '#include <drm/drm_rect.h>\t/* Lumia #55 */\n')
edit('msm_fb.c',
     'atomic_t lumia_attach_gpu_seen;\t/* Lumia #54 */\n',
     'atomic_t lumia_attach_gpu_seen;\t/* Lumia #54 */\n' + '''
/* Lumia #55: while a fresh, undrawn screen buffer is "held", its commits send a kept earlier buffer instead (the
 * picture the panel shows), until a GPU job uses the new one, it gets a dirtyfb, or 300 ms pass. */
#define LUMIA_KEEP 2
static DEFINE_SPINLOCK(lumia_hold_lock);
static struct drm_framebuffer *lumia_hold_new;\t/* attached with no dirtyfb yet: lumia_hold_prepare decides */
static struct drm_framebuffer *lumia_hold_fb;\t/* held (no reference: compared only, cleared on destroy) */
static struct drm_gem_object *lumia_hold_obj;
static u32 lumia_hold_id;
static u64 lumia_hold_ns;
static unsigned int lumia_hold_sent, lumia_hold_sent_old;
static struct drm_framebuffer *lumia_keep[LUMIA_KEEP];\t/* referenced; [0] is the newest */
static struct drm_rect lumia_keep_src[LUMIA_KEEP];
static bool lumia_keep_bad[LUMIA_KEEP];\t/* a GPU job used it since it was kept */
static struct drm_framebuffer *lumia_shown;\t/* what the last commit sent (compared only, cleared on destroy) */
static struct drm_gem_object *lumia_shown_obj;
static struct drm_rect lumia_shown_src;
static bool lumia_shown_dirty;\t/* a GPU job used it since */
static bool lumia_hold_watch;\t/* a hold or kept buffers: GPU jobs are looked at */
static void lumia_hold_gc_fn(struct work_struct *work);
static DECLARE_DELAYED_WORK(lumia_hold_gc_work, lumia_hold_gc_fn);

static void lumia_hold_end_locked(const char *why)
{
\tif (!lumia_hold_fb)
\t\treturn;
\tpr_info("lumia: fb%u %s (%llu ms after it was attached; %u commits sent a kept picture%s)\\n", lumia_hold_id, why,
\t\tdiv_u64(ktime_get_ns() - lumia_hold_ns, NSEC_PER_MSEC), lumia_hold_sent,
\t\tlumia_hold_sent_old ? ", some the older one" : "");
\tWRITE_ONCE(lumia_hold_fb, NULL);
\tWRITE_ONCE(lumia_hold_obj, NULL);
\tmod_delayed_work(system_dfl_wq, &lumia_hold_gc_work, msecs_to_jiffies(400));
}

static void lumia_hold_gc_fn(struct work_struct *work)
{
\tstruct drm_framebuffer *put[LUMIA_KEEP];
\tint i;

\tspin_lock(&lumia_hold_lock);
\tif (lumia_hold_fb) {\t/* the end of that hold queues this again */
\t\tspin_unlock(&lumia_hold_lock);
\t\treturn;
\t}
\tfor (i = 0; i < LUMIA_KEEP; i++) {
\t\tput[i] = lumia_keep[i];
\t\tlumia_keep[i] = NULL;
\t}
\tWRITE_ONCE(lumia_hold_watch, false);
\tspin_unlock(&lumia_hold_lock);
\tfor (i = 0; i < LUMIA_KEEP; i++)
\t\tif (put[i])
\t\t\tdrm_framebuffer_put(put[i]);
}

/* lock held: the newest kept buffer that can be sent in fb's place */
static struct drm_framebuffer *lumia_keep_pick(struct drm_framebuffer *fb, const struct drm_rect *src, int *idx)
{
\tint i;

\tfor (i = 0; i < LUMIA_KEEP; i++) {
\t\tstruct drm_framebuffer *k = lumia_keep[i];

\t\tif (k && k != fb && !lumia_keep_bad[i] && drm_rect_equals(&lumia_keep_src[i], src) &&
\t\t    k->format == fb->format && k->modifier == fb->modifier &&
\t\t    k->width >= (src->x2 >> 16) && k->height >= (src->y2 >> 16)) {
\t\t\t*idx = i;
\t\t\treturn k;
\t\t}
\t}
\treturn NULL;
}

/* dpu prepare_fb of a plane that needs dirtyfb, after msm_framebuffer_prepare: may start a hold for fb; for a held fb
 * returns the kept buffer to send instead (referenced: the plane state drops it), else NULL */
struct drm_framebuffer *lumia_hold_prepare(struct drm_framebuffer *fb, struct drm_framebuffer *old_fb,
\t\t\t\t\t   const struct drm_rect *src, bool user_event)
{
\tstruct drm_framebuffer *put = NULL, *sub = NULL;
\tint i, idx = 0;

\tif (fb->width * fb->height < 720 * 720 || fb->format->num_planes != 1)
\t\treturn NULL;
\tspin_lock(&lumia_hold_lock);
\tif (fb == lumia_hold_new) {
\t\tlumia_hold_new = NULL;
\t\tif (lumia_hold_fb && lumia_hold_fb != fb)
\t\t\tlumia_hold_end_locked("was replaced before anything drew into it");
\t\tif (!user_event) {\t/* a page flip's client drew it before asking */
\t\t\t/* keep the picture the panel shows, unless a GPU job has used that buffer since it was sent */
\t\t\tif (lumia_shown && lumia_shown == old_fb && old_fb != fb && !lumia_shown_dirty &&
\t\t\t    lumia_shown != lumia_keep[0] && lumia_shown != lumia_keep[1]) {
\t\t\t\tput = lumia_keep[LUMIA_KEEP - 1];
\t\t\t\tfor (i = LUMIA_KEEP - 1; i > 0; i--) {
\t\t\t\t\tlumia_keep[i] = lumia_keep[i - 1];
\t\t\t\t\tlumia_keep_src[i] = lumia_keep_src[i - 1];
\t\t\t\t\tlumia_keep_bad[i] = lumia_keep_bad[i - 1];
\t\t\t\t}
\t\t\t\tdrm_framebuffer_get(old_fb);
\t\t\t\tlumia_keep[0] = old_fb;
\t\t\t\tlumia_keep_src[0] = lumia_shown_src;
\t\t\t\tlumia_keep_bad[0] = false;
\t\t\t\tWRITE_ONCE(lumia_hold_watch, true);
\t\t\t}
\t\t\tsub = lumia_keep_pick(fb, src, &idx);
\t\t\tif (sub) {
\t\t\t\tWRITE_ONCE(lumia_hold_fb, fb);
\t\t\t\tWRITE_ONCE(lumia_hold_obj, fb->obj[0]);
\t\t\t\tlumia_hold_id = fb->base.id;
\t\t\t\tlumia_hold_ns = ktime_get_ns();
\t\t\t\tlumia_hold_sent = lumia_hold_sent_old = 0;
\t\t\t\tWRITE_ONCE(lumia_hold_watch, true);
\t\t\t\tpr_info("lumia: fb%u %ux%u attached before anything drew into it: the panel keeps fb%u's picture until something does\\n",
\t\t\t\t\tfb->base.id, fb->width, fb->height, sub->base.id);
\t\t\t} else {
\t\t\t\tpr_info("lumia: fb%u %ux%u attached before anything drew into it; no unchanged picture to keep (the one sent was %s)\\n",
\t\t\t\t\tfb->base.id, fb->width, fb->height, !lumia_shown ? "unknown" :
\t\t\t\t\tlumia_shown_dirty ? "used by the GPU since" : "not usable");
\t\t\t}
\t\t\tsub = NULL;
\t\t}
\t}
\tif (fb == lumia_hold_fb) {
\t\tif (ktime_get_ns() - lumia_hold_ns >= 300 * NSEC_PER_MSEC)
\t\t\tlumia_hold_end_locked("was not drawn into within 300 ms: sent as it is");
\t\telse if (!(sub = lumia_keep_pick(fb, src, &idx)))
\t\t\tlumia_hold_end_locked("has no usable kept picture any more: sent as it is");
\t\telse {
\t\t\tdrm_framebuffer_get(sub);
\t\t\tlumia_hold_sent++;
\t\t\tif (idx)
\t\t\t\tlumia_hold_sent_old++;
\t\t}
\t}
\tspin_unlock(&lumia_hold_lock);
\tif (put)
\t\tdrm_framebuffer_put(put);
\treturn sub;
}

/* dpu atomic_update of a screen-sized plane: fb (or a kept buffer in its place) is what the panel gets next */
void lumia_hold_shown(struct drm_framebuffer *fb, const struct drm_rect *src)
{
\tspin_lock(&lumia_hold_lock);
\tlumia_shown = fb;
\tWRITE_ONCE(lumia_shown_obj, fb->obj[0]);
\tlumia_shown_src = *src;
\tlumia_shown_dirty = false;
\tspin_unlock(&lumia_hold_lock);
}

/* msm_gem_submit, after the job's fences were attached: each buffer a GPU job uses */
void lumia_hold_gpu_use(struct drm_gem_object *obj)
{
\tbool kick = false;
\tint i;

\tif (obj != READ_ONCE(lumia_shown_obj) && !READ_ONCE(lumia_hold_watch))
\t\treturn;
\tspin_lock(&lumia_hold_lock);
\tif (obj == lumia_shown_obj)
\t\tlumia_shown_dirty = true;
\tfor (i = 0; i < LUMIA_KEEP; i++)
\t\tif (lumia_keep[i] && lumia_keep[i]->obj[0] == obj && !lumia_keep_bad[i]) {
\t\t\tlumia_keep_bad[i] = true;
\t\t\tpr_info("lumia: kept fb%u was used by the GPU (%s): its picture is not sent any more\\n",
\t\t\t\tlumia_keep[i]->base.id, current->comm);
\t\t}
\tif (lumia_hold_fb && obj == lumia_hold_obj) {
\t\tchar why[64];

\t\tsnprintf(why, sizeof(why), "was drawn into by the GPU (%s): sent from now on", current->comm);
\t\tlumia_hold_end_locked(why);
\t\tkick = true;
\t}
\tspin_unlock(&lumia_hold_lock);
\tif (kick)
\t\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work, 0);
}

static void lumia_hold_dirtyfb(struct drm_framebuffer *fb)
{
\tif (READ_ONCE(lumia_hold_fb) != fb)
\t\treturn;
\tspin_lock(&lumia_hold_lock);
\tif (lumia_hold_fb == fb)
\t\tlumia_hold_end_locked("got a dirtyfb: sent from now on");
\tspin_unlock(&lumia_hold_lock);
}

static void lumia_hold_forget(struct drm_framebuffer *fb)
{
\tspin_lock(&lumia_hold_lock);
\tif (lumia_hold_new == fb)
\t\tlumia_hold_new = NULL;
\tif (lumia_hold_fb == fb)
\t\tlumia_hold_end_locked("was destroyed before anything drew into it");
\tif (lumia_shown == fb) {
\t\tlumia_shown = NULL;
\t\tWRITE_ONCE(lumia_shown_obj, NULL);
\t}
\tspin_unlock(&lumia_hold_lock);
}

/* the refresh worker: true while fb is held (not sent); ends a hold nothing drew into within 300 ms */
static bool lumia_hold_check(struct drm_framebuffer *fb)
{
\tbool held;

\tspin_lock(&lumia_hold_lock);
\theld = fb == lumia_hold_fb;
\tif (held && ktime_get_ns() - lumia_hold_ns >= 300 * NSEC_PER_MSEC) {
\t\tlumia_hold_end_locked("was not drawn into within 300 ms: sent as it is");
\t\theld = false;
\t}
\tspin_unlock(&lumia_hold_lock);
\treturn held;
}
''')
edit('msm_fb.c',
     '\t\t\tatomic_set(&lumia_attach_gpu_seen, 0);\n',
     '\t\t\tatomic_set(&lumia_attach_gpu_seen, 0);\n'
     '\t\t\tspin_lock(&lumia_hold_lock);\t/* Lumia #55: lumia_hold_prepare looks at it next */\n'
     '\t\t\tlumia_hold_new = fb;\n'
     '\t\t\tspin_unlock(&lumia_hold_lock);\n')
edit('msm_fb.c',
     '\tif (fb->base.id != lumia_refresh_fb_id) {\n',
     '\t/* Lumia #55: a held fb is not sent (the panel keeps the kept picture): look again in 20 ms */\n'
     '\tif (lumia_hold_check(fb)) {\n'
     '\t\tdrm_framebuffer_put(fb);\n'
     '\t\tmod_delayed_work(system_dfl_wq, &lumia_refresh_work, msecs_to_jiffies(20));\n'
     '\t\treturn;\n'
     '\t}\n'
     '\tif (fb->base.id != lumia_refresh_fb_id) {\n')
edit('msm_fb.c',
     '\tif (!atomic_xchg(&msm_fb->lumia_dirtied, 1) && fb == READ_ONCE(lumia_attach_last))\t/* Lumia #30, #53 */\n',
     '\tlumia_hold_dirtyfb(fb);\t/* Lumia #55 */\n'
     '\tif (!atomic_xchg(&msm_fb->lumia_dirtied, 1) && fb == READ_ONCE(lumia_attach_last))\t/* Lumia #30, #53 */\n')
edit('msm_fb.c',
     '\t(void)cmpxchg(&lumia_attach_obj, fb->obj[0], NULL);\n',
     '\t(void)cmpxchg(&lumia_attach_obj, fb->obj[0], NULL);\n'
     '\tlumia_hold_forget(fb);\t/* Lumia #55 */\n')
edit('msm_gem_submit.c',
     '\tsubmit_attach_object_fences(submit);\n\n\t/* Lumia #37:',
     '\tsubmit_attach_object_fences(submit);\n\n'
     '\t/* Lumia #55: a GPU job into a held fb ends its hold; one using a kept fb spoils its picture */\n'
     '\tfor (unsigned int i = 0; i < submit->nr_bos; i++)\n'
     '\t\tlumia_hold_gpu_use(submit->bos[i].obj);\n\n'
     '\t/* Lumia #37:')
edit('disp/dpu1/dpu_plane.h',
     '\tstruct dpu_hw_fmt_layout layout;\n};',
     '\tstruct dpu_hw_fmt_layout layout;\n\n'
     '\tstruct drm_framebuffer *lumia_subst;\t/* Lumia #55: send this kept buffer instead (referenced, pinned) */\n};')
edit('disp/dpu1/dpu_plane.c',
     '#include <drm/drm_gem_atomic_helper.h>\n',
     '#include <drm/drm_gem_atomic_helper.h>\n'
     '#include <drm/drm_vblank.h>\t/* Lumia #55: drm_pending_vblank_event */\n')
edit('disp/dpu1/dpu_plane.c',
     '\tret = msm_framebuffer_prepare(new_state->fb, pstate->needs_dirtyfb);\n'
     '\tif (ret) {\n'
     '\t\tDPU_ERROR("failed to prepare framebuffer\\n");\n'
     '\t\treturn ret;\n'
     '\t}\n'
     '\n'
     '\treturn 0;\n'
     '}\n',
     '\tret = msm_framebuffer_prepare(new_state->fb, pstate->needs_dirtyfb);\n'
     '\tif (ret) {\n'
     '\t\tDPU_ERROR("failed to prepare framebuffer\\n");\n'
     '\t\treturn ret;\n'
     '\t}\n'
     '\n'
     '\t/* Lumia #55: a fresh, undrawn screen buffer: send a kept earlier buffer instead until something draws into it */\n'
     '\tpstate->lumia_subst = NULL;\n'
     '\tif (pstate->needs_dirtyfb) {\n'
     '\t\tstruct drm_plane_state *old = drm_atomic_get_old_plane_state(new_state->state, plane);\n'
     '\t\tstruct drm_crtc_state *cs = new_state->crtc ?\n'
     '\t\t\tdrm_atomic_get_new_crtc_state(new_state->state, new_state->crtc) : NULL;\n'
     '\t\tstruct drm_framebuffer *sub;\n'
     '\n'
     '\t\t/* a userspace event: a page flip (setcrtc commits get a kernel-made one with no file) */\n'
     '\t\tsub = lumia_hold_prepare(fb, old ? old->fb : NULL, &new_state->src,\n'
     '\t\t\t\t\t cs && cs->event && cs->event->base.file_priv);\n'
     '\t\tif (sub && msm_framebuffer_prepare(sub, false)) {\n'
     '\t\t\tdrm_framebuffer_put(sub);\n'
     '\t\t\tsub = NULL;\n'
     '\t\t}\n'
     '\t\tpstate->lumia_subst = sub;\n'
     '\t}\n'
     '\n'
     '\treturn 0;\n'
     '}\n')
edit('disp/dpu1/dpu_plane.c',
     '\tmsm_framebuffer_cleanup(old_state->fb, old_pstate->needs_dirtyfb);\n}\n',
     '\tmsm_framebuffer_cleanup(old_state->fb, old_pstate->needs_dirtyfb);\n'
     '\tif (old_pstate->lumia_subst) {\t/* Lumia #55 */\n'
     '\t\tmsm_framebuffer_cleanup(old_pstate->lumia_subst, false);\n'
     '\t\tdrm_framebuffer_put(old_pstate->lumia_subst);\n'
     '\t\told_pstate->lumia_subst = NULL;\n'
     '\t}\n'
     '}\n')
edit('disp/dpu1/dpu_plane.c',
     '\tpstate->pending = false;\n\n\t__drm_atomic_helper_plane_duplicate_state(plane, &pstate->base);\n',
     '\tpstate->pending = false;\n'
     '\tpstate->lumia_subst = NULL;\t/* Lumia #55: each commit picks its own */\n\n'
     '\t__drm_atomic_helper_plane_duplicate_state(plane, &pstate->base);\n')
edit('disp/dpu1/dpu_plane.c',
     '\tdpu_format_populate_addrs(new_state->fb, &pstate->layout);\n',
     '\t{\t/* Lumia #55: a held fb\'s commit sends the kept buffer (its own addresses and stride) */\n'
     '\t\tstruct drm_framebuffer *sent = fb;\n'
     '\n'
     '\t\tif (pstate->lumia_subst && !dpu_format_populate_plane_sizes(pstate->lumia_subst, &pstate->layout))\n'
     '\t\t\tsent = pstate->lumia_subst;\n'
     '\t\telse if (pstate->lumia_subst)\n'
     '\t\t\tdpu_format_populate_plane_sizes(fb, &pstate->layout);\t/* it failed: fb\'s own layout again */\n'
     '\t\tdpu_format_populate_addrs(sent, &pstate->layout);\n'
     '\t\tif (fb->width * fb->height >= 720 * 720)\n'
     '\t\t\tlumia_hold_shown(sent, &state->src);\n'
     '\t}\n')

# 56. Portrait is slower than landscape (user, 2026-12-21; measured the same day with glxgears running: ~24 panel
#     refreshes/s upright against ~45 turned, though glxgears drew 60 in both). Upright, the panel shows Xorg's
#     screen buffer itself, and Xorg sends a dirtyfb after every update. That ended in drm_atomic_helper_dirtyfb,
#     a blocking commit: the caller waits for the GPU's fence and the whole ~13.6 ms transfer, and Xorg is one
#     thread, so the whole X server (KWin's and the clients' requests too) stopped for every frame. Turned, the
#     panel shows the rotation shadow, which #37's worker refreshes, so Xorg never waited. Now a dirtyfb on a
#     command-mode plane only queues the buffer (one slot: a newer call replaces an older one) and a worker sends it,
#     after its GPU writes are done, at most 60 frames/s together with #37's worker. A dirtyfb that comes in during
#     a transfer queues the next one, so the last picture is always sent. DPU sends whole frames (it ignores damage
#     clips), so dropping the clips changes nothing. msm parameter lumia_async_dirty (default 1; 0 = the old blocking
#     call, also at runtime). While it sends, a line every 10 s gives the calls, the frames sent and the commit times.
edit('msm_fb.c',
     'static int msm_framebuffer_dirtyfb(struct drm_framebuffer *fb,\n',
     '''/* Lumia #56: dirtyfb on a command-mode plane is sent from a worker, so the caller (Xorg) does not wait for the
 * GPU and the panel transfer on every update */
static bool lumia_async_dirty = true;
module_param(lumia_async_dirty, bool, 0644);
MODULE_PARM_DESC(lumia_async_dirty, "Lumia: 1 = dirtyfb only queues the refresh, a worker sends it (0 = the caller waits)");

static DEFINE_SPINLOCK(lumia_dirty_lock);
static struct drm_framebuffer *lumia_dirty_fb;	/* the next buffer to send, referenced */
static void lumia_dirty_fn(struct work_struct *work);
static DECLARE_DELAYED_WORK(lumia_dirty_work, lumia_dirty_fn);
static atomic_t lumia_dirty_calls;
static bool lumia_dirty_said;
static u64 lumia_dstat_start_ns, lumia_dstat_commit_ns, lumia_dstat_commit_max_ns;
static unsigned int lumia_dstat_frames, lumia_dstat_waits;

/* what is left of 1/60 s since the last frame sent by this worker or #37's */
static unsigned long lumia_dirty_delay(void)
{
	u64 since = ktime_get_ns() - READ_ONCE(lumia_last_commit_ns);

	return since < 16666667 ? (nsecs_to_jiffies(16666667 - since) ?: 1) : 0;
}

static void lumia_dirty_queue(struct drm_framebuffer *fb)
{
	struct drm_framebuffer *old;

	drm_framebuffer_get(fb);
	spin_lock(&lumia_dirty_lock);
	old = lumia_dirty_fb;
	lumia_dirty_fb = fb;
	spin_unlock(&lumia_dirty_lock);
	if (old)
		drm_framebuffer_put(old);
	atomic_inc(&lumia_dirty_calls);
	queue_delayed_work(system_dfl_wq, &lumia_dirty_work, lumia_dirty_delay());	/* no-op if already queued */
}

static void lumia_dirty_fn(struct work_struct *work)
{
	struct drm_framebuffer *fb;
	struct drm_gem_object *obj;
	unsigned long delay = lumia_dirty_delay();
	u64 t0, now, c;

	if (delay) {	/* #37's worker sent a frame meanwhile: keep the 60 frames/s cap */
		queue_delayed_work(system_dfl_wq, &lumia_dirty_work, delay);
		return;
	}
	spin_lock(&lumia_dirty_lock);
	fb = lumia_dirty_fb;
	lumia_dirty_fb = NULL;
	spin_unlock(&lumia_dirty_lock);
	if (!fb)
		return;
	if (!lumia_dirty_said) {
		lumia_dirty_said = true;
		pr_info("lumia: fb%u %ux%u: dirtyfb refreshes are sent from a worker (#56)\\n", fb->base.id, fb->width,
			fb->height);
	}
	obj = msm_framebuffer_bo(fb, 0);
	if (obj && !dma_resv_test_signaled(obj->resv, DMA_RESV_USAGE_WRITE)) {
		lumia_dstat_waits++;
		dma_resv_wait_timeout(obj->resv, DMA_RESV_USAGE_WRITE, false, msecs_to_jiffies(100));
	}
	t0 = ktime_get_ns();
	WRITE_ONCE(lumia_last_commit_ns, t0);
	drm_atomic_helper_dirtyfb(fb, NULL, 0, 0, NULL, 0);
	now = ktime_get_ns();
	c = now - t0;
	if (!lumia_dstat_start_ns)
		lumia_dstat_start_ns = t0;
	lumia_dstat_frames++;
	lumia_dstat_commit_ns += c;
	lumia_dstat_commit_max_ns = max(lumia_dstat_commit_max_ns, c);
	if (now - lumia_dstat_start_ns >= 10 * NSEC_PER_SEC) {
		pr_info("lumia: fb%u dirtyfb: %u calls, %u frames sent in %llu ms (%u fence waits), commit avg %llu.%llu max %llu.%llu ms\\n",
			fb->base.id, atomic_xchg(&lumia_dirty_calls, 0), lumia_dstat_frames,
			div_u64(now - lumia_dstat_start_ns, NSEC_PER_MSEC), lumia_dstat_waits,
			div64_u64(lumia_dstat_commit_ns, lumia_dstat_frames * 1000000ULL),
			div64_u64(lumia_dstat_commit_ns, lumia_dstat_frames * 100000ULL) % 10,
			div_u64(lumia_dstat_commit_max_ns, 1000000), div_u64(lumia_dstat_commit_max_ns, 100000) % 10);
		lumia_dstat_start_ns = 0;
		lumia_dstat_frames = lumia_dstat_waits = 0;
		lumia_dstat_commit_ns = lumia_dstat_commit_max_ns = 0;
	}
	drm_framebuffer_put(fb);
}

static int msm_framebuffer_dirtyfb(struct drm_framebuffer *fb,
''')
edit('msm_fb.c',
     '\tif (refcount_read(&msm_fb->dirtyfb) == 1)\n\t\treturn 0;\n\n'
     '\treturn drm_atomic_helper_dirtyfb(fb, file_priv, flags, color,\n',
     '\tif (refcount_read(&msm_fb->dirtyfb) == 1)\n\t\treturn 0;\n\n'
     '\tif (lumia_phys_dev && READ_ONCE(lumia_async_dirty)) {\t/* Lumia #56 */\n'
     '\t\tlumia_dirty_queue(fb);\n'
     '\t\treturn 0;\n'
     '\t}\n'
     '\treturn drm_atomic_helper_dirtyfb(fb, file_priv, flags, color,\n')

# 57. The black frame on turns back to upright (2026-12-22; build 16's test, user: "its like it glitches before it
#     turns / still see the black sometimes might be the driver itself", then "Yes, build it"). Xorg (modesetting)
#     leaves a rotation with xf86CrtcRotate -> drmmode_shadow_destroy -> drmModeRmFB of the rotation shadow WHILE the
#     panel shows it, and only then sets the new screen buffer. drm_mode_rmfb unlinks the fb from its file
#     (filp_head) and drm_framebuffer_remove commits the primary plane off with the CRTC still on (kernel-made event
#     only): a command-mode frame with no plane, black, ~16-20 ms before the new buffer's commit; and the shadow is
#     then destroyed, so #55 no longer knows the picture the panel shows ("no unchanged picture to keep (the one sent
#     was unknown)") and sends the new buffer as it is. Now, for such a commit on the Lumia screen plane, dpu sends no
#     frame (the panel keeps its picture in its own RAM; the waits after it return at once, the commit's event is
#     still sent by complete_commit, as on upstream's skipped writeback kickoff), and the removed buffer, if it is the
#     one the panel shows, goes into #55's kept list (referenced), so the next fresh screen buffer is held with its
#     picture until the GPU draws into it. Parameter lumia_rmfb_keep (default 1; 0 = as before).
edit('msm_drv.h',
     'void lumia_hold_shown(struct drm_framebuffer *fb, const struct drm_rect *src);\n',
     'void lumia_hold_shown(struct drm_framebuffer *fb, const struct drm_rect *src);\n'
     '/* Lumia #57: the shown screen buffer was removed (plane off, CRTC on): no frame for that commit, keep its picture */\n'
     'void lumia_hold_removed(struct drm_framebuffer *fb, const struct drm_rect *src, unsigned int crtc_index);\n'
     'extern unsigned long lumia_skip_kickoff;\t/* Lumia #57: CRTC index bits, consumed by dpu_kms_flush_commit */\n')
edit('msm_fb.c',
     '/* the refresh worker: true while fb is held (not sent); ends a hold nothing drew into within 300 ms */\n',
     '''/* Lumia #57: the screen plane was turned off with its CRTC on because its buffer was removed (drmModeRmFB of
 * Xorg's rotation shadow before it sets the new screen buffer): dpu sends no frame for that commit, and the removed
 * buffer, if it is what the panel shows, is kept so that the next fresh screen buffer is held with its picture. */
static bool lumia_rmfb_keep = true;
module_param(lumia_rmfb_keep, bool, 0644);
MODULE_PARM_DESC(lumia_rmfb_keep, "MSM8992: no black frame when the screen buffer the panel shows is removed "
		 "(0 = send the plane-off frame as before)");
unsigned long lumia_skip_kickoff;

void lumia_hold_removed(struct drm_framebuffer *fb, const struct drm_rect *src, unsigned int crtc_index)
{
\tstruct drm_framebuffer *put = NULL;
\tconst char *what;
\tbool dirty;
\tint i;

\tif (!READ_ONCE(lumia_rmfb_keep) || fb->width * fb->height < 720 * 720 || fb->format->num_planes != 1)
\t\treturn;
\tset_bit(crtc_index, &lumia_skip_kickoff);
\tspin_lock(&lumia_hold_lock);
\tdirty = lumia_shown_dirty;
\tif (lumia_shown != fb) {
\t\twhat = "the panel shows a kept picture: that stays";
\t} else if (fb == lumia_keep[0] || fb == lumia_keep[1]) {
\t\twhat = "it was kept already";
\t} else {
\t\tput = lumia_keep[LUMIA_KEEP - 1];
\t\tfor (i = LUMIA_KEEP - 1; i > 0; i--) {
\t\t\tlumia_keep[i] = lumia_keep[i - 1];
\t\t\tlumia_keep_src[i] = lumia_keep_src[i - 1];
\t\t\tlumia_keep_bad[i] = lumia_keep_bad[i - 1];
\t\t}
\t\tdrm_framebuffer_get(fb);
\t\tlumia_keep[0] = fb;
\t\tlumia_keep_src[0] = *src;
\t\tlumia_keep_bad[0] = false;
\t\tWRITE_ONCE(lumia_hold_watch, true);
\t\twhat = "kept: the next new screen buffer shows its picture until something draws into it";
\t}
\tspin_unlock(&lumia_hold_lock);
\tif (put)
\t\tdrm_framebuffer_put(put);
\tmod_delayed_work(system_dfl_wq, &lumia_hold_gc_work, msecs_to_jiffies(400));
\tpr_info("lumia: fb%u %ux%u was removed while on the screen: no frame sent for that commit (the panel keeps its picture); %s%s (#57)\\n",
\t\tfb->base.id, fb->width, fb->height, what, dirty ? " (the GPU had drawn into it since it was sent)" : "");
}

/* the refresh worker: true while fb is held (not sent); ends a hold nothing drew into within 300 ms */
''')
edit('disp/dpu1/dpu_plane.c',
     '\tif (!new_state->visible) {\n'
     '\t\t_dpu_plane_atomic_disable(plane);\n'
     '\t} else {\n',
     '\tif (!new_state->visible) {\n'
     '\t\t/* Lumia #57: the screen plane goes off with its CRTC still on because its buffer was removed (no longer\n'
     '\t\t * owned by a file: drmModeRmFB) and no userspace event: send no frame for this commit */\n'
     '\t\tstruct drm_plane_state *old_state = drm_atomic_get_old_plane_state(state, plane);\n'
     '\t\tstruct drm_crtc_state *cs = old_state && old_state->crtc ?\n'
     '\t\t\tdrm_atomic_get_new_crtc_state(state, old_state->crtc) : NULL;\n'
     '\n'
     '\t\tif (cs && old_state->fb && !new_state->fb && plane == old_state->crtc->primary &&\n'
     '\t\t    _dpu_plane_get_kms(plane)->catalog == &dpu_msm8992_cfg && cs->active &&\n'
     '\t\t    !drm_atomic_crtc_needs_modeset(cs) && !(cs->event && cs->event->base.file_priv) &&\n'
     '\t\t    list_empty(&old_state->fb->filp_head))\n'
     '\t\t\tlumia_hold_removed(old_state->fb, &old_state->src, drm_crtc_index(old_state->crtc));\n'
     '\t\t_dpu_plane_atomic_disable(plane);\n'
     '\t} else {\n')
edit('disp/dpu1/dpu_kms.c',
     '\tfor_each_crtc_mask(dpu_kms->dev, crtc, crtc_mask) {\n'
     '\t\tif (!crtc->state->active)\n'
     '\t\t\tcontinue;\n'
     '\n'
     '\t\ttrace_dpu_kms_commit(DRMID(crtc));\n',
     '\tfor_each_crtc_mask(dpu_kms->dev, crtc, crtc_mask) {\n'
     '\t\t/* Lumia #57: the screen plane went off because its buffer was removed: send no (black) frame */\n'
     '\t\tbool lumia_skip = test_and_clear_bit(drm_crtc_index(crtc), &lumia_skip_kickoff);\n'
     '\n'
     '\t\tif (!crtc->state->active || lumia_skip)\n'
     '\t\t\tcontinue;\n'
     '\n'
     '\t\ttrace_dpu_kms_commit(DRMID(crtc));\n')
