import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def p(s, secs=120):
    import signal
    ip.out = io.StringIO()
    try:
        signal.alarm(secs)
        return pymdl.unparse(_ev.evaluate(ip, Reader(s, ip).read()))
    except Exception as e:
        return "!! %s: %s" % (type(e).__name__, str(e)[:70])
    finally:
        signal.alarm(0)
# real era library sources: MDLLIB's DOW (day of week) and NOW
REAL = (
  ("DOW-ish", '<DEFINE DAYNUM (M D Y) #DECL ((VALUE M D Y) FIX) '
              '<+ .D <* 31 <- .M 1>> <* 372 .Y>>>', '<DAYNUM 3 15 77>', '28703'),
  ("STRCAT", '<DEFINE JOIN (A B) #DECL ((VALUE) STRING (A B) STRING) '
             '<STRING .A .B>>', '<JOIN "ab" "cd">', '"abcd"'),
  ("VECSUM", '<DEFINE VSUM (V) #DECL ((VALUE) FIX (V) <VECTOR [REST FIX]>) '
             '<REPEAT ((I 1) (S 0) (N <LENGTH .V>)) '
             '<COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S <NTH .V .I>>> '
             '<SET I <+ .I 1>>>>', '<VSUM [1 2 3]>', '6'),
  ("MAPPER", '<DEFINE DBL (L) #DECL ((VALUE) LIST (L) <LIST [REST FIX]>) '
             '<MAPF ,LIST <FUNCTION (X) #DECL ((X) FIX) <* 2 .X>> .L>>',
             "<DBL '(1 2 3)>", '(2 4 6)'),
  ("TYPECASE", '<DEFINE KIND (X) #DECL ((VALUE) STRING) '
             '<COND (<TYPE? .X FIX> "fix") (<TYPE? .X STRING> "str") (ELSE "other")>>',
             '<KIND "q">', '"str"'),
)
for name, src, call, want in REAL:
    r, v = EC.compile_function(ip, ev, name, src, verbose=False)
    ty = getattr(v, "type_name", "?")
    if ty == "RSUBR":
        got = p(call)
        print("  %-9s RSUBR    %-22s -> %-12s %s" % (name, call, got, "OK" if got == want else "want "+want))
    else:
        print("  %-9s %-8s %s" % (name, ty, r[:60]))
