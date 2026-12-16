#!/bin/sh
# Fetch the upstream OCMEM driver source, drivers/soc/qcom/ocmem.c of Linux v7.3.8 (12235 bytes), from the stable
# tree on git.kernel.org (approved 2026-12-15) into its own folder. fetch-kernel-src.sh does not extract it.
set -eu
D=/tmp/lumia-ocmem-src
SHA=91dfa20166b53f8416e0057184e8520cb8db04d54366c83deb0e97502f35bfde
rm -rf $D && mkdir -p $D
curl -fsSL --max-time 120 -o $D/ocmem.c \
    'https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/plain/drivers/soc/qcom/ocmem.c?h=v7.3.8'
echo "$SHA  $D/ocmem.c" | sha256sum -c -
