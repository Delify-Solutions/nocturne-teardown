#!/usr/bin/env python3
"""Attach to the running Remio Android client and read the engine tuning table."""
import json, sys, time
import frida

def main(out="tunables.json"):
    dev = frida.get_usb_device(timeout=10)
    session = dev.attach("com.remio.client")
    script = session.create_script(open("call_native.js").read())
    result = {}

    def on_message(msg, data):
        if msg["type"] != "send":
            return
        p = msg["payload"]
        if p.get("kind") == "tunables":
            result.update(p["data"])
            print(f"called {p['called']} accessors", file=sys.stderr)
            if p.get("failed"):
                print(f"failed: {p['failed'][:5]}", file=sys.stderr)
        elif p.get("kind") == "exit-blocked":
            print(f"blocked System.exit({p['code']})", file=sys.stderr)

    script.on("message", on_message)
    script.load()
    time.sleep(4)
    json.dump(result, open(out, "w"), indent=1, sort_keys=True)
    print(f"{len(result)} values -> {out}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tunables.json")
