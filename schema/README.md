# Schema

Two FlatBuffers definitions reconstructed from the running product.

```bash
flatc --cpp --go --kotlin --swift -o ../generated schema/signaling.fbs
flatc --cpp --go --kotlin --swift -o ../generated schema/datachannel.fbs
```

Both compile with stock `flatc` 25.12 and generate 288 Go files plus the C++
headers and Swift sources.

## What is solid

- **Type names.** All 74 `Remio_Signaling_*` names were read from the macOS
  Host binary's name pool (file offsets 36526176–36529152), in declaration
  order. The 128 `Remio_DataChannel_*` and 103 `Remio_Config_*` names come from
  the same pool and from the Android client's Kotlin model classes.
- **Union member order.** Recovered directly — see `data/signaling-enum-order.json`.
- **Struct field names.** `TurnServer`, `PresenceEntry` and `SessionSlotDecl`
  expose their fields as FlatBuffers symbol data.
- **The `SessionReportMessage` field list and types**, from a Swift field
  descriptor embedded in the binary (19 fields; see docs/10 §4).

## What is a hypothesis

- **Field order inside each table.** FlatBuffers writes a vtable keyed by field
  index, so order determines offsets. Names are known; order is assumed to match
  declaration order.
- **Which fields are optional.** Everything not obviously required is marked so.
- **Enum numeric values.** Only `MessageType` has a recovered order.

## How to settle it

Encode a frame with one field set, send it to `wss://relay.remio.net/ws`, and
read what the verifier says. A wrong table shape produces a bounds error naming
the offset; a right shape with wrong semantics produces a business-logic error.
The distinction is visible in the response body.

`tools/probe_relay.py` is the starting point — it already elicits the verifier's
error path with a deliberately malformed frame.

## A note on `struct` vs `table`

FlatBuffers `struct` requires fixed-size scalar fields only. Anything with a
string or a vector must be a `table`. The first draft of `signaling.fbs` got
this wrong for eight types and failed to compile with:

```
error: structs may contain only scalar or struct fields
```

Corrected: `TurnServer`, `SessionDescription`, `IceCandidate`, `PeerInfo`,
`PeerCapabilities`, `HostDisplayInfo`, `PresenceEntry` and `SessionSlotDecl` are
tables. The consequence is real — the wire layout differs, since a struct is
inlined while a table is an offset. If the product used true structs for any of
these, the schema is wrong in a way that will show up immediately on the first
capture.
