#!/bin/bash
# Cross-check the kernel.org firmware files against the blob ids on the GitLab linux-firmware mirror.
cd /tmp/lumia-fw || exit 1
file a420_*.fw; ls -l a420_*.fw
for p in 1 2 3; do
    curl -fsSL --max-time 60 -o gl$p.json \
      "https://gitlab.com/api/v4/projects/kernel-firmware%2Flinux-firmware/repository/tree?path=qcom&per_page=100&page=$p" || true
done
for f in a420_pm4.fw a420_pfp.fw; do
    want=$(cat gl*.json | python3 -I -c '
import json, sys, re
name = sys.argv[1]
for chunk in re.findall(r"\[.*?\](?=\[|$)", sys.stdin.read(), re.S):
    for e in json.loads(chunk):
        if e["name"] == name: print(e["id"])' $f)
    have=$(git hash-object $f)
    echo "$f local $have gitlab ${want:-not-listed} $([ "$have" = "$want" ] && echo MATCH || echo DIFFERENT)"
done
