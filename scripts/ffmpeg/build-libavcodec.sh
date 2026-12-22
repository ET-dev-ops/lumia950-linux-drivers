#!/bin/bash
# Builds out/ffmpeg/libavcodec.so.59: FFmpeg 5.1.2's libavcodec with v4l2m2m-drm-prime.patch (zero-copy video for
# mpv), cross-compiled against the Manjaro image so it drops in for the image's own libavcodec.so.59 (ffmpeg
# 2:5.1.2-1). Run in WSL as root after scripts/mount-image.sh (the image read-only at /mnt/mnj).
# Needs /root/lumia-cache/ffmpeg/ffmpeg-5.1.2.tar.xz (+ .asc, and the release key imported into
# /root/lumia-cache/ffmpeg/gnupg); checks its sha256 and its signature (FFmpeg release signing key
# FCF986EA15E6E293A5644F10B4322F04D67658D8) before unpacking.
# Configure flags: the image's own (ffmpeg -version) for everything that ends up in libavcodec (same external
# codec libraries, GPL + version 3), without the parts whose headers are not in the image and that cannot work on
# this phone anyway (AMD AMF, NVIDIA CUDA/NVENC/NVDEC, Vulkan, OpenCL), and without the ones that only other FFmpeg
# libraries use. Compiler flags as Arch Linux ARM builds packages.
set -eu
SRC=/mnt/c/Users/USER/Desktop/LumiaLinux
C=/root/lumia-cache/ffmpeg
T=$C/ffmpeg-5.1.2.tar.xz
SHA=619e706d662c8420859832ddc259cd4d4096a48a2ce1eefd052db9e440eef3dc
KEY=FCF986EA15E6E293A5644F10B4322F04D67658D8
M=/mnt/mnj
B=/root/lumia-build/ffmpeg
OUT=$SRC/out/ffmpeg

[ -f $M/usr/lib/libavcodec.so.59 ] || { echo "image not mounted at $M"; exit 1; }
echo "$SHA  $T" | sha256sum -c - >/dev/null || { echo "ffmpeg-5.1.2.tar.xz: sha256 mismatch"; exit 1; }
GNUPGHOME=$C/gnupg gpg --status-fd 1 --verify $T.asc $T 2>/dev/null | grep -q "VALIDSIG $KEY " ||
    { echo "ffmpeg-5.1.2.tar.xz: signature not valid"; exit 1; }
echo "source: sha256 and signature ok"

rm -rf $B && mkdir -p $B
tar -xJf $T -C $B
cd $B/ffmpeg-5.1.2
tr -d '\r' < $SRC/scripts/ffmpeg/v4l2m2m-drm-prime.patch | patch -p1 --no-backup-if-mismatch
tr -d '\r' < $SRC/scripts/ffmpeg/pkg-config-sysroot.py > $B/pkg-config && chmod 755 $B/pkg-config

