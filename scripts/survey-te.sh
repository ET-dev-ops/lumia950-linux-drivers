#!/bin/bash
# Read-only: where DPU turns the PP external-TE input back on, and the SSPP struct fields.
d=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm/disp/dpu1
grep -n -E 'connect_external_te' $d/*.c $d/*.h
echo =====
n=$(grep -n 'static int dpu_hw_pp_connect_external_te' $d/dpu_hw_pingpong.c | cut -d: -f1)
sed -n "$n,$((n+25))p" $d/dpu_hw_pingpong.c
echo =====
n=$(grep -n 'static void _dpu_encoder_phys_cmd_connect_te' $d/dpu_encoder_phys_cmd.c | cut -d: -f1)
sed -n "$n,$((n+20))p" $d/dpu_encoder_phys_cmd.c
echo ===== sspp struct
n=$(grep -n '^struct dpu_hw_sspp {' $d/dpu_hw_sspp.h | cut -d: -f1)
sed -n "$n,$((n+20))p" $d/dpu_hw_sspp.h
echo ===== setup_rects_impl
n=$(grep -n 'void dpu_hw_setup_rects_impl' $d/dpu_hw_sspp.c | cut -d: -f1)
sed -n "$n,$((n+45))p" $d/dpu_hw_sspp.c
