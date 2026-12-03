#!/usr/bin/env python3
"""Probe relay.remio.net — confirms the signaling framing empirically.

Sends a text frame (wrong) and prints the FlatBuffers verifier error the server returns.
This is the cheapest possible evidence that the wire format is FlatBuffers, not JSON.
"""
import socket, ssl, base64, os, struct

HOST, PORT, PATH = "relay.remio.net", 443, "/ws"

def connect():
    key = base64.b64encode(os.urandom(16)).decode()
    req = (f"GET {PATH} HTTP/1.1\r\nHost: {HOST}\r\nUpgrade: websocket\r\n"
           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
           f"Sec-WebSocket-Version: 13\r\n\r\n")
    ctx = ssl.create_default_context()
    s = ctx.wrap_socket(socket.create_connection((HOST, PORT), timeout=12),
                        server_hostname=HOST)
    s.sendall(req.encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        buf += s.recv(4096)
    status, rest = buf.split(b"\r\n\r\n", 1)
    print("handshake:", status.split(b"\r\n")[0].decode())
    return s, rest

def send(s, payload, opcode=0x2):
    mask = os.urandom(4)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
    hdr = bytes([0x80 | opcode])
    n = len(payload)
    if n < 126:      hdr += bytes([0x80 | n])
    elif n < 65536:  hdr += bytes([0x80 | 126]) + struct.pack(">H", n)
    else:            hdr += bytes([0x80 | 127]) + struct.pack(">Q", n)
    s.sendall(hdr + mask + masked)

def recv(s, pre=b"", timeout=8):
    s.settimeout(timeout); data = pre
    def need(n):
        nonlocal data
        while len(data) < n:
            c = s.recv(65536)
            if not c: raise EOFError
            data += c
    need(2); b1, b2 = data[0], data[1]; ln = b2 & 0x7F; off = 2
    if ln == 126:   need(4);  ln = struct.unpack(">H", data[2:4])[0];  off = 4
    elif ln == 127: need(10); ln = struct.unpack(">Q", data[2:10])[0]; off = 10
    need(off + ln)
    return b1 & 0x0F, data[off:off+ln], data[off+ln:]

def main():
    s, rest = connect()
    send(s, b'{"type":"Hello"}')          # deliberately wrong: JSON, not FlatBuffers
    op, payload, _ = recv(s, rest)
    print(f"reply op={op} len={len(payload)}")
    text = ''.join(chr(c) if 32 <= c < 127 else '.' for c in payload)
    print("payload:", text)

if __name__ == "__main__":
    main()
