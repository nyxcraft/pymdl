import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("CSOURCE")
    if a is not None:
        ip.setg(a.name, pymdl.types.Atom("T"), a.oblist)
        ip.set_lval(a.name, pymdl.types.Atom("T"))
ev('<SET CSOURCE T>')
D = '#DECL ((VALUE) FIX (V) <VECTOR [REST FIX]>)'
BODY = ('<COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S <NTH .V .I>>> '
        '<SET I <+ .I 1>>>>')
SRC = {"G": '<DEFINE G (V) %s <REPEAT ((I 1) (S 0) (N <LENGTH .V>)) %s' % (D, BODY),
       "J": '<DEFINE J (V) %s <REPEAT ((N <LENGTH .V>) (I 1) (S 0)) %s' % (D, BODY)}
for nm in ("G",):
    EC.compile_function(ip, ev, nm, SRC[nm], verbose=False)
    print("================ %s" % nm)
    print(ip.out.getvalue()[:2400])
