#!/bin/bash
# Read-only: does msm 7.3.8 still scan out without an IOMMU (VRAM carveout), and how big is CMA?
m=/tmp/lumia-ksrc/linux-7.3.8/drivers/gpu/drm/msm
grep -n -E 'no IOMMU|fallback to phys|MODULE_PARM_DESC\(vram|vram_size|msm_use_mmu|device_iommu_mapped' $m/*.c $m/disp/dpu1/dpu_kms.c | head -30
echo =====
n=$(grep -n 'struct drm_gpuvm \*msm_kms_init_vm' $m/msm_kms.c | cut -d: -f1)
[ -n "$n" ] && sed -n "$n,$((n+45))p" $m/msm_kms.c
echo ===== kernel config
zcat /tmp/lumia-hdr/config.gz 2>/dev/null | grep -E 'CONFIG_CMA_SIZE|CONFIG_DMA_CMA|CONFIG_CMA=' ||
  grep -h -E 'CONFIG_CMA_SIZE|CONFIG_DMA_CMA|CONFIG_CMA=' $(find /tmp/lumia-hdr -name .config | head -1)
