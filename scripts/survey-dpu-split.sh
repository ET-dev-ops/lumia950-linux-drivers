#!/bin/bash
# Read-only: when does DPU 7.3.8 use two SSPPs (pipe + r_pipe) for one plane on a dual-LM CRTC?
d=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm/disp/dpu1
grep -n -E 'max_linewidth|r_pipe|pipe\[1\]|num_mixers|PIPES_PER|src_split|DPU_SSPP_SMART_DMA|multirect|num_lm|lm_idx|stage_idx' $d/dpu_plane.c | head -80
echo =====
grep -n -E 'static int dpu_plane_atomic_check_sspp|static int dpu_plane_split|_dpu_plane_split|dpu_plane_atomic_check_nosspp|dpu_plane_virtual|dpu_assign_plane_resources|static int dpu_plane_try_multirect|dpu_plane_is_multirect' $d/dpu_plane.c
echo =====
grep -n -E 'stage_cfg->stage|lm_idx|num_mixers|_dpu_crtc_blend_setup_pipe' $d/dpu_crtc.c | head -40
