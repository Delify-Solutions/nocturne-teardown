#!/bin/bash
# Extract an AppImage type-2 payload reliably.
# The naive `find 'hsqs'` hits random bytes inside code; validate the squashfs
# superblock by checking block_size is a power of two.
set -euo pipefail
img="$1"
python3 - "$img" <<'PY'
import struct, sys
d = open(sys.argv[1], 'rb').read()
i = 0
while True:
    j = d.find(b'hsqs', i)
    if j < 0 or j + 96 > len(d):
        raise SystemExit("no valid squashfs superblock")
    inodes, _, bs = struct.unpack("<III", d[j+4:j+16])
    if 4096 <= bs <= 1048576 and (bs & (bs - 1)) == 0 and 0 < inodes < 1_000_000:
        open('payload.sqfs', 'wb').write(d[j:])
        print(f"superblock @ {j}  inodes={inodes} blocksize={bs}")
        break
    i = j + 4
PY
unsquashfs -d squashfs-root payload.sqfs
