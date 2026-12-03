# Generated

`flatc` output for C++, Go, Kotlin and Swift, produced from `../schema`.

```bash
flatc --cpp --go --kotlin --swift -o . ../schema/signaling.fbs
flatc --cpp --go --kotlin --swift -o . ../schema/datachannel.fbs
```

| File | Language | Size |
|---|---|---|
| `signaling_generated.h` | C++ | 218 KB |
| `signaling_generated.swift` | Swift | 180 KB |
| `datachannel_generated.h` | C++ | 450 KB |
| `datachannel_generated.swift` | Swift | 421 KB |
| `Remio/Signaling/*.go` | Go | 75 files |
| `Remio/Signaling/*.kt` | Kotlin | per-type files |
| `Remio/DataChannel/**` | Go / Kotlin | per-type files |

Go verification:

```bash
mkdir -p /tmp/t/Signaling && cp Remio/Signaling/*.go /tmp/t/Signaling/
cd /tmp/t && go mod init t && go get github.com/google/flatbuffers/go && go build ./...
```

The round-trip test used during reconstruction encodes a `SignalingMessage`
wrapping a `HelloMessage`, then decodes it:

```
encoded 104 bytes
msgId=m-1 type=24
deviceId=probe-device version=4 app=4.0.1
```

`type=24` is the discriminant hypothesis for `HelloMessage`. It matches the
recovered union order. It is not yet confirmed against a real Remio frame.

## Generated code is committed

Checked in deliberately: these files are the deliverable. Anyone wanting to
write a relay, a client, or a frame analyser should not have to install `flatc`
first.
