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
T = (("A", '<DEFINE A (V) %s <REPEAT ((I 1)) <RETURN <NTH .V .I>>>>' % D, '<A [7 8]>', '7'),
     ("B", '<DEFINE B (V) %s <REPEAT ((I 1)) <RETURN <NTH .V 1>>>>' % D, '<B [7 8]>', '7'),
     ("C", '<DEFINE C (V) %s <REPEAT ((I 1) (N <LENGTH .V>)) <RETURN .N>>>' % D, '<C [7 8]>', '2'),
     ("E", '<DEFINE E (V) %s <REPEAT ((S 0) (I 1)) <COND (<G? .I 2> <RETURN .S>)> '
           '<SET S <+ .S <NTH .V .I>>> <SET I <+ .I 1>>>>' % D, '<E [7 8]>', '15'),
     ("F", '<DEFINE F (V) %s <PROG ((I 1)) <NTH .V .I>>>' % D, '<F [7 8]>', '7'))
for name, src, call, want in T:
    r, v = EC.compile_function(ip, ev, name, src, verbose=False)
    ty = getattr(v, "type_name", "?")
    if ty == "RSUBR":
        got = p(call)
        print("  %-3s %-14s -> %-32s %s" % (name, call, got, "OK" if got == want else "want "+want))
    else:
        print("  %-3s %-8s %s" % (name, ty, r[:52]))
