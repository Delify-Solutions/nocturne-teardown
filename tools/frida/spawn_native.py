#!/usr/bin/env python3
"""Spawn Remio, block PairIP's exit gate, then read the engine tuning table."""
import json, sys, time
import frida

def main(out="tunables.json"):
    dev = frida.get_usb_device(timeout=20)
    dev.enable_spawn_gating()
    print("spawning...", file=sys.stderr)
    pid = dev.spawn(["com.remio.client"])
    print(f"pid {pid}", file=sys.stderr)
    session = dev.attach(pid)
    script = session.create_script(open("call_native.js").read())
    result, meta = {}, {}

    def on_message(msg, data):
        if msg["type"] != "send":
            return
        p = msg["payload"]
        if p.get("kind") == "tunables":
            result.update(p["data"])
            meta["called"] = p["called"]
            meta["failed"] = p.get("failed", [])
        elif p.get("kind") == "exit-blocked":
            print(f"blocked exit({p['code']})", file=sys.stderr)

    script.on("message", on_message)
    script.load()
    dev.resume(pid)
    time.sleep(6)
    json.dump(result, open(out, "w"), indent=1, sort_keys=True)
    print(f"{len(result)} values (called {meta.get('called')}) -> {out}")
    if meta.get("failed"): print("failed:", meta["failed"][:5], file=sys.stderr)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tunables.json")
