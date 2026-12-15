#!/bin/bash
# Runs build-msm.sh with its output in /tmp/build-msm.log, then shows the checks and which Lumia patches landed.
tr -d '\r' < /mnt/c/Users/USER/Desktop/LumiaLinux/scripts/build-msm.sh > /tmp/bm.sh
bash /tmp/bm.sh > /tmp/build-msm.log 2>&1; echo "build rc=$?"
grep -E 'error|warning:|undefined|vermagic' /tmp/build-msm.log | head -20
sed -n '/exported-symbol set/,$p' /tmp/build-msm.log | head -4
cd /tmp/lumia-msmtree/drivers/gpu/drm/msm
grep -c 'Lumia #2[45]' msm_gem.c msm_fb.c disp/dpu1/dpu_encoder.c
ls -l --time-style=+%T msm.ko /mnt/c/Users/USER/Desktop/LumiaLinux/out/msm.ko
