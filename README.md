# Nocturne Teardown

**A reverse-engineering study of Remio** — a peer-to-peer remote desktop built on
libwebrtc, a custom FlatBuffers signaling protocol, and a design system called
*Nocturne*.

This repository documents how it works: the wire protocol, the media pipeline,
the data channels, the backend topology, the UI architecture, and the naming
system. It exists so that the engineering can be understood, studied, and
rebuilt — not so that anything can be copied wholesale.

---

## What Remio is

Remote desktop that streams a computer's screen to another device over WebRTC
with hardware encode/decode. Free tier needs no account. Implemented natively
on every platform: Swift/SwiftUI on Apple, Win32 on Windows, GTK4 on Linux,
Kotlin/Compose on Android. **No Electron anywhere.**

The architecture is deliberately thin on the server side:

```
Host ──── wss ────► relay.remio.net (Go)  ◄──── wss ──── Client
  │                    signaling only                    │
  └═══════════ DTLS-SRTP over ICE (direct P2P) ══════════┘
                 TURN fallback, still ciphertext-only
```

The relay verifies FlatBuffers structure and forwards bytes. It has no schema of
the session and cannot decrypt anything.

---

## Three findings that shape everything else

**1. The media layer is stock libwebrtc.**
No custom codec, no custom transport. What is custom is the *tuning*: playout
delay forced to zero, audio/video sync disabled, a patched NACK give-up rule
(`Remio-NackGiveUp/floor_ms:200,rtt_mult:3`), and a 4 MB UDP send buffer.
See [docs/03-MEDIA-PIPELINE.md](docs/03-MEDIA-PIPELINE.md).

**2. Signaling is FlatBuffers, proven experimentally.**
Sending a JSON text frame to `wss://relay.remio.net/ws` returns:

```
malformed FlatBuffers message: runtime error: slice bounds out of range
Failed to decode FlatBuffers message
```

That is a *verifier* failure, not a business-logic error — the relay validates
structure to resist abuse, reads one routing field, and forwards the rest
untouched. 45 message types, 7 capability bits, an ACK layer, optional SDP
deflate, and a session-resume window.

**3. Eleven data channels, decoded from the binary's data section.**

| id | label | ordered | reliable |
|---:|-------|:-------:|:--------:|
| 0 | `input` | – | – |
| 1 | `input-reliable` | ✓ | ✓ |
| 2 | `keyboard` | ✓ | ✓ |
| 3 | `cursor` | – | – |
| 4 | `dock` | ✓ | ✓ |
| 5 | `config` | ✓ | ✓ |
| 6 | `clipboard` | ✓ | ✓ |
| 7 | `gamepad` | ✓ | ✓ |
| 8 | `filetransfer` | ✓ | ✓ |
| 9 | `audio` | – | – (marker; audio rides RTP) |
| 10 | `usb` | ✓ | ✓ |
| 99 | `debug-logs` | ✓ | ✓ |

All pre-negotiated — both sides call `CreateDataChannel` with the same id and
`negotiated = true`. There is no discovery path, which removes the classic race
where one peer sends before the other has opened the channel.

Reproduce: `python3 tools/decode_datachannels.py <path-to-"Remio Host">`

---

## Repository layout

```
docs/         16 documents, ~5 000 lines — the analysis
schema/       signaling.fbs + datachannel.fbs — reconstructed, compile clean
generated/    flatc output for C++ / Go / Kotlin / Swift
tools/        scripts that reproduce each finding
tools/frida/  runtime instrumentation (see caveat below)
data/         harvested tables: enum order, engine constants, UI strings
```

---

## Documents

| # | File | Contents |
|--:|------|----------|
| 00 | [OVERVIEW](docs/00-OVERVIEW.md) | artifact inventory, headline conclusions |
| 01 | [ARCHITECTURE](docs/01-ARCHITECTURE.md) | process model, engine namespaces, three planes |
| 02 | [SIGNALING](docs/02-SIGNALING-PROTOCOL.md) | WebSocket framing, message catalog, capability bits |
| 03 | [MEDIA](docs/03-MEDIA-PIPELINE.md) | capture → encode → transport, the field trials |
| 04 | [DATA CHANNELS](docs/04-DATA-CHANNELS.md) | the 12 channels, message families |
| 05 | [PAIRING](docs/05-PAIRING-AND-TRUST.md) | PIN, QR, Bonjour, USB, account trust, guests |
| 06 | [NATIVE ABI](docs/06-NATIVE-ABI.md) | 422 JNI entry points, `rs_*` C ABI, 268 tunables |
| 07 | [PLATFORMS](docs/07-PLATFORM-NOTES.md) | per-OS detail: screens, helpers, audio driver |
| 08 | [BUILD PLAN](docs/08-CLONE-BUILD-PLAN.md) | if you were to build an equivalent |
| 09 | [CHECKLIST](docs/09-REA-CHECKLIST.md) | what is still unconfirmed, and how to confirm it |
| 10 | [SCHEMA](docs/10-SCHEMA-REFERENCE.md) | 305 FlatBuffer types; decoded Swift structs |
| 11 | [UI / UX](docs/11-UI-UX-DESIGN.md) | Nocturne, information architecture, the 73 verdicts |
| 12 | [BACKEND](docs/12-BACKEND.md) | relayd, Firebase, telemetry, payment, updates |
| 13 | [TAXONOMY](docs/13-FEATURE-TAXONOMY.md) | how the product names things |
| 14 | [EXTRACTION](docs/14-EXTRACTION-STATUS.md) | which artifact yielded what |
| 15 | [PROTOCOL NOTES](docs/15-PROTOCOL-NOTES.md) | what is proven vs. inferred |
| 16 | [EMPIRICAL PROBE](docs/16-EMPIRICAL-PROBE.md) | sending our own frames to the live relay |

