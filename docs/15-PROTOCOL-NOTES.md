# 15 — Protocol Notes: Proven vs. Inferred

Everything in this repository is one of three things. This file says which.

- **PROVEN** — you can point at an artifact: a file offset, a symbol, a string,
  an HTTP response, a compiling program.
- **INFERRED** — reasoning from proven facts. Could be wrong.
- **OPEN** — not known, with a stated method to settle it.

---

## PROVEN

| Claim | Evidence |
|---|---|
| Signaling transport is a WebSocket at `wss://relay.remio.net/ws:443` | `remio-client-defaults.json`: `"host": "relay.remio.net", "port": 443, "path": "/ws"`; live 101 handshake |
| Signaling frames are FlatBuffers, not JSON | sending JSON returns `malformed FlatBuffers message: runtime error: slice bounds out of range` |
| The relay is written in Go | `/health` exposes `goroutine_count`, `panics_recovered`, `uptime: "94h59m18.810550482s"` (`time.Duration` formatting) |
| The relay holds ~35 KB per connection | `/health`: 3 375 connections, 119.7 MB RSS |
| There are 12 data channels with fixed ids | decoded from `remio::stream::kDataChannels`, `__const` at file offset 44787272 |
| Channels are pre-negotiated | binary log literal: `OnDataChannel (unexpected, all channels are pre-negotiated)` |
| Media is libwebrtc | `webrtc::` symbols throughout; field-trial strings; `PeerConnectionFactory` RTTI |
| The NACK policy is patched | field trial `Remio-NackGiveUp/floor_ms:200,rtt_mult:3` — the `Remio-` prefix is theirs |
| Playout delay is forced to zero | field trial `WebRTC-ForcePlayoutDelay/min_ms:0,max_ms:0` |
| Audio uses 10 ms Opus frames | `Native.sdpDefaultOpusFrameMs()` returns 10 (disassembly: `mov w0, #0xa; ret`) |
| Multi-channel Opus 5.1 / 7.1 exists | `remio::stream::audio::kMultiOpus51` / `kMultiOpus71` symbols |
| Capture is ScreenCaptureKit on macOS | `SCStream` ×25, `SCShareableContent` ×19 in the Host binary |
| Capture is DXGI Desktop Duplication on Windows | stated in the public spec, consistent with the native Win32 build |
| Capture is PipeWire + KMS dma-buf on Linux | `remio-kms-helper.service`, `PrivateNetwork=yes`, `DeviceAllow=char-drm rw` |
| The macOS Host has a root helper daemon | `LaunchDaemons/com.remio.server.helper.plist`, Mach service `com.remio.server.helper` |
| The helper gates callers by code signature | `LIDLESS_CALLER_REQUIREMENT = identifier "com.remio.server" and … certificate leaf[subject.OU] = "7LK5U3KGAC"` |
| System audio is captured through a HAL plugin | `Contents/Library/Audio/RemioAudio.driver` installed to `/Library/Audio/Plug-Ins/HAL/` |
| Pairing PIN rotates every 5 minutes | public spec + `host.window.hint.oneCodeOneDevice`: "Each code pairs one device and changes every 5 minutes." |
| Android Host pairing uses SPAKE2 | `libspake2.so` → `io.github.muntashirakon.crypto.spake2.Spake2Context` |
| The Android client is wrapped in PairIP | `com.pairip.licensecheck.LicenseActivity`; logcat: `System.exit called, status: 0` |
| Android Host runs through ADB | dex string: `app_process / com.remio.host.server.Server mode=mirror` |
| The Android Host has its own non-WebRTC protocol | `com.remio.host.server.Protocol`: `MAGIC`, `VERSION 6`, `PACKET_VIDEO 1`, `CONTROL_*` opcodes |
| The UI string catalogue is 4 890 keys | `en.lproj/Localizable.strings` converted to plist |
| The design system is named Nocturne | `Nocturne*` component symbols; `nocturne.css` served by the marketing site |
| The website CSS is the same system as the app | `nocturne.css` header: "Source of truth: DESIGN-SYSTEM.md" |
| There are 73 named failure verdicts | key count under `client.connection.verdict.*` |
| Auth is Firebase + Google/Apple OAuth | `GoogleService-Info.plist`, project `remio-ad0b1`, AppAuth classes |
| Device list syncs through Firestore | 456 occurrences of `devices` in the client binary; JNI `rosterJson`, `trustViaAccount` |
| Updates use Sparkle with EdDSA | `SUFeedURL`, `SUPublicEDKey` in the Host Info.plist |
| macOS Host requires Apple silicon and macOS 15 | `LSMinimumSystemVersion 15.0`, `hardwareRequirements arm64` in the appcast |
| relayd's rate limits | security whitepaper: 10 WS connects/min/IP, 100 msgs/sec/conn, 5 rooms/min/device |
| The macOS builds use the hardened runtime | `codesign -dv` reports `flags=0x10000(runtime)` |
| The hardened runtime blocks debugger attach in practice | `frida.get_local_device().attach(pid)` on both the running Host and Client returns `PermissionDeniedError: unable to access process` from the same user account that owns the process |

