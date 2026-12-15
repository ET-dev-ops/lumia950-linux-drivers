#!/bin/bash
D=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm/disp/dpu1
echo "== rm ctl reserve"
awk '/^static int _dpu_rm_reserve_ctls/,/^}/' $D/dpu_rm.c
grep -n -B2 -A10 'static bool _dpu_rm_needs_split_display' $D/dpu_rm.c
echo "== split pipe top"
awk '/^static void dpu_hw_setup_split_pipe/,/^}/' $D/dpu_hw_top.c
echo "== vsync source / te"
grep -n -E 'vsync_sel|setup_vsync_source|VSYNC_SOURCE|te-source|te_source' $D/*.c | head -20
echo "== tearcheck pp"
awk '/^static int dpu_hw_pp_setup_te_config/,/^}/' $D/dpu_hw_pingpong.c
echo "== opp / core clk"
grep -n -E 'opp|max_core_clk_rate' $D/dpu_kms.c | head -20
echo "== dpu irq offsets for 1.x"
grep -n -B2 -A12 'dpu_intr_set_legacy\[\]' $D/dpu_hw_interrupts.c | head -30
grep -n -E 'core_major_ver < |core_major_ver <=|DPU_HW_VER|mdss_ver->core_major_ver' $D/*.c | head -30
