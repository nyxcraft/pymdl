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
    except Exception as e: return "!! %s" % (str(e)[:56],)
    finally: signal.alarm(0)
T = (("V1",  '<DEFINE V1 (V) #DECL ((VALUE) FIX (V) <VECTOR [REST FIX]>) <NTH .V 1>>',
      '<V1 [7 8]>', '7'),
     ("VN",  '<DEFINE VN (V I) #DECL ((VALUE) FIX (V) <VECTOR [REST FIX]> (I) FIX) <NTH .V .I>>',
      '<VN [7 8] 2>', '8'),
     ("VLEN",'<DEFINE VLEN (V) #DECL ((VALUE) FIX (V) <VECTOR [REST FIX]>) <LENGTH .V>>',
      '<VLEN [7 8 9]>', '3'),
     ("VREST",'<DEFINE VR (V) #DECL ((VALUE) <VECTOR [REST FIX]> (V) <VECTOR [REST FIX]>) <REST .V>>',
      '<VR [7 8]>', '[8]'),
     ("L1",  '<DEFINE L1 (L) #DECL ((VALUE) FIX (L) <LIST [REST FIX]>) <NTH .L 1>>',
      "<L1 '(7 8)>", '7'),
     ("U1",  '<DEFINE U1 (U) #DECL ((VALUE) FIX (U) <UVECTOR [REST FIX]>) <NTH .U 1>>',
      "<U1 ![7 8!]>", '7'))
for name, src, call, want in T:
    r, v = EC.compile_function(ip, ev, name, src, verbose=False)
    ty = getattr(v, "type_name", "?")
    if ty == "RSUBR":
        got = p(call)
        print("  %-6s %-16s -> %-34s %s" % (name, call, got, "OK" if got == want else "want "+want))
    else:
        print("  %-6s %-8s %s" % (name, ty, r[:52]))
