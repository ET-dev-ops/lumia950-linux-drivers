#!/bin/sh
# Fetch the Adreno 4xx microcode (a420_pm4.fw, a420_pfp.fw) from linux-firmware on kernel.org.
set -eu
O=/tmp/lumia-fw; rm -rf $O; mkdir -p $O; cd $O
for f in a420_pm4.fw a420_pfp.fw; do
    curl -fsSL --max-time 120 -o $f "https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git/plain/qcom/$f"
done
# Check each file against the git blob id kernel.org lists for it in the tree.
curl -fsSL --max-time 120 -o tree.html "https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git/tree/qcom"
for f in a420_pm4.fw a420_pfp.fw; do
    blob=$(git hash-object $f)
    if grep -q "$blob" tree.html; then echo "$f $(stat -c %s $f) bytes, git blob $blob listed by kernel.org"
    else echo "$f: blob $blob NOT found in kernel.org tree page"; fi
done
grep -o 'id=[0-9a-f]\{40\}' tree.html | head -1
