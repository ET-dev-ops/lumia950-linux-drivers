#!/bin/sh
M=/mnt/mnj
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M || exit 1
echo "--- xorg-server"; for d in $M/var/lib/pacman/local/xorg-server-[0-9]*; do grep -A4 -E '^%(VERSION|PROVIDES)%' $d/desc; done
echo "--- mesa / dri"; ls -d $M/var/lib/pacman/local/mesa-* 2>&1; ls $M/usr/lib/dri/ 2>&1 | head -20
echo "--- xf86 pkgs"; ls -d $M/var/lib/pacman/local/xf86-* 2>&1
echo "--- repo"; grep -m2 -E '^Server' $M/etc/pacman.d/mirrorlist; grep -E '^(Branch|Protocols)' $M/etc/pacman-mirrors.conf
grep -E '^(SigLevel|LocalFileSigLevel)' $M/etc/pacman.conf
echo "--- libs for init tools"
for b in bash mount umount findfs switch_root cp mkdir sed cat sleep ln chroot kmod sync rm ls tar mv dmesg; do
  f=$M/usr/bin/$b; [ -e "$f" ] || { echo "$b MISSING"; continue; }
  printf "%s: " $b; readelf -d "$(readlink -f $f)" 2>/dev/null | sed -n 's/.*Shared library: \[\(.*\)\]/\1/p' | tr '\n' ' '; echo
done
