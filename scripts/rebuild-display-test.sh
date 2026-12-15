#!/bin/bash
# Rebuild everything the display test boot needs: panel module, display DTB, firstboot overlay/initramfs.
set -e
cd /mnt/c/Users/USER/Desktop/LumiaLinux/scripts
for f in build-panel.sh build-display-dtb.sh build-firstboot.sh; do tr -d '\r' < $f > /tmp/$f; done
bash /tmp/build-panel.sh 2>&1 | tail -4
strings ../out/panel-lumia-talkman.ko | grep -m1 -E 'clock_khz' || true
bash /tmp/build-display-dtb.sh 2>&1 | grep -v -i warning | grep -E 'pixel|talkman-display|added'
dtc -I dtb -O dts ../out/dtbs/talkman-display.dtb 2>/dev/null | grep -E 'msm8992-mdp5|opp-hz|dsi0pll' || true
dtc -I dtb -O dts ../out/dtbs/talkman-display.dtb 2>/dev/null | grep -A3 'dsi0-pll' | grep clock-frequency || true
bash /tmp/build-firstboot.sh 2>&1 | grep -E 'overlay version|lumia/.*\.ko|error|missing|syntax' || true
