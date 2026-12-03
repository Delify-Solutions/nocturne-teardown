#!/usr/bin/env python3
"""
Decode com.remio.stream.Native tuning accessors from libremiostream.so.

Every Native.<name>() is a thunk (`b <stub>`) or a load sequence:

  * `mov w0, #imm ; ret`            -> integer / double-bit-pattern constant
  * `adrp x0, page ; add x0, x0, …` -> pointer to a static string in .rodata

This recovers the engine's whole compile-time tuning table without running
the app (which PairIP's licence gate makes hard).

Usage:
    decode_native_tunables.py libremiostream.so > tunables.json
"""
import json, re, struct, subprocess, sys, os

OBJDUMP_CANDIDATES = [
    "/Applications/Xcode-26.6.0.app/Contents/Developer/Toolchains/XcodeDefault.xctoolchain/usr/bin/llvm-objdump",
    "/opt/homebrew/opt/llvm/bin/llvm-objdump",
]
SYM = re.compile(r"^([0-9a-f]+) <Java_com_remio_stream_Native_([A-Za-z0-9_]+)>:$")
INSN = re.compile(r"^\s*([0-9a-f]+):\s+(\S+)\s*(.*)$")


def objdump_bin():
    for c in OBJDUMP_CANDIDATES:
        if os.path.exists(c):
            return c
    return "llvm-objdump"


def parse(path):
    asm = subprocess.run([objdump_bin(), "-d", "--no-show-raw-insn", path],
                         capture_output=True, text=True, check=True).stdout
    funcs, every = {}, {}
    cur = None
    for line in asm.splitlines():
        m = SYM.match(line)
        if m:
            cur = m.group(2)
            funcs[cur] = []
            continue
        mi = INSN.match(line)
        if not mi:
            continue
        addr, op, rest = mi.groups()
        entry = (op, rest.strip())
        every[int(addr, 16)] = entry
        if cur is not None and funcs.get(cur) is not None and len(funcs[cur]) < 40:
            funcs[cur].append(int(addr, 16))
        elif cur is not None:
            cur = None
    return funcs, every


def resolve_imm(every, addr, depth=0):
    """Follow branches until a mov-immediate is found."""
    if depth > 8 or addr not in every:
        return None
    op, rest = every[addr]
    if op == "b":
        m = re.match(r"0x([0-9a-f]+)", rest)
        return resolve_imm(every, int(m.group(1), 16), depth + 1) if m else None
    if op in ("mov", "movz", "movn"):
        m = re.match(r"(w|x)0,\s*#(0x[0-9a-f]+|-?\d+)", rest)
        if m:
            v = int(m.group(2), 0)
            if op == "movn":
                v = ~v & 0xFFFFFFFF
            return v
    return None


def resolve_ptr(every, addrs, idx):
    """Detect `adrp xN, page` + `add xN, xN, #off` and return the target vaddr."""
    page = None
    for a in addrs[idx:idx + 4]:
        op, rest = every.get(a, ("", ""))
        if op == "adrp":
            m = re.match(r"x0,\s*0x([0-9a-f]+)", rest)
            if m:
                page = int(m.group(1), 16)
            continue
        if op in ("add",) and page is not None:
            m = re.match(r"x0,\s*x0,\s*#(0x[0-9a-f]+|\d+)", rest)
            if m:
                return page + int(m.group(1), 0)
    return None


def vaddr_to_off(path, vaddr):
    """Map a virtual address to a file offset using the ELF program headers."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x7fELF":
        return None
    is64 = data[4] == 2
    if not is64:
        return None
    e_phoff, = struct.unpack_from("<Q", data, 0x20)
    e_phentsize, e_phnum = struct.unpack_from("<HH", data, 0x36)
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type, = struct.unpack_from("<I", data, off)
        if p_type != 1:          # PT_LOAD
            continue
        p_offset, p_vaddr, _, p_filesz = struct.unpack_from("<QQQQ", data, off + 8)
        if p_vaddr <= vaddr < p_vaddr + p_filesz:
            return p_offset + (vaddr - p_vaddr)
    return None


def read_cstr(path, file_off, limit=4096):
    with open(path, "rb") as f:
        f.seek(file_off)
        buf = f.read(limit)
    return buf.split(b"\x00")[0].decode("utf-8", "replace")


def main(path):
    funcs, every = parse(path)
    constants, strings, unresolved = {}, {}, []

    for name, addrs in sorted(funcs.items()):
        if not addrs:
            continue
        # thunk?
        op, rest = every.get(addrs[0], ("", ""))
        value = None
        if op == "b":
            m = re.match(r"0x([0-9a-f]+)", rest)
            if m:
                value = resolve_imm(every, int(m.group(1), 16))
        if value is None:
            value = resolve_imm(every, addrs[0])
        if value is not None:
            constants[name] = value
            continue
        ptr = resolve_ptr(every, addrs, 0)
        if ptr is not None:
            off = vaddr_to_off(path, ptr)
            if off is not None:
                s = read_cstr(path, off)
                if s and all(32 <= ord(c) < 127 or c in "\r\n\t" for c in s):
                    strings[name] = s
                    continue
        unresolved.append(name)

    json.dump({"constants": constants, "strings": strings,
               "unresolved": unresolved}, sys.stdout, indent=1, sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "libremiostream.so")
