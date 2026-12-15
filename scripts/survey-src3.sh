#!/bin/bash
K=/tmp/lumia-ksrc/linux-7.3.8; cd $K/drivers/gpu/drm/msm || exit 1
echo "== 20nm pll?"; grep -n -i 'pll' dsi/phy/dsi_phy_20nm.c | head; ls dsi/phy/
echo "== separate gpu / headless"; grep -rn -E 'separate_gpu_kms|headless|msm_gpu_probe|msm_gpu_no_components' *.c adreno/adreno_device.c | head -20
echo "== vram carveout"; grep -rn -E 'allow_vram_carveout|module_param.*vram|MODULE_PARM_DESC\(vram' *.c adreno/*.c | head
echo "== ocmem in a4xx"; grep -n -E 'ocmem|gmem' adreno/a4xx_gpu.c | head
echo "== adreno compat"; grep -n -A8 'dt_match\[\]' adreno/adreno_device.c
echo "== opp/clk names in adreno"; grep -n -E 'devm_clk_bulk_get|"core"|"iface"|rbbmtimer|"mem_iface"|devm_pm_opp' adreno/adreno_gpu.c msm_gpu.c | head
echo "== firmware path"; grep -n -E 'fwloc|qcom/' adreno/adreno_gpu.c | head
echo "== Makefile header gen"; grep -n -E 'gen_header|\.xml' Makefile | head
ls /mnt/mnj/usr/lib/firmware/qcom/ 2>/dev/null | grep -E 'a4|a3'
