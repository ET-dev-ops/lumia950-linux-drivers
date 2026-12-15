#!/bin/bash
# Read-only: where DPU writes each mixer's blend stages, and the 1.x CTL blendstage writer.
f=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1/dpu_crtc.c
n=$(grep -n '^static void _dpu_crtc_blend_setup(struct drm_crtc' $f | cut -d: -f1)
sed -n "$((n+20)),$((n+75))p" $f
echo ===== ctl
c=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1/dpu_hw_ctl.c
grep -n -E 'setup_blendstage|update_pending_flush_sspp' $c | head
grep -n 'msm8992' /tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1/dpu_crtc.c | head
