# Contributing

Corrections with evidence are the most valuable contribution. If a documented
claim is wrong, open an issue with the observation that contradicts it — a
frame capture, a disassembly listing, a runtime trace.

## The bar

Every factual claim in `docs/` should be one of:

- **Proven** — an artifact you can point at (file offset, symbol, string, HTTP
  response).
- **Inferred** — reasoning from proven facts, labelled as such.
- **Unconfirmed** — stated as an open question with a method to settle it.

`docs/15-PROTOCOL-NOTES.md` tracks which is which. If you move an item from
inferred to proven, update that file.

## What is welcome

- A captured signaling frame (with the session's secrets stripped) — this would
  settle the discriminant and field-offset questions in one go.
- Corrections to `schema/*.fbs` verified by a round-trip against the live relay.
- Additional platform coverage: Windows host behaviour, iOS client.
- A working Frida path against a Play-installed build.

## What is not welcome

- Reconstructed source code of the product itself.
- Anything that circumvents a licence, an entitlement, or an authentication
  boundary.
- Large binary blobs. The repository documents artifacts; it does not ship them.

## Style

Documents are written in English, in plain declarative sentences. State the
finding, then the evidence, then the consequence. Avoid adjectives that do not
carry information.
