#!/usr/bin/env python3
"""Split an .icns into its member images."""
import struct, sys, os

def main(path, outdir="icns_out"):
    d = open(path, 'rb').read()
    os.makedirs(outdir, exist_ok=True)
    i = 8
    while i < len(d) - 8:
        typ = d[i:i+4].decode('latin1', 'replace')
        size = struct.unpack(">I", d[i+4:i+8])[0]
        if size < 8:
            break
        payload = d[i+8:i+size]
        ext = 'png' if payload[:4] == b'\x89PNG' else ('jpg' if payload[:2] == b'\xff\xd8' else 'bin')
        open(os.path.join(outdir, f"{typ}.{ext}"), 'wb').write(payload)
        print(f"{typ} {size:>7} {ext}")
        i += size

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "icns_out")
