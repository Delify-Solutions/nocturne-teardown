/*
 * Dump every `com.remio.stream.Native` static native accessor.
 *
 * Native.* is the engine's tuning table exposed to Java: 164 static native
 * methods that return compile-time constants. Hooking them on first call
 * yields the whole engine configuration without disassembly.
 */
Java.perform(function () {
    var Native = Java.use('com.remio.stream.Native');
    var seen = {};

    function hook(name) {
        try {
            var orig = Native[name];
            if (typeof orig !== 'function' || orig.overloads === undefined) return;
            orig.overloads.forEach(function (ov) {
                ov.implementation = function () {
                    var r = ov.apply(this, arguments);
                    if (!seen[name]) {
                        seen[name] = true;
                        var v;
                        if (r === null || r === undefined) v = String(r);
                        else if (Array.isArray(r)) v = JSON.stringify(r.map(String));
                        else v = String(r);
                        send({ kind: 'tunable', name: name, value: v });
                    }
                    return r;
                };
            });
        } catch (e) { }
    }

    var names = Object.getOwnPropertyNames(Native);
    var count = 0;
    names.forEach(function (n) {
        try {
            var m = Native[n];
            if (m && typeof m === 'function' && m.overloads !== undefined) { hook(n); count++; }
        } catch (e) { }
    });
    send({ kind: 'hooked', count: count });
});