## INFERRED

| Claim | Basis | Confidence |
|---|---|---|
| `MessageType` discriminants follow union declaration order | FlatBuffers emits union indices in `.fbs` order; the name pool preserves declaration order | medium — one captured frame settles it |
| `Hello = 24` | 45 union members starting at NONE=1; Hello is 24th in the recovered order | medium |
| FlatBuffer table field offsets | field names recovered, order assumed from declaration | low — verify per table |
| `ProtocolCaps` bits live at indices 12–18 of `configDefaults(int)[D]` | the constant names and their index values are proven; that these indices are read as booleans is inferred from the `double[]` return type | medium |
| TURN credentials use coturn's REST scheme | `TurnServer{url, username, credential}` triple, `turnCredentialsStale()` implies TTL | medium |
| Presence and slot entries are relay-signed | `signature`, `nonce`, `expiry` fields exist on both structs | medium — no captured proof of verification |
| `powerWakeWaitMs = 54464` is literal | it is the immediate in the stub, but the value looks like it encodes something (port? timeout?) | low — verify at runtime |
| `viewSessionRetryAfterMs = 37856` | same concern | low |
| Remio mints its own JWT rather than using Firebase ID tokens directly for relay auth | `setAuthToken(h, token, expiry)`, `TokenRefreshMessage`, `LeaseRenewMessage` are separate concerns | medium |
| `LanRelay` is macOS-only | present in the macOS Host RTTI, absent from both Linux builds | medium — may be compiled out rather than absent |

## OPEN

| Question | How to settle it |
|---|---|
| Exact field offsets in every FlatBuffer table | encode a minimal frame per hypothesis, read the verifier's complaint — or capture one real frame |
| Which side sets `negotiated = true` for each channel | hook `DataChannelInterface::CreateDataChannel` on either binary |
| Bit layout of `ParticipantPermissionBits` / `GuestPermissionBits` | exercise each permission through the UI, compare payloads |
| Content of `SessionReportMessage` on the wire | it is transmitted to the relay; capture it |
| Whether the relay parses beyond the routing field | fuzz frames that pass verification but carry inconsistent routing |
| Windows host binary behaviour | extract the Inno 6.7 payload in a Windows VM, or wait for innoextract support |
| The 134 unresolved `Native` accessors | Frida against a Play-installed build on a real device |
| Whether `--sign-in-screen` state is recoverable after a reboot | run the Linux host with the sign-in unit enabled |

---

## Method notes

**On reading constants statically.** `com.remio.stream.Native` exposes 164
static natives. 51 take no arguments; of those, 30 resolve to a single
`mov w0, #imm; ret` stub. The remaining 21 either load a static (string
accessors) or call into the engine (runtime state). `tools/decode_native_tunables.py` walks the first group and resolves 31 of
them (the rest call into the engine or load statics).

Two of the recovered values — `powerWakeWaitMs = 54464` and
`viewSessionRetryAfterMs = 37856` — are suspiciously composite. They may be
millisecond values chosen by measurement, or they may carry a second meaning.
They are recorded as-is and flagged.

**On trusting `/health`.** The endpoint is public and unauthenticated. It
returns more than most products expose: connection counts, room counts,
subscriber counts, Go runtime internals. This is unusually generous and made
the backend analysis possible without any probing beyond a GET.

**On hardened runtime, measured.** The whitepaper claims hardened runtime
"prevents code injection, library hijacking, and debugging in production
builds". That is testable and it holds: attaching Frida to the running `Remio`
and `Remio Host` processes on the machine that owns them is refused outright.

```
frida.get_local_device().attach(92259)   # Remio
→ PermissionDeniedError: unable to access process with pid 92259
                                          from the current user account
```

This is why the capture routes in `docs/16` §5 are ordered the way they are:
local attach is closed, so the options are a TLS key log, a Frida-enabled
re-signed copy, or a licensed Android build. Recording a negative result is as
useful as a positive one — it tells the next person not to spend an evening on
`sudo frida`.

**On the string catalogue.** 4 890 keys is not a byproduct — it is the
specification. `client.stream.*` at 797 keys says the session screen is where
the effort went. `client.connection.verdict.*` at 73 says error handling was
treated as a feature. Both are visible only by counting.
