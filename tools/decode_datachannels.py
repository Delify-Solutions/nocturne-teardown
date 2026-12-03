#!/usr/bin/env python3
"""Decode remio::stream::kDataChannels from a Remio Host binary.

Layout discovered by RE: 12 entries, 16 bytes each, at __const.
  [0:8]  rebase pointer (low 36 bits = target vaddr; __TEXT vmaddr 0x100000000)
  [8:12] channel id (uint32)
  [12:16] flags: byte0 = ordered, byte1 = reliable
"""
import struct, sys

TEXT_VMADDR = 0x100000000
KDC_FILE_OFFSET = 44787272      # macOS Host 4.0.1 (aarch64)
ENTRY_SIZE = 16
ENTRY_COUNT = 12

def main(path):
    d = open(path, 'rb').read()
    print(f"{'id':>3}  {'ordered':<7} {'reliable':<8} label")
    for i in range(ENTRY_COUNT):
        e = d[KDC_FILE_OFFSET + i*ENTRY_SIZE : KDC_FILE_OFFSET + (i+1)*ENTRY_SIZE]
        if len(e) < ENTRY_SIZE:
            break
        raw = struct.unpack("<Q", e[0:8])[0]
        target = raw & 0xFFFFFFFFF
        cid = struct.unpack("<I", e[8:12])[0]
        flags = struct.unpack("<I", e[12:16])[0]
        label = d[target:target+32].split(b'\0')[0].decode('utf-8', 'replace')
        print(f"{cid:3d}  {bool(flags & 0xFF)!s:<7} {bool(flags & 0xFF00)!s:<8} {label}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "Remio Host")
