#!/bin/bash
D=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm
C=$D/disp/dpu1/dpu_hw_catalog.c
echo "== pp sblk / vbif / masks"
grep -n -A8 -E 'msm8996_pp_sblk =|^static const struct dpu_vbif_cfg msm8996_vbif|define (VIG|RGB|DMA)_MSM8996_MASK|define MIXER_MSM8998_MASK' $C | head -80
echo "== catalog includes"
grep -n -E '#include "catalog' $C
echo "== smp / mmb in dpu"
grep -rn -i -E '\bsmp\b|mmb' $D/disp/dpu1/*.c | head
echo "== dpu_kms_mmap_mdp5"
awk '/^static int dpu_kms_mmap_mdp5/,/^}/' $D/disp/dpu1/dpu_kms.c
echo "== extern cfgs"
grep -n 'extern const struct dpu_mdss_cfg dpu_msm8996_cfg' $D/disp/dpu1/dpu_hw_catalog.h
echo "== msm_drv migration lists"
sed -n '970,1040p' $D/msm_drv.c
echo "== cdm optional?"
grep -n -E 'catalog->cdm|->cdm\b' $D/disp/dpu1/*.c | head
echo "== dsc_count zero ok?"
grep -n 'dsc_count' $D/disp/dpu1/*.c | head
