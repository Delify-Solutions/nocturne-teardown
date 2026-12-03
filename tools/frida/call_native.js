/*
 * Call every zero-argument static native accessor on com.remio.stream.Native
 * and report its return value.
 *
 * Native.* is the engine tuning table: 164 static natives that return
 * compile-time constants. Calling them beats hooking — no need to wait for
 * the app to reach the code path, and it works even when the app is killed
 * early by PairIP's licence gate.
 *
 * Also neutralises PairIP's System.exit so the process survives long enough.
 */
Java.perform(function () {
    // 1. stop PairIP from killing us
    try {
        var Sys = Java.use('java.lang.System');
        Sys.exit.implementation = function (code) {
            send({ kind: 'exit-blocked', code: code });
        };
    } catch (e) { }

    // 2. call every zero-arg accessor
    var Native = Java.use('com.remio.stream.Native');
    var out = {};
    var called = 0, failed = [];

    Object.getOwnPropertyNames(Native).forEach(function (name) {
        var m;
        try { m = Native[name]; } catch (e) { return; }
        if (!m || typeof m !== 'function' || !m.overloads) return;
        m.overloads.forEach(function (ov) {
            if (ov.argumentTypes.length !== 0) return;
            try {
                var r = ov.call(Native);
                var v;
                if (r === null || r === undefined) v = null;
                else if (Array.isArray(r)) v = r.map(function (x) { return String(x); });
                else v = String(r);
                if (!(name in out)) { out[name] = v; called++; }
            } catch (e) {
                failed.push(name + ': ' + e.message);
            }
        });
    });

    send({ kind: 'tunables', data: out, called: called, failed: failed.slice(0, 40) });
});
