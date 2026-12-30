#!/bin/bash
# 给测试版签名（临时）
set -euo pipefail; cd "$(dirname "$0")/t"
for f in *.plist; do n="${f%.plist}"; plutil -convert binary1 -o "/tmp/$n.shortcut" "$f"; shortcuts sign --mode anyone --input "/tmp/$n.shortcut" --output "$n.shortcut"; rm "/tmp/$n.shortcut"; done; ls -la
