#!/bin/bash
# Read-only: which SSPP registers DPU programs (image size, pixel extension, op mode).
d=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm/disp/dpu1
grep -n -E 'IMG_SIZE|define SSPP_SRC_SIZE|SW_PIX_EXT|PE_OVERRIDE|OP_MODE|BIT\(31\)' $d/dpu_hw_sspp.c | head -40
echo =====
n=$(grep -n 'static void dpu_hw_sspp_setup_rects' $d/dpu_hw_sspp.c | cut -d: -f1)
sed -n "$n,$((n+70))p" $d/dpu_hw_sspp.c
echo ===== pe
grep -n -E 'setup_pe|pe_config|_dpu_plane_setup_pixel_ext|pixel_ext' $d/dpu_plane.c $d/dpu_hw_sspp.c | head -20
echo ===== mdp5 img size
sed -n '745,765p' /tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm/disp/mdp5/mdp5_plane.c