---

## The schema

Both `.fbs` files compile with stock `flatc` and round-trip:

```bash
flatc --cpp --go --kotlin --swift -o out schema/signaling.fbs
flatc --cpp --go --kotlin --swift -o out schema/datachannel.fbs
```

A Go round-trip test encodes a `Hello` frame, decodes it, and prints the fields
back — 104 bytes, discriminants and strings intact.

**Caveat, stated plainly:** type *names* and *field names* are recovered from
the binaries; field *order* inside each FlatBuffer table is inferred from
declaration order and has not been confirmed against a captured frame. Treat
table offsets as hypotheses. [docs/15](docs/15-PROTOCOL-NOTES.md) separates
what is proven from what is inferred.

---

## Tools

```bash
# decode the data-channel table straight out of the binary
python3 tools/decode_datachannels.py \
  "mac_host/…/Remio Host.app/Contents/MacOS/Remio Host"

# decode the engine tuning constants by disassembly (no runtime needed)
python3 tools/decode_native_tunables.py libremiostream.so > consts.json

# prove the wire format is FlatBuffers
python3 tools/probe_relay.py

# extract an AppImage without carving at the wrong 'hsqs'
./tools/extract_appimage.sh Remio-Host-Linux-x86_64.AppImage

# split an .icns into its member images
python3 tools/extract_icns.py AppIcon.icns
```

`tools/frida/` contains the runtime-instrumentation scripts. **They do not
currently produce data:** the Android client is wrapped in PairIP, which calls
`System.exit(0)` when it cannot confirm a Play Store licence, and the resulting
spawn timeouts defeat script injection. The constants in
`data/native-constants.json` were decoded *statically* instead, by following
thunks to their `mov w0, #imm` stubs. The Frida route remains viable against a
Play-installed build on a real device.

---

## What was not recovered

| Gap | Why | How to close it |
|---|---|---|
| Exact `MessageType` discriminants | union indices are emitted, not stored as data | capture one frame, read the type byte |
| FlatBuffer field offsets | schema is not embedded in the binary | encode a frame per hypothesis, watch the verifier |
| 133 of 164 `Native` constants | they are runtime ops or load statics, not immediates | Frida on a licensed install, or resolve the statics statically |
| Windows host binary | Inno Setup 6.7 container, unsupported by innoextract | install in a Windows VM |
| iOS `.ipa` | App Store only; `ipatool` needs an Apple ID | sign in and download |

None of these block comprehension of the architecture. All are listed with a
concrete method in [docs/09](docs/09-REA-CHECKLIST.md).

---

## The 73 verdicts

The single best idea in the product, and the one most worth borrowing:

Remio does not have "errors". It has **verdicts** — 73 named failure states,
each with a title, an explanation, and a remediation step. It distinguishes
`lanNotListening` ("Remio Host isn't open on that computer") from
`lanUnreachable` ("this network may keep devices apart") from `lanPairNeeded`
("pair once on this network") from `lanHostChanged` ("it may have been
reinstalled"). It distinguishes six separate reasons a stream has no picture:
permission, screen-recording entitlement, encoder failure, capture failure, no
display, and no desktop.

Getting one of those wrong costs the user twenty minutes of guessing. Getting
them right is what makes software feel like it understands the problem.
See [docs/11](docs/11-UI-UX-DESIGN.md).

---

## Scope and intent

Everything here was derived from publicly distributed binaries and public
documentation, on hardware the author owns. No network service was attacked, no
authentication was bypassed, no licence was circumvented. The relay was probed
with a malformed frame to observe an error string — that is the full extent of
it.

The purpose is comprehension. If you build something from this, build your own.

**Remio** and **Nocturne** are the property of Remio Company Limited. This
repository is an independent study and is not affiliated with or endorsed by
them. See [LICENSE](LICENSE).

---

## Notes on method

The useful techniques, in the order they paid off:

1. **Read the health endpoint.** `relay.remio.net/health` returns Go runtime
   metrics — `goroutine_count`, `panics_recovered`, a `time.Duration`-formatted
   uptime. That identified the language and the load profile in one request.
2. **Send the wrong thing on purpose.** A JSON frame into a FlatBuffers socket
   returns the verifier's own error message, which names the format and the
   failure mode.
3. **Trust data sections over documentation.** The channel table lives in
   `__const` as a plain array of `{pointer, id, flags}` — twelve entries, read
   directly. No guessing.
4. **Follow thunks.** Compiled constant accessors are `b <stub>` where the stub
   is `mov w0, #imm; ret`. A fifty-line script recovers the table.
5. **Read the localisation catalogue.** 4 890 string keys carry the entire
   information architecture: which screen is expensive, which states are
   distinguished, what the product is actually about.
