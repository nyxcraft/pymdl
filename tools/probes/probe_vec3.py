import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def p(s):
    ip.out = io.StringIO()
    try:
        signal.alarm(60)
        return pymdl.unparse(_ev.evaluate(ip, Reader(s, ip).read()))
    except Exception as e: return "!! %s" % (str(e)[:50],)
    finally: signal.alarm(0)
D = '#DECL ((VALUE) FIX (V) <VECTOR [REST FIX]>)'
T = (("G", '<DEFINE G (V) %s <REPEAT ((I 1) (S 0) (N <LENGTH .V>)) '
           '<COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S <NTH .V .I>>> '
           '<SET I <+ .I 1>>>>' % D, '<G [1 2 3]>', '6'),
     ("H", '<DEFINE H (V) %s <REPEAT ((I 1) (S 0) (N <LENGTH .V>)) '
           '<COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S 1>> '
           '<SET I <+ .I 1>>>>' % D, '<H [1 2 3]>', '3'),
     ("J", '<DEFINE J (V) %s <REPEAT ((N <LENGTH .V>) (I 1) (S 0)) '
           '<COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S <NTH .V .I>>> '
           '<SET I <+ .I 1>>>>' % D, '<J [1 2 3]>', '6'))
for name, src, call, want in T:
    r, v = EC.compile_function(ip, ev, name, src, verbose=False)
    ty = getattr(v, "type_name", "?")
    if ty == "RSUBR":
        got = p(call)
        print("  %-3s %-14s -> %-32s %s" % (name, call, got, "OK" if got == want else "want "+want))
    else:
        print("  %-3s %-8s %s" % (name, ty, r[:52]))
