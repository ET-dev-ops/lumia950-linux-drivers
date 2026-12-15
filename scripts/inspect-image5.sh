#!/bin/sh
# Read-only look at the Manjaro image: resize-fs, logind, calamares autostart, time sync, sleep config.
M=/mnt/mnj
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M
echo "=== resize-fs units"; grep -rl 'resize-fs' $M/usr/lib/systemd/system $M/etc/systemd/system 2>/dev/null
for f in $(grep -rl 'resize-fs' $M/usr/lib/systemd/system 2>/dev/null); do echo "--- $f"; cat $f; done
echo "=== enabled links"; find $M/etc/systemd/system -name 'resize*' -o -name 'cleanupoem*' -o -name 'pacman-init*' -o -name '*timesync*' | sed "s|$M||"
echo "=== resize-fs script"; s=$(grep -h '^ExecStart' $M/usr/lib/systemd/system/resize-fs.service 2>/dev/null | cut -d= -f2 | cut -d' ' -f1); echo "$s"; [ -n "$s" ] && cat $M$s
echo "=== logind.conf"; grep -v '^#' $M/etc/systemd/logind.conf | grep .; ls $M/etc/systemd/logind.conf.d $M/usr/lib/systemd/logind.conf.d 2>/dev/null
echo "=== sleep.conf"; grep -v '^#' $M/etc/systemd/sleep.conf | grep .
echo "=== calamares autostart"; grep -rl -i calamares $M/etc/xdg/autostart $M/home/oem/.config/autostart $M/etc/skel 2>/dev/null
echo "=== oem things"; grep -rl -i 'oem' $M/usr/lib/systemd/system $M/etc/systemd/system 2>/dev/null
echo "=== pacman-init"; cat $M/usr/lib/systemd/system/pacman-init.service 2>/dev/null
