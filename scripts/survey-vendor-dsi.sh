#!/bin/bash
# Read-only: vendor DSI controller setup for dual-DSI command mode (registers written, split/sync handling).
cd /tmp/lumia-downstream/mdss || exit 1
n=$(grep -n '^void mdss_dsi_host_init' mdss_dsi_host.c | cut -d: -f1)
sed -n "$n,$((n+150))p" mdss_dsi_host.c | grep -n -E 'MIPI_OUTP|split|sync|broadcast|cmd_sync|dual|ndx|DSI_CTRL_|if \(|0x0' | head -80
echo ===== split/sync elsewhere
grep -n -E 'cmd_sync_wait|SYNC|is_split|split_display|0x0230|0x0234|0x0238|0x01b0|0x01b4|0x0110' mdss_dsi_host.c | head -40
