#!/bin/bash
# Read-only: DSI CLK_CTRL / CLK_STATUS bit names, and how msm enables DSI1 clocks in bonded mode.
h=/tmp/lumia-msmtree/drivers/gpu/drm/msm/generated/dsi.xml.h
grep -n -A40 'define REG_DSI_CLK_STATUS' $h | grep -E 'define' | head -20
echo ===
grep -n -A30 'define REG_DSI_CLK_CTRL' $h | grep define | head -14
echo === vendor
grep -n -i -E 'clk_status|0x011c|0x0120' /tmp/lumia-downstream/mdss/mdss_dsi*.c | head
