import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl.pdp10 import _symbol_addresses
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
rev = {v: k for k, v in _symbol_addresses(ip).items()}
OPS = {0o200:"MOVE",0o201:"MOVEI",0o202:"MOVEM",0o205:"HRLI",0o211:"MOVN",0o213:"MOVNS",
       0o260:"PUSHJ",0o261:"PUSH",0o262:"POP",0o263:"POPJ",0o254:"JRST",0o240:"ASH",
       0o270:"ADD",0o271:"ADDI",0o274:"SUB",0o275:"SUBI",0o276:"SUBM",0o250:"EXCH",
       0o550:"HRRZ",0o554:"HLRZ",0o574:"HLRE",0o500:"HLL",0o504:"HRL",0o510:"HLLZ",
       0o135:"LDB",0o137:"DPB",0o350:"AOS",0o320:"JUMP",0o321:"JUMPL",0o322:"JUMPE",
       0o323:"JUMPLE",0o325:"JUMPGE",0o326:"JUMPN",0o327:"JUMPG",0o335:"SKIPGE",
       0o002:"MCALL",0o003:"ACALL",0o043:".CALL",0o264:"JSR"}
for nm in ("PUT-FLUSH",):
    for (n2, obl), v in list(ip.gvals.items()):
        if n2 == nm and getattr(v, "type_name", None) == "FUNCTION":
            EC.compile_function(ip, ev, nm, None, verbose=False) if False else None
            import pymdl.eval as _ev
            fn = None
            for onm, ob in list(ip.oblists.items()):
                a = ob.table.get("COMPILE")
                if a is not None and ip.gassigned(a.name, a.oblist):
                    fn = ip.gval(a.name, a.oblist)
            ip.out = io.StringIO()
            _ev.apply_evaluated(ip, fn, [pymdl.types.Atom(n2, obl)])
            r = ip.gval(n2, obl)
            print("%s -> %s" % (nm, r.type_name))
            words = [w.value if hasattr(w, "value") else 0 for w in r.items[0].items]
            for i, w in enumerate(words):
                op=(w>>27)&0o777; ac=(w>>23)&0o17; ind=(w>>22)&1
                idx=(w>>18)&0o17; e=w&0o777777
                print("  %03o %-6s %o,%s%o%s %s" % (i, OPS.get(op,"op%03o"%op), ac,
                      "@" if ind else "", e, "(%o)"%idx if idx else "", rev.get(e,"")))
            print("  refvec:", [pymdl.unparse(x)[:34] for x in list(r.items)[1:5]])
            break
