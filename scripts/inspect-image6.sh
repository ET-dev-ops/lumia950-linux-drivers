#!/bin/sh
M=/mnt/mnj
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M
echo "=== resize-fs"; cat $M/usr/bin/resize-fs
echo "=== autostart desktop"; grep -E '^(Exec|X-|OnlyShow|Hidden)' $M/etc/skel/.config/autostart/calamares.desktop
echo "=== sudoers"; grep -rh -v '^#' $M/etc/sudoers $M/etc/sudoers.d/ | grep -E 'ALL'
echo "=== calamares bins"; ls -l $M/usr/bin/calamares* 2>&1
echo "=== pacman owners"; grep -l -E '^usr/bin/(calamares|resize-fs)' $M/var/lib/pacman/local/*/files | sed "s|$M/var/lib/pacman/local/||"
echo "=== rtc/timesync"; ls $M/etc/systemd/system/sysinit.target.wants/ $M/etc/systemd/system/multi-user.target.wants/
