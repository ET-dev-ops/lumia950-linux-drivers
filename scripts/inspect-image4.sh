#!/bin/sh
M=/mnt/mnj
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M || exit 1
echo "--- calamares sequence"; sed -n '/^sequence:/,/^[a-z]/p' $M/usr/share/calamares/settings.conf
echo "--- displaymanager module"; cat $M/usr/share/calamares/modules/displaymanager.conf 2>/dev/null | grep -v '^#' | grep -v '^$'
echo "--- shellprocess modules"; for f in $M/usr/share/calamares/modules/shellprocess*.conf; do echo "## $f"; grep -v '^#' $f | grep -v '^$'; done
echo "--- sudoers oem"; cat $M/etc/sudoers.d/* 2>/dev/null
echo "--- getty / tty"; ls $M/etc/systemd/system/getty.target.wants 2>&1
echo "--- display-manager"; readlink $M/etc/systemd/system/display-manager.service
