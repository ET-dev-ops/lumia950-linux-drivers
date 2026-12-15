#!/bin/bash
K=/tmp/lumia-ksrc/linux-7.3.8; cd $K || exit 1
echo "== mdp5 msm8x94 cfg"; sed -n '437,540p' drivers/gpu/drm/msm/disp/mdp5/mdp5_cfg.c
echo "== mmcc mdss/oxili branches + rcgs"
grep -n -E '^static struct clk_(branch|rcg2|alpha_pll|pll) (mdss_|oxili|byte|pclk|esc|mdp_clk|mmss_misc|mmpll|ocmemcx|mmss_mmssnoc|mmss_s0)' drivers/clk/qcom/mmcc-msm8994.c
grep -n -E 'halt_reg|cmd_rcgr|\.enable_reg|\.offset' drivers/clk/qcom/mmcc-msm8994.c | head -0
python3 - <<'EOF'
import re
src=open('/tmp/lumia-ksrc/linux-7.3.8/drivers/clk/qcom/mmcc-msm8994.c').read()
for m in re.finditer(r'static struct (clk_branch|clk_rcg2|clk_alpha_pll|gdsc) (\w+) = \{(.*?)\n\};', src, re.S):
    kind,name,body=m.groups()
    if not re.search(r'mdss|mdp|byte|pclk|esc|oxili|mmpll|ocmem|misc|ahb_clk_src|axi_clk_src', name): continue
    regs=re.findall(r'\.(halt_reg|cmd_rcgr|offset|gdscr|enable_reg)\s*=\s*(0x[0-9a-fA-F]+)', body)
    print(f'{kind:14s} {name:34s} ' + ' '.join(f'{k}={v}' for k,v in regs))
EOF
echo "== mdp5 xml INTF/PP/CTL regs"
grep -n -E '<reg32 offset="0x[0-9a-fA-F]+" name="(TIMING_ENGINE_EN|HSYNC_CTL|VSYNC_PERIOD_F0|VSYNC_LEN_F0|DISPLAY_VSTART_F0|DISPLAY_VEND_F0|DISPLAY_HCTL|PANEL_FORMAT|ACTIVE_HCTL|TEAR_CHECK_EN|SYNC_CONFIG_VSYNC|SYNC_CONFIG_HEIGHT|DISP_INTF_SEL|SPLIT_DPL_EN|SPLIT_DPL_UPPER|SPLIT_DPL_LOWER|OP_MODE|LAYER_REG|TOP|FLUSH|START|HW_VERSION|MUX_SEL|INTR_EN|VIDEO_MODE_CTRL|CTRL|VID_CFG0|CMD_CFG0|ACTIVE_H|ACTIVE_V|TOTAL|ACTIVE_VSYNC|ACTIVE_HSYNC|CLKOUT_TIMING_CTRL|LANE_CTRL|LANE_SWAP_CTRL)"' drivers/gpu/drm/msm/registers/display/mdp5.xml drivers/gpu/drm/msm/registers/display/dsi.xml | head -80
