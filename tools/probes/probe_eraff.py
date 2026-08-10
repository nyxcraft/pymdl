import sys, os, io, shutil
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl.pdp10 import _symbol_addresses
EC.stage("/tmp/pymdl-era-compiler")
src = os.path.expanduser("~/mdl-1971-1987/mdl/7005458/xcompi/peeph.nbin")
shutil.copy(src, "/tmp/pymdl-era-compiler/compil/erapeeph.nbin")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
print("FLOAD era peeph.nbin:", ev('<FLOAD "COMPIL;ERAPEEPH NBIN">', 300))
rev = {v: k for k, v in _symbol_addresses(ip).items()}
OPS = {0o200:"MOVE",0o201:"MOVEI",0o202:"MOVEM",0o205:"HRLI",0o211:"MOVN",0o213:"MOVNS",
       0o260:"PUSHJ",0o261:"PUSH",0o262:"POP",0o263:"POPJ",0o254:"JRST",0o240:"ASH",
       0o270:"ADD",0o271:"ADDI",0o274:"SUB",0o275:"SUBI",0o276:"SUBM",0o250:"EXCH",
       0o550:"HRRZ",0o554:"HLRZ",0o574:"HLRE",0o500:"HLL",0o504:"HRL",0o510:"HLLZ",
       0o135:"LDB",0o137:"DPB",0o350:"AOS",0o320:"JUMP",0o321:"JUMPL",0o322:"JUMPE",
       0o323:"JUMPLE",0o325:"JUMPGE",0o326:"JUMPN",0o327:"JUMPG",0o335:"SKIPGE",
       0o332:"SKIPE",0o336:"SKIPN",0o002:"MCALL",0o003:"ACALL",0o264:"JSR",0o265:"JSP"}
found = 0
for onm, ob in list(ip.oblists.items()):
    a = ob.table.get("FF")
    if a is not None and ip.gassigned(a.name, a.oblist):
        r = ip.gval(a.name, a.oblist)
        if getattr(r, "type_name", None) != "RSUBR":
            continue
        words = [w.value if hasattr(w, "value") else 0 for w in r.items[0].items]
        print("=== era FF on %s: %d code words (record says 44)" % (onm, len(words)))
        for i, w in enumerate(words):
            op=(w>>27)&0o777; ac=(w>>23)&0o17; idx=(w>>18)&0o17; e=w&0o777777
            print("  %03o %-6s %o,%o%s %s" % (i, OPS.get(op,"op%03o"%op), ac, e,
                  "(%o)"%idx if idx else "", rev.get(e,"")))
        found = 1
        break
if not found: print("  (era FF not found as an RSUBR)")
