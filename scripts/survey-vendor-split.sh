#!/bin/bash
# Read-only: vendor split-display, CTL_TOP and mixer setup for dual DSI (MDP 1.10).
cd /tmp/lumia-downstream/mdss || exit 1
grep -n -E 'SPLIT_DISPLAY|CTL_TOP|split_flush|MDSS_MDP_CTL_OP_|is_split_lm|mdss_mdp_get_split_ctl|src_split' mdss_mdp_ctl.c | head -60
echo "===== split display enable"
n=$(grep -n 'static void mdss_mdp_ctl_split_display_enable' mdss_mdp_ctl.c | cut -d: -f1)
[ -n "$n" ] && sed -n "$n,$((n+50))p" mdss_mdp_ctl.c
echo "===== hwio split / ctl defines"
grep -n -E 'SPLIT|CTL_TOP|CTL_OP_|CTL_START|CTL_FLUSH|CTL_SW_RESET|INTF_SEL|MODE_SEL|PACK_3D|PP_AUTOREFRESH|PP_TEAR|PP_SYNC' mdss_mdp_hwio.h | head -60
