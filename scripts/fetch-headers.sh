#!/bin/sh
# Re-fetch linux-aarch64-headers 7.3.8-2 (approved 2026-12-14; WSL's /tmp was wiped), verify its signature with
# the keyrings shipped in the Manjaro image, unpack it to /tmp/lumia-hdr and rebuild the x86 host helpers
# (fixdep, modpost) that out-of-tree module builds need. Nothing else is downloaded. Since 2026-12-19 the package
# stays in /root/lumia-cache (WSL restarts wipe /tmp, not /root) and is only downloaded when it is not there.
set -eu
DL=/root/lumia-cache
H=/tmp/lumia-hdr
M=/mnt/mnj
HD=linux-aarch64-headers-7.3.8-2-aarch64.pkg.tar.xz
mkdir -p $DL $M && cd $DL
sh /mnt/c/Users/USER/Desktop/LumiaLinux/scripts/mount-image.sh    # read-only loop + noload
mountpoint -q $M || { echo "the image is not mounted at $M" >&2; exit 1; }
[ -s $HD ]     || curl -fsSL --max-time 600 -o $HD     http://mirror.archlinuxarm.org/aarch64/core/$HD
[ -s $HD.sig ] || curl -fsSL --max-time 300 -o $HD.sig http://mirror.archlinuxarm.org/aarch64/core/$HD.sig
ls -l $HD $HD.sig
export GNUPGHOME=$DL/gnupg; rm -rf $GNUPGHOME; mkdir -m 700 $GNUPGHOME
for k in $M/usr/share/pacman/keyrings/*.gpg; do gpg --batch --quiet --import "$k" 2>/dev/null || true; done
v=$(gpg --batch --status-fd 1 --verify $HD.sig $HD 2>/dev/null | grep -E 'GOODSIG|BADSIG|ERRSIG|NO_PUBKEY' || true)
echo "signature: $v"
case "$v" in *GOODSIG*) ;; *) echo "SIGNATURE NOT GOOD: stopping" >&2; exit 1;; esac
sha256sum $HD
rm -rf $H && mkdir -p $H
tar -xJf $DL/$HD -C $H
B=$H/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
cat $B/include/config/kernel.release 2>/dev/null || true
cd $B
gcc -O2 -I scripts/include -o scripts/basic/fixdep scripts/basic/fixdep.c
gcc -O2 -I scripts/include -o scripts/mod/modpost \
    scripts/mod/modpost.c scripts/mod/file2alias.c scripts/mod/sumversion.c scripts/mod/symsearch.c
file -b scripts/basic/fixdep scripts/mod/modpost | cut -c1-40
grep -c . Module.symvers
