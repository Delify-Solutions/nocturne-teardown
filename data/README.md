# Data

Harvested tables. All are outputs from the scripts in `../tools` or direct reads
of the artifacts.

| File | Contents | How |
|---|---|---|
| `native-constants.json` | 30 engine tuning constants with provenance | `tools/decode_native_tunables.py` |
| `signaling-enum-order.json` | 45 union members in declaration order | read from the macOS Host name pool |
| `proto_consts.txt` | Android Host's own wire protocol opcodes | `com.remio.host.server.Protocol` constants |
| `jni_api.txt` | 422 JNI entry points grouped by class | `nm -D` on `libremiostream.so` |
| `tunables.txt` | 268 tunable names from `com.remio.stream.Native` | `dexdump` on the client |
| `remio_types.txt` | 59 RTTI class names from the engine | `strings` + `c++filt` |
| `en-mac-full.json` | 4 890 macOS UI strings | `Localizable.strings` → plist → JSON |
| `en-android-full.json` | 1 943 Android UI strings | `aapt2 dump resources` |
| `llms-full.txt` | Remio's own technical reference (public) | `https://remio.net/llms-full.txt` |
| `security-whitepaper.txt` | Remio's security whitepaper (public) | `https://remio.net/security-whitepaper` |

## On the UI string dumps

These are the single most informative artifact in the repository. Key structure
is `<surface>.<area>.<kind>.<detail>`, so counting keys by prefix reveals the
product's actual priorities:

```
client.stream        797   the session screen
host.mac             368
client.connection    229   error handling, invested in as a feature
client.gamepad       212
```

`client.connection.verdict.*` at 73 keys is a taxonomy of named failure states,
not error codes.

## On the tuning constants

Values are decoded from `mov w0, #imm` immediates, so they are exact. What they
*mean* is inferred from the accessor name. Two are flagged as suspicious in
`docs/15` because the numbers look composite rather than chosen.

## Not redistributed

Binaries are not in this repository. Every file here is either text derived from
them, or a public document.
