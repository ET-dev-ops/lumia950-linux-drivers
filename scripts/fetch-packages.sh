#!/bin/sh
# Downloads the two approved packages (+ detached signatures) into a fresh directory and verifies them
# with the keyrings shipped in the Manjaro image (read-only mount at /mnt/mnj).
set -eu
DL=/tmp/lumia-dl
M=/mnt/mnj
rm -rf $DL && mkdir -p $DL && cd $DL
mountpoint -q $M || mount -o ro,loop,offset=511705088 /mnt/h/Manjaro-ARM-kde-plasma-generic-23.02.img $M

FB=xf86-video-fbdev-0.5.0-3-aarch64.pkg.tar.xz
HD=linux-aarch64-headers-7.3.8-2-aarch64.pkg.tar.xz
curl -fsSL --max-time 300 -o $FB      https://muug.ca/mirror/manjaro/arm-stable/extra/aarch64/$FB
curl -fsSL --max-time 300 -o $FB.sig  https://muug.ca/mirror/manjaro/arm-stable/extra/aarch64/$FB.sig
curl -fsSL --max-time 600 -o $HD      http://mirror.archlinuxarm.org/aarch64/core/$HD
curl -fsSL --max-time 300 -o $HD.sig  http://mirror.archlinuxarm.org/aarch64/core/$HD.sig
ls -l

echo "--- keyrings in image"; ls $M/usr/share/pacman/keyrings/
export GNUPGHOME=$DL/gnupg; mkdir -m 700 $GNUPGHOME
for k in $M/usr/share/pacman/keyrings/*.gpg; do gpg --batch --quiet --import "$k" 2>/dev/null || true; done
for f in $FB $HD; do
    echo "--- verify $f"
    gpg --batch --verify $f.sig $f 2>&1 | grep -E 'Good signature|BAD|No public key|using|Primary key' || true
done
sha256sum $FB $HD
echo "--- fbdev contents"; tar -tJf $FB
echo "--- fbdev .PKGINFO deps"; tar -xJOf $FB .PKGINFO | grep -E '^(pkgver|depend|builddate)'
