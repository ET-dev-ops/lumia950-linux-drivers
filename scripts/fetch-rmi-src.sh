#!/bin/sh
# Fetch the RMI4 I2C transport driver sources matching the kernel (v7.3.8) from kernel.org stable.
set -eu
S=/tmp/lumia-src
rm -rf $S && mkdir -p $S && cd $S
B="https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/plain/drivers/input/rmi4"
for f in rmi_i2c.c rmi_driver.h; do
    curl -fsSL --max-time 120 -o $f "$B/$f?h=v7.3.8"
done
ls -l
grep -n -E 'of_device_id|compatible|MODULE_LICENSE|MODULE_DESCRIPTION|rmi_register_transport_device|^#include' rmi_i2c.c
grep -n -E '^#include' rmi_driver.h
