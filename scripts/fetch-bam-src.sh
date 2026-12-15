#!/bin/sh
# Fetch bam_dma.c and i2c-qup.c (v7.3.8) to read why BAM probe returns -EINVAL. Read-only use.
set -eu
S=/tmp/lumia-src2
rm -rf $S && mkdir -p $S && cd $S
B="https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/plain"
curl -fsSL --max-time 120 -o bam_dma.c "$B/drivers/dma/qcom/bam_dma.c?h=v7.3.8"
curl -fsSL --max-time 120 -o i2c-qup.c "$B/drivers/i2c/busses/i2c-qup.c?h=v7.3.8"
grep -n -E 'EINVAL|controlled_remotely|powered_remotely|num-channels|num-ees|bamclk|static int bam_dma_probe' bam_dma.c | head -60
echo ---
grep -n -E 'qup_i2c_req_dma\(|EPROBE_DEFER|nodma|channel not available' i2c-qup.c
