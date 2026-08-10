import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
MORE = (
  ("STRLEN",'<DEFINE STRLEN (S) #DECL ((VALUE) FIX (S) STRING) <LENGTH .S>>',
             '<STRLEN "hello">', '5'),
  ("LSTSUM",'<DEFINE LSTSUM (L) #DECL ((VALUE) FIX (L) <LIST [REST FIX]>) '
            '<REPEAT ((P .L) (S 0)) <COND (<EMPTY? .P> <RETURN .S>)> '
            '<SET S <+ .S <1 .P>>> <SET P <REST .P>>>>', "<LSTSUM '(1 2 3 4)>", '10'),
  ("FIRST", '<DEFINE FIRST (L) #DECL ((VALUE) FIX (L) <LIST [REST FIX]>) <1 .L>>',
             "<FIRST '(9 8)>", '9'),
)
for name, src, call, want in MORE:
    r, v = EC.compile_function(ip, ev, name, src, verbose=False)
    ty = getattr(v, "type_name", "?")
    if ty == "RSUBR":
        ip.out = io.StringIO()
        try: got = pymdl.unparse(_ev.evaluate(ip, Reader(call, ip).read()))
        except Exception as e: got = "%s: %s" % (type(e).__name__, str(e)[:50])
        print("  %-7s RSUBR    %-20s -> %-12s %s" % (name, call, got, "OK" if got == want else "want "+want))
    else:
        print("  %-7s %-8s %s" % (name, ty, r[:58]))
