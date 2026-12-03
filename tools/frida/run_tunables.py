#!/usr/bin/env python3
"""Run the tunable hook against a live Remio client and print collected values."""
import json, sys, time
import frida

SESSION_NAME = "tunables"

def main(out_path="tunables.json"):
    dev = frida.get_usb_device(timeout=10)
    pid = dev.spawn(["com.remio.client"])
    session = dev.attach(pid)
    script = session.create_script(open("hook_native.js").read())
    values = {}

    def on_message(msg, data):
        if msg["type"] != "send":
            return
        p = msg["payload"]
        if p.get("kind") == "tunable":
            values[p["name"]] = p["value"]
        elif p.get("kind") == "hooked":
            print(f"hooked {p['count']} methods", file=sys.stderr)

    script.on("message", on_message)
    script.load()
    dev.resume(pid)
    time.sleep(12)
    json.dump(values, open(out_path, "w"), indent=1, sort_keys=True)
    print(f"collected {len(values)} values -> {out_path}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tunables.json")
