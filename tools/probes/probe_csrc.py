import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
# comcod's ASSEM? prints the instruction list when .CSOURCE is set
ev('<SET CSOURCE T>')
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("CSOURCE")
    if a is not None:
        ip.setg(a.name, pymdl.types.Atom("T"), a.oblist)
        ip.set_lval(a.name, pymdl.types.Atom("T"))
for nm, src, call, want in EC.SAMPLES[:2]:
    r, v = EC.compile_function(ip, ev, nm, src, verbose=False)
    print("=== %s -> %s" % (nm, getattr(v, "type_name", "?")))
    print(ip.out.getvalue()[:2500])
