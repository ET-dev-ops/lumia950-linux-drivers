#!/bin/sh
# Build rmi_i2c.ko (RMI4 I2C transport, for the Synaptics touchscreen) against linux-aarch64 7.3.8-2.
set -eu
S=/tmp/lumia-src
B=/tmp/lumia-hdr/usr/lib/modules/7.3.8-2-aarch64-ARCH/build
OUT=/mnt/c/Users/USER/Desktop/LumiaLinux/out

# Host build helpers: the package ships them compiled for aarch64.
cd $B
ls scripts/include
gcc -O2 -I scripts/include -o scripts/basic/fixdep scripts/basic/fixdep.c
gcc -O2 -I scripts/include -o scripts/mod/modpost \
    scripts/mod/modpost.c scripts/mod/file2alias.c scripts/mod/sumversion.c scripts/mod/symsearch.c
file -b scripts/basic/fixdep scripts/mod/modpost | cut -c1-40

cd $S
echo 'obj-m := rmi_i2c.o' > Kbuild
rm -f rmi_i2c.ko *.o
make -C $B M=$S ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- CC=aarch64-linux-gnu-gcc-16 modules 2>&1 | tail -25
ls -l rmi_i2c.ko
cp rmi_i2c.ko $OUT/rmi_i2c.ko
