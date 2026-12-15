#!/bin/bash
# Read-only: DPU pingpong tear-check setup, and where the encoder fills tc_cfg.
f=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1/dpu_hw_pingpong.c
grep -n 'static int dpu_hw_pp_enable_te' -A 45 $f
grep -n 'mdss_ver\|dpu_hw_pingpong_init' $f | head
e=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1/dpu_encoder_phys_cmd.c
grep -n 'tc_cfg\.' $e
grep -n 'lumia\|msm8992' $e
