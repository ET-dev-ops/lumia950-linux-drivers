#!/bin/bash
# Builds out/mesa/msm_dri.so: Mesa 22.3.5's DRI driver with only the gallium freedreno driver (the Adreno 418) and
# freedreno-end-query-no-period.patch, cross-compiled against the Manjaro image (mesa 22.3.5-0.2) so it can stand in
# for the image's msm_dri.so (one of the 43 hard links to its megadriver). Run in WSL as root after
# scripts/mount-image.sh (the image read-only at /mnt/mnj).
# Needs /root/lumia-cache/mesa/mesa-22.3.5.tar.xz (archive.mesa3d.org/older-versions/22.x/); checks its sha256 against
# the one in Mesa's 22.3.5 release notes before unpacking. Build tools (WSL): meson, ninja, bison, flex, python3-mako,
# pkg-config, aarch64-linux-gnu-gcc/g++.
# Options: what the DRI driver needs for X11 (GLX and EGL through the image's own loaders, GBM for Xorg's glamor),
# shared glapi, GLES 1/2, driconf (expat, found automatically in 22.3), zlib, zstd; without LLVM (freedreno compiles its shaders with
# its own ir3 compiler; LLVM only serves llvmpipe and the AMD drivers), Vulkan, video APIs and the other drivers.
# Compiler flags as Arch Linux ARM builds packages; asserts off (b_ndebug), as in the distro build.
# Headers and libraries come from the image: Ubuntu's cross g++ pulls in its own aarch64 glibc (libc6-dev-arm64-cross,
# 2.43), whose headers and start files the cross compiler would use before the image's (glibc 2.35), so the build
# turns off the standard include directories (-nostdinc) and names them in order: libstdc++'s (C++ only: the image
# has no C++ headers), gcc's own, then the image's /usr/include; start files and libraries from the image first (-B,
# -L). The checks below make sure no symbol version newer than the image's is needed.
set -eu
SRC=/mnt/c/Users/USER/Desktop/LumiaLinux
C=/root/lumia-cache/mesa
T=$C/mesa-22.3.5.tar.xz
SHA=3eed2ecae2bc674494566faab9fcc9beb21cd804c7ba2b59a1694f3d7236e6a9
M=/mnt/mnj
B=${MESA_BUILD:-/root/lumia-build/mesa}	# MESA_BUILD, MESA_OUT: a second build elsewhere, to compare
OUT=${MESA_OUT:-$SRC/out/mesa}
X=aarch64-linux-gnu
# Mesa's code generators are Python; with a random hash seed they write some tables in a different order each run
# (two builds of 2026-12-22 differed). A fixed seed makes the build repeatable.
export PYTHONHASHSEED=0

[ -f $M/usr/lib/dri/msm_dri.so ] || { echo "image not mounted at $M"; exit 1; }
echo "$SHA  $T" | sha256sum -c - >/dev/null || { echo "mesa-22.3.5.tar.xz: sha256 mismatch"; exit 1; }
echo "source: sha256 ok"

rm -rf $B && mkdir -p $B/lib
tar -xJf $T -C $B
cd $B/mesa-22.3.5
tr -d '\r' < $SRC/scripts/mesa/freedreno-end-query-no-period.patch | patch -p1 --no-backup-if-mismatch

