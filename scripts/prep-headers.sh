#!/bin/sh
set -eu
S=/tmp/lumia-src
H=/tmp/lumia-hdr
KVER=7.3.8-2-aarch64-ARCH
curl -fsSL --max-time 120 -o $S/rmi_bus.h "https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/plain/drivers/input/rmi4/rmi_bus.h?h=v7.3.8"
grep -n -E '^#include' $S/rmi_bus.h

rm -rf $H && mkdir -p $H
tar -xJf /tmp/lumia-dl/linux-aarch64-headers-7.3.8-2-aarch64.pkg.tar.xz -C $H
B=$H/usr/lib/modules/$KVER/build
echo "build dir: $(readlink -f $B)"
cat $B/include/config/kernel.release 2>/dev/null || cat $B/include/generated/utsrelease.h
echo "--- host tools"
for t in scripts/basic/fixdep scripts/mod/modpost scripts/mod/mk_elfconfig; do
    [ -e $B/$t ] && file -b $B/$t | cut -c1-60 | sed "s|^|$t: |" || echo "$t: absent"
done
ls $B/scripts/mod/ | tr '\n' ' '; echo
ls $B/scripts/basic/ | tr '\n' ' '; echo
echo "--- exported symbols used by rmi_i2c"
grep -E '\s(rmi_register_transport_device|rmi_unregister_transport_device|rmi_driver_suspend|rmi_driver_resume|rmi_set_attn_data)\s' $B/Module.symvers || echo "symbols not found in Module.symvers"
grep -c . $B/Module.symvers
