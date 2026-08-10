import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
# what TYPE is PRIM-CODE here, and what is POPWR2 (a real era RSUBR)?
for nm in ("PRIM-CODE", "POPWR2", "HACK-NAME"):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            print("  %-10s on %-10s TYPE=%s" % (nm, onm,
                  getattr(ip.gval(a.name, a.oblist), "type_name", "?")))
            break
T = (("TC",  '<DEFINE TC (A) <TYPE-C .A>>'),                     # SUBRTY knows TYPE-C
     ("PW",  '<DEFINE PW (N) #DECL ((N) FIX) <POPWR2 .N>>'),      # a real era RSUBR
     ("PC",  '<DEFINE PC (A) <PRIM-CODE .A>>'))                   # the pymac SUBR
for nm, src in T:
    r, v = EC.compile_function(ip, ev, nm, src, verbose=False)
    print("  %-4s %-8s %s" % (nm, getattr(v, "type_name", "?"), r[:56]))
