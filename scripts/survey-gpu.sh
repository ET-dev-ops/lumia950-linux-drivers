#!/bin/bash
# Read-only survey for Adreno 418 on MSM8992: what the msm tree supports, and what the display DTB describes.
M=/tmp/lumia-msmtree/drivers/gpu/drm/msm
echo "== a4xx catalog entries (adreno_device.c / catalog)"
grep -rn -E "ADRENO_CHIP_IDS\(|0x0402|0x0403|0x0400|0x0401|a4xx_gpu_init|\"a4[0-9]{2}" $M/adreno/*.c | grep -v '^.*a5\|a6' | head -20
echo "== carveout / no-IOMMU paths"
grep -rn -E "allow_vram_carveout|No memory protection|vram" $M/adreno/adreno_device.c $M/adreno/a4xx_gpu.c $M/msm_drv.c $M/msm_gpu.c 2>/dev/null | head -20
echo "== ocmem use"
grep -rn -E "ocmem" $M/adreno/*.c | head -8
echo "== GPU_ID / chip id reporting"
grep -n -E "MSM_PARAM_GPU_ID|MSM_PARAM_CHIP_ID|MSM_PARAM_GMEM_SIZE" $M/adreno/adreno_gpu.c | head -6
echo "== DTB nodes (talkman-display.dtb)"
D=/mnt/c/Users/USER/Desktop/LumiaLinux/out/dtbs/talkman-display.dtb
[ -f $D ] || D=$(find /mnt/c/Users/USER/Desktop/LumiaLinux/out -name 'talkman-display.dtb' | head -1)
echo "dtb: $D"
command -v dtc >/dev/null && dtc -I dtb -O dts -q $D 2>/dev/null > /tmp/talkman-display.dts
grep -n -E "gpu@|adreno|ocmem|iommu@|kgsl|gdsc|clock-controller@fd8c0000|rpm-requests|smd-rpm|rpmcc|regulators|pm8994-regulators|pmi8994" /tmp/talkman-display.dts | head -40
