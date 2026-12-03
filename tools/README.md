# Tools

Each script reproduces one finding. All are dependency-light: Python 3 standard
library, plus `unsquashfs` for the AppImage helper.

## decode_datachannels.py

Reads `remio::stream::kDataChannels` out of a Remio Host binary and prints the
channel table.

```bash
python3 decode_datachannels.py \
  "/path/to/Remio Host.app/Contents/MacOS/Remio Host"
```

```
 id  ordered reliable label
  0  False   False    input
  1  True    True     input-reliable
  2  True    True     keyboard
  3  False   False    cursor
  4  True    True     dock
  5  True    True     config
  6  True    True     clipboard
  7  True    True     gamepad
  8  True    True     filetransfer
  9  False   False    audio
 10  True    True     usb
 99  True    True     debug-logs
```

Layout: 12 entries × 16 bytes at `__const` file offset 44787272.
Each entry is `{ uint64 rebase_pointer, uint32 id, uint32 flags }` where the
pointer's low 36 bits give the virtual address of the label and `flags` packs
`ordered` in byte 0, `reliable` in byte 1.

The offset is build-specific. For another build, find the symbol:

```bash
nm -a "Remio Host" | grep kDataChannels
```

then convert virtual address → file offset with the section table.

## decode_native_tunables.py

Recovers the engine's compile-time constants from `libremiostream.so` without
running the app.

```bash
python3 decode_native_tunables.py libremiostream.so > consts.json
```

Every `Java_com_remio_stream_Native_<name>` is either a thunk (`b <stub>`) or a
function that loads a static. The script follows thunks until it finds
`mov w0, #imm; ret`, maps `adrp`/`add` pairs to file offsets for string
accessors, and reports the rest as unresolved.

Result on the Android 4.0.1 client: 30 constants from 164 accessors. The
remaining 134 are runtime operations (`avgUpdate(J, D)`) or load statics that
need symbol resolution.

Needs `llvm-objdump` (Xcode toolchain or `brew install llvm`).

## probe_relay.py

Demonstrates that the signaling wire format is FlatBuffers by sending JSON and
reading the verifier's complaint.

```bash
python3 probe_relay.py
```

```
handshake: HTTP/1.1 101 Switching Protocols
reply op=2 len=200
payload: …malformed FlatBuffers message: runtime error: slice bounds out of
range [2037654139:16]…Failed to decode FlatBuffers message…
```

Read-only: it opens a socket, sends one frame, prints one reply, closes. No
authentication is attempted, no session is created.

## extract_appimage.sh

Type-2 AppImage payload extraction that does not carve at the wrong `hsqs`.

```bash
./extract_appimage.sh Remio-Host-Linux-x86_64.AppImage
```

`grep 'hsqs'` finds two strings in this file: one inside compiled code at offset
194 183, and the real squashfs superblock at 944 632. Cutting at the first
produces `Can't find a valid SQUASHFS superblock`. The script validates each
candidate by checking that `block_size` is a power of two and `inodes` is
plausible.

## extract_icns.py

Splits an `.icns` into its member images.

```bash
python3 extract_icns.py AppIcon.icns out/
```

## frida/

Runtime instrumentation, currently **non-functional against this build**.

```bash
python3 frida/call_native.py tunables.json      # intended: call every accessor
python3 frida/run_tunables.py tunables.json     # intended: hook on first call
python3 frida/spawn_native.py tunables.json     # intended: spawn + block exit
```

Why they fail: the Android client is wrapped in PairIP. `com.pairip.licensecheck`
calls `System.exit(0)` when it cannot confirm a Play Store licence, and the
resulting process death defeats Frida's spawn handshake —

```
frida.TimedOutError: unexpectedly timed out while waiting for app to launch
```

`call_native.js` already neutralises `System.exit`, but the process exits before
the script is loaded. Against a Play-installed build on a real device this
should work as written. Recorded here because the approach is sound and the next
person should not have to rediscover the failure mode.