# the image has libstdc++.so.6 but no libstdc++.so link: give the linker one (outside the read-only image)
ln -s $M/usr/lib/libstdc++.so.6 $B/lib/libstdc++.so
GXX=$(ls -d /usr/$X/include/c++/* | sort -V | tail -n 1)
GCCI=$($X-gcc -print-file-name=include)
CF="'-march=armv8-a', '-O2', '-pipe', '-fno-plt', '-fexceptions', '-Wp,-D_FORTIFY_SOURCE=2', '-fstack-clash-protection', '-fstack-protector-strong', '--sysroot=$M', '-nostdinc'"
# meson drops -isystem entries that are (or resolve to) the compiler's own default directories, so copies go in
mkdir -p $B/inc && cp -r $GCCI $B/inc/gcc && cp -r $GXX $B/inc/cxx
CI="'-isystem$B/inc/gcc', '-isystem$M/usr/include'"
CXXI="'-isystem$B/inc/cxx', '-isystem$B/inc/cxx/$X', '-isystem$B/inc/cxx/backward', $CI"
# pkg-config would add -I$M/usr/include ahead of all that (searched before -isystem): it is a system directory here
export PKG_CONFIG_SYSTEM_INCLUDE_PATH=$M/usr/include PKG_CONFIG_SYSTEM_LIBRARY_PATH=$M/usr/lib
LF="'--sysroot=$M', '-B$M/usr/lib/', '-L$B/lib', '-L$M/usr/lib', '-Wl,-O1,--sort-common,--as-needed,-z,relro,-z,now'"
cat > $B/cross.ini <<INI
[binaries]
c = '$X-gcc'
cpp = '$X-g++'
ar = '$X-ar'
strip = '$X-strip'
pkg-config = 'pkg-config'

[properties]
sys_root = '$M'
pkg_config_libdir = ['$M/usr/lib/pkgconfig', '$M/usr/share/pkgconfig']

[built-in options]
c_args = [$CF, $CI]
cpp_args = [$CF, $CXXI]
c_link_args = [$LF]
cpp_link_args = [$LF]

[host_machine]
system = 'linux'
cpu_family = 'aarch64'
cpu = 'armv8-a'
endian = 'little'
INI

meson setup $B/build --cross-file $B/cross.ini --buildtype=plain -Db_ndebug=true -Dprefix=/usr -Dsysconfdir=/etc \
    -Dplatforms=x11 -Dgallium-drivers=freedreno -Dvulkan-drivers= -Dfreedreno-kgsl=false \
    -Dglx=dri -Degl=enabled -Dgbm=enabled -Dglvnd=true -Dshared-glapi=enabled -Dgles1=enabled -Dgles2=enabled \
    -Dllvm=disabled -Dzstd=enabled -Dlibunwind=disabled -Dgallium-rusticl=false \
    -Dlmsensors=disabled -Dvalgrind=disabled -Dosmesa=false -Dgallium-va=disabled -Dgallium-vdpau=disabled \
    -Dgallium-xa=disabled -Dgallium-nine=false -Dgallium-opencl=disabled -Dgallium-omx=disabled \
    -Dmicrosoft-clc=disabled -Dintel-clc=disabled -Dbuild-tests=false > $B/meson.log 2>&1 ||
    { tail -n 30 $B/meson.log; exit 1; }
grep -E '^ +(Gallium drivers|Vulkan drivers|Platforms|OpenGL|GBM|EGL|LLVM|GLX)' -A1 $B/meson.log | head -n 20 || true
ninja -C $B/build src/gallium/targets/dri/libgallium_dri.so > $B/ninja.log 2>&1 || { tail -n 40 $B/ninja.log; exit 1; }
echo "ninja: $(grep -c 'warning:' $B/ninja.log) warnings; in the patched file: $(grep 'freedreno_query_hw.c.*warning:' $B/ninja.log | wc -l)"

mkdir -p $OUT
L=$OUT/msm_dri.so
$X-strip --strip-unneeded -o $L $B/build/src/gallium/targets/dri/libgallium_dri.so
chmod 755 $L
I=$M/usr/lib/dri/msm_dri.so
echo "== built: $(stat -c %s $L) bytes (image's megadriver: $(stat -c %s $I)), sha256 $(sha256sum $L | cut -c1-16)"
echo "== soname: $($X-readelf -d $L | sed -n 's/.*SONAME.*\[\(.*\)\]/\1/p')"
ours=$($X-readelf -d $L | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p' | sort); theirs=$($X-readelf -d $I | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p' | sort)
echo "== NEEDED: $(echo $ours)"
echo "== NEEDED only in ours (must be empty): $(comm -23 <(echo "$ours") <(echo "$theirs") | tr '\n' ' ')"
for l in $ours; do [ -e $M/usr/lib/$l ] || echo "   MISSING in the image: $l"; done
echo "== DRI entry points: $($X-objdump -T $L | grep -o '__driDriverGetExtensions_[a-z_0-9]*' | sort | tr '\n' ' ')"
nv() { $X-objdump -T $1 | grep -o "$2_[0-9.]*" | sort -uV | tail -n 1; }
echo "== newest versions used: $(nv $L GLIBC) (image glibc $(nv $M/usr/lib/libc.so.6 GLIBC)), $(nv $L GLIBCXX) (image libstdc++ $(nv $M/usr/lib/libstdc++.so.6 GLIBCXX)), $(nv $L CXXABI) (image $(nv $M/usr/lib/libstdc++.so.6 CXXABI)), $(nv $L GCC) (image libgcc_s $(nv $M/usr/lib/libgcc_s.so.1 GCC))"
# every versioned symbol the driver needs must be defined (not just referenced) by the image's library of that name
P=$($X-objdump -T $M/usr/lib/libc.so.6 $M/usr/lib/libm.so.6 $M/usr/lib/ld-linux-aarch64.so.1 $M/usr/lib/libstdc++.so.6 $M/usr/lib/libgcc_s.so.1 |
    awk 'NF >= 6 && $0 !~ /\*UND\*/ {print $(NF-1), $NF}' | sort -u)
n=0
while read -r v sym; do
    echo "$P" | grep -q -x -F "$v $sym" || { [ $n -lt 10 ] && echo "   not in the image: $sym@$v"; n=$((n + 1)); }
done < <($X-objdump -T $L | grep '\*UND\*' | grep -E '(GLIBC|GLIBCXX|CXXABI|GCC)_[0-9]' | awk '{print $(NF-1), $NF}' | sed 's/^(\(.*\))$/\1/; s/^(//; s/)//' | sort -u)
echo "== versioned symbols the image does not define: $n (must be 0)"
echo "== patch in: $(grep -c 'hq->period && (ctx->active_queries' $B/mesa-22.3.5/src/gallium/drivers/freedreno/freedreno_query_hw.c) / version string: $(grep -a -c 'Mesa 22.3.5' $L)"
cp $SRC/scripts/mesa/freedreno-end-query-no-period.patch $OUT/
(cd $OUT && sha256sum msm_dri.so freedreno-end-query-no-period.patch > SHA256SUMS)
