#!/bin/bash
M=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm
echo "== tearcheck setup"
awk '/^static int pingpong_tearcheck_setup/,/^}/' $M/disp/mdp5/mdp5_cmd_encoder.c
echo "== split display"
awk '/^int mdp5_cmd_encoder_set_split_display/,/^}/' $M/disp/mdp5/mdp5_cmd_encoder.c
echo "== mdp5_encoder_set_split_display / split_display callers"
grep -rn 'set_split_display' $M | head
awk '/^static void send_start_signal|^static void mdp5_ctl_.*start|^int mdp5_ctl_commit/,/^}/' $M/disp/mdp5/mdp5_ctl.c | head -80
echo "== VSYNC_IN_EN / SYNC_CONFIG bits"
grep -n -E 'SYNC_CONFIG_VSYNC_(COUNTER_EN|IN_EN)|SPLIT_DPL_(UPPER|LOWER)_(SMART|SWAP|INTF)|REG_MDP5_SPLIT_DPL|MDP5_SPLIT_DPL' $M/disp/mdp5/mdp5.xml.h | head -20
echo "== dsi cmd mode trigger config"
grep -n -E 'TRIG_CTRL|CMD_CFG|CMD_MDP_STREAM|TE|ext_te|te_source' $M/dsi/dsi_host.c | head -40
