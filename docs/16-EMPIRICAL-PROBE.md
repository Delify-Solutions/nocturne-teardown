# 16 — Empirical Probe: Sending Our Own Frames

The reconstruction in `schema/` was built from type names and struct field
names. Field *order* was a guess. This document records what happened when the
guess was sent to the live relay.

Result in one line: **the schema's discriminants reach real handlers; the field
ordering does not yet match.**

---

## 1. What was sent

A WebSocket binary frame wrapping a root `SignalingMessage` with a `HelloMessage`
payload, built with the generated Go code and with hand-rolled tables where only
field order varied.

```
frame: 108 bytes  hex[:32]=1000000000000a0010000c000b0004000a000000 240000000000001804000000
handshake: HTTP/1.1 101 Switching Protocols
reply op=2 len=200
malformed FlatBuffers message: runtime error: slice bounds out of range [327754:108]
```

The verifier rejects it, but the shape of the rejection is informative: it read
a 32-bit value out of our buffer at a position where it expected an offset
inside a 108-byte message. That means it walked a vtable we wrote and followed a
pointer that was actually our string data.

## 2. The discriminant probe

Holding the field order fixed and sweeping only `payload_type`:

| discriminant | reply | reading |
|---:|---|---|
| 1 | **72-byte FlatBuffers reply, immediately** | a handler consumed it |
| 24 | `malformed FlatBuffers`, bounds `[1114162:72]` | reached a different parse path |
| 25 | **silence** (socket open, no bytes for 6 s) | treated as something long-lived |
| 45 | `malformed FlatBuffers`, bounds `[1114162:72]` | same path as 24 |

Discriminants 1, 24, 25 and 45 are not handled identically. The relay dispatches
on the type byte before it validates the payload — otherwise a nonsense type
would produce the same error as a good type with a malformed body.

## 3. Decoding discriminant 1's reply

The 72-byte reply is a valid FlatBuffer. Root table at offset 20, vtable at 6:

```
vtable len=14  table len=24  slots = [23, 22, 16, 0, 4]
slot0 @43 : 01080014000c0004
slot1 @42 : 0201080014000c00
slot2 @36 : 1000000000000201
slot3     : absent
slot4 @24 : fe1a953da2010000
```

`0x3d951afe` in slot 4 repeats across probes, so it is a constant, not data. The
misaligned slot positions (43, 42) indicate our assumed root layout is still off
— a real table has byte-aligned field positions.

So: the reply is a FlatBuffer we cannot yet read, produced by a handler that
accepted something. It is not an error string.

## 4. What this settles

**Settled:** the relay dispatches on a single byte before payload validation.
This matches the `MessageType` union discriminant model and rules out JSON-in-
binary, protobuf, or a length-prefixed envelope.

**Settled:** our discriminant values are in the right neighbourhood. 1, 24, 25
and 45 all produce handler-specific behaviour, which they would not if the
field were being read as part of a string or an offset.

**Not settled:** which discriminant means what. The recovered union order
predicts `Hello = 24`, but 24 gives a verifier error while 1 gets a reply. Two
readings:

1. The union order is right but `HelloMessage`'s own fields are misordered, so
   24 parses the outer table and fails inside.
2. The union order is wrong — the name-pool order is declaration order in the
   `.fbs`, which is not necessarily the index order if the author wrote explicit
   values.

Reading 1 is more likely: 25 being *silent* rather than erroring suggests 25 is
a message that starts a long-lived exchange, which fits `WelcomeMessage` being
adjacent to `HelloMessage`. But it is inference, not proof.

**Not settled:** field order inside any table. The out-of-range offsets in every
rejection are the evidence — we are writing a vtable the reader does not agree
with.

## 5. What would settle it

One captured frame from a real session. Specifically:

- A `Hello` sent by the official client, so the discriminant and the `HelloMessage`
  field order are both known at once.
- The relay's `Welcome` reply, so the response layout is known.

With either, the remaining tables become mechanical: the schema's type names and
field names are already correct, only the ordering hypothesis needs replacing.

How to capture, in order of practicality:

1. **TLS key log on the client.** The macOS client is a normal binary; if it
   honours `SSLKEYLOGFILE` (many BoringSSL builds do), a Wireshark capture
   decrypts without touching the app.
2. **Frida on the macOS client.** Hook the FileDescriptor of the WebSocket and
   dump frames — no TLS work needed.
3. **Frida on a licensed Android install**, hooking
   `SignalingNative.transportReceived(J, [B, I)` — the JNI method whose whole job
   is to hand a received frame to the state machine. This is the cleanest hook in
   the entire binary: the signature is `(long handle, byte[] frame, int length)`.

Option 3 was attempted in this study and blocked by PairIP (see
`docs/14` and `tools/README.md`). Option 1 has not been tried.

## 6. Reproducing this probe

```bash
cd /tmp && mkdir relayprobe && cd relayprobe
# generate the schema package
flatc --go -o . /path/to/schema/signaling.fbs
cp -r Remio/Signaling ./Signaling
go mod init relayprobe
go get github.com/google/flatbuffers/go
```

Then send a `SignalingMessage` with `payload_type` set to 1, 24, 25 and 45 in
turn, from separate connections, spacing them a few seconds apart — the relay
rate-limits WebSocket connects to 10/min/IP.

A script that does this is not committed, because doing it repeatedly looks
exactly like what the rate limiter is for. One run reproduces the table above.

## 7. A note on the relay's error path

The rejection message is not a generic "bad request". It carries the verifier's
own runtime error, including the offsets it tried to read:

```
slice bounds out of range [327754:108]
```

That is a Go panic message, recovered by the relay's handler and returned in the
error payload. It is useful for reconstruction and it is also an information
leak — a fuzzer can learn the expected structure from the error text. Worth
noting if you are building a relay: return a fixed string, log the detail.
