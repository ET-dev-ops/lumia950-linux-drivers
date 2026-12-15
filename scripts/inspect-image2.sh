#!/bin/sh
# Read-only: X11/fbdev readiness of the Manjaro image, plus framebuffer hints from UEFI.elf.
M=/mnt/mnj
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M || exit 1
echo "--- xorg drivers"; ls $M/usr/lib/xorg/modules/drivers/ 2>&1
echo "--- xorg input"; ls $M/usr/lib/xorg/modules/input/ 2>&1
echo "--- X server"; ls -la $M/usr/bin/Xorg $M/usr/lib/Xorg 2>&1 | head -3
echo "--- sessions"; ls $M/usr/share/xsessions $M/usr/share/wayland-sessions 2>&1
echo "--- xorg.conf.d"; ls $M/etc/X11/xorg.conf.d 2>&1
echo "--- plasma version"; ls $M/usr/lib/libKF5Plasma* 2>/dev/null | head -1; grep -m1 -E "^Version|X-KDE-PluginInfo-Version" $M/usr/share/xsessions/plasma.desktop 2>/dev/null
cat $M/usr/share/xsessions/plasma.desktop 2>/dev/null | grep -E "^(Exec|Name)="
echo "--- calamares"; ls $M/usr/share/calamares 2>&1 | head; ls -la $M/usr/bin/calamares 2>&1
echo "--- environment"; cat $M/etc/environment
echo "--- os-release"; grep -E "^(NAME|VERSION_ID|BUILD_ID)=" $M/etc/os-release
echo "--- systemd version"; ls $M/usr/lib/systemd/libsystemd-shared-*.so 2>/dev/null