export PKG_CONFIG_LIBDIR=$M/usr/lib/pkgconfig:$M/usr/share/pkgconfig PKG_CONFIG_SYSROOT_DIR=$M
CF="-march=armv8-a -O2 -pipe -fno-plt -fexceptions -Wp,-D_FORTIFY_SOURCE=2 -fstack-clash-protection"
CF="$CF -fstack-protector-strong -Wno-error=incompatible-pointer-types -Wno-error=int-conversion"
LF="-Wl,-O1,--sort-common,--as-needed,-z,relro,-z,now"
# Headers, start files and libraries from the image only: with Ubuntu's libc6-dev-arm64-cross installed (pulled in by
# g++-aarch64-linux-gnu for the Mesa build) the cross compiler would take its glibc 2.43 headers and start files ahead
# of the image's glibc 2.35 (and then need e.g. __isoc23_strtol@GLIBC_2.38, which the phone does not have).
CF="$CF -nostdinc -isystem $(aarch64-linux-gnu-gcc -print-file-name=include) -isystem $M/usr/include"
LF="$LF -B$M/usr/lib/ -L$M/usr/lib"
./configure --prefix=/usr \
    --enable-cross-compile --arch=aarch64 --target-os=linux --cross-prefix=aarch64-linux-gnu- \
    --sysroot=$M --pkg-config=$B/pkg-config \
    --disable-debug --disable-static --disable-stripping --enable-shared \
    --enable-gpl --enable-version3 --disable-programs --disable-doc \
    --enable-libdav1d --enable-libdrm --enable-libgsm --enable-libmp3lame \
    --enable-libopencore-amrnb --enable-libopencore-amrwb --enable-libopenjpeg --enable-libopus \
    --enable-librsvg --enable-libspeex --enable-libtheora --enable-libvorbis --enable-libvpx \
    --enable-libwebp --enable-libx264 --enable-libx265 --enable-libxvid \
    --disable-amf --disable-cuda-llvm --disable-ffnvcodec --disable-nvdec --disable-nvenc \
    --disable-vulkan --disable-opencl \
    --extra-cflags="$CF" --extra-ldflags="$LF" > $B/configure.log 2>&1 ||
    { echo "configure failed:"; tail -25 $B/configure.log; tail -40 ffbuild/config.log; exit 1; }
grep -E '^(CONFIG_V4L2_M2M|CONFIG_LIBDRM|CONFIG_VAAPI|CONFIG_H264_V4L2M2M_DECODER|CONFIG_LIBDAV1D)=' ffbuild/config.mak
make -j$(nproc) libavcodec/libavcodec.so.59 > $B/make.log 2>&1 ||
    { echo "make failed:"; grep -E 'error|Error' $B/make.log | head -30; exit 1; }
echo "make: $(grep -c 'warning:' $B/make.log) warnings; in the patched files: $(grep -E 'v4l2_(buffers|context|m2m|m2m_dec)\.[ch].*warning:' $B/make.log | wc -l)"
grep -E 'v4l2_(buffers|context|m2m|m2m_dec)\.[ch].*warning:' $B/make.log | head -10 || true

mkdir -p $OUT
aarch64-linux-gnu-strip --strip-unneeded -o $OUT/libavcodec.so.59 libavcodec/libavcodec.so.59
cp $SRC/scripts/ffmpeg/v4l2m2m-drm-prime.patch $OUT/
L=$OUT/libavcodec.so.59
I=$M/usr/lib/libavcodec.so.59
echo "== built: $(stat -c %s $L) bytes (image's: $(stat -c %s $(readlink -f $I))), sha256 $(sha256sum $L | cut -c1-16)"
echo "== soname: $(aarch64-linux-gnu-readelf -dW $L | sed -n 's/.*SONAME.*\[\(.*\)\]/\1/p')"
ned() { aarch64-linux-gnu-readelf -dW $1 | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p' | sort; }
echo "== NEEDED only in ours: $(comm -13 <(ned $I) <(ned $L) | tr '\n' ' ')"
echo "== NEEDED only in the image's: $(comm -23 <(ned $I) <(ned $L) | tr '\n' ' ')"
sym() { aarch64-linux-gnu-nm -D --defined-only --with-symbol-versions $1 | awk '{print $3}' | sort; }
echo "== exported symbols: ours $(sym $L | wc -l), image's $(sym $I | wc -l); only in ours: $(comm -13 <(sym $I) <(sym $L) | tr '\n' ' ')"
echo "== only in the image's: $(comm -23 <(sym $I) <(sym $L) | tr '\n' ' ')"
echo "== newest glibc symbol version used: $(aarch64-linux-gnu-objdump -T $L | grep -o 'GLIBC_[0-9.]*' | sort -uV | tail -1) (image glibc 2.35)"
echo "== patch strings: $(strings $L | grep -c 'DRM PRIME (dma-buf, no copy)') / $(strings $L | grep -c 'VIDIOC_EXPBUF buffer')"
(cd $OUT && sha256sum libavcodec.so.59 v4l2m2m-drm-prime.patch > SHA256SUMS)
