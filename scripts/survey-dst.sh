#!/bin/bash
# Read-only: where DPU uses pipe dst rects after the plane split (to make sure a right pipe at x=0 passes).
f=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1/dpu_plane.c
grep -n -E 'dst_rect\.x|dst_rect\)|r_pipe_cfg->dst|drm_rect_intersect|overlap' $f | head -40
c=/tmp/lumia-msmtree/drivers/gpu/drm/msm/disp/dpu1/dpu_crtc.c
grep -n -E 'dst_rect|pipe_cfg' $c | head -20
