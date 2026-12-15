#!/bin/sh
# Read-only: does xf86-video-fbdev 0.5.0 support RandR rotation? (source from freedesktop gitlab)
set -eu
S=/tmp/lumia-src3; rm -rf $S && mkdir -p $S && cd $S
curl -fsSL --max-time 120 -o fbdev.c "https://gitlab.freedesktop.org/xorg/driver/xf86-video-fbdev/-/raw/xf86-video-fbdev-0.5.0/src/fbdev.c"
grep -n -E 'RR_|Rotat|rotate' fbdev.c | head -60
