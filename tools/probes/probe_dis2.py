import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
D = '#DECL ((VALUE) FIX (V) <VECTOR [REST FIX]>)'
BODY = ('<COND (<G? .I .N> <RETURN .S>)> <SET S <+ .S <NTH .V .I>>> '
        '<SET I <+ .I 1>>>>')
SRC = {"G": '<DEFINE G (V) %s <REPEAT ((I 1) (S 0) (N <LENGTH .V>)) %s' % (D, BODY),
       "J": '<DEFINE J (V) %s <REPEAT ((N <LENGTH .V>) (I 1) (S 0)) %s' % (D, BODY)}
OPS = {0o200:"MOVE",0o201:"MOVEI",0o202:"MOVEM",0o205:"HRLI",0o211:"MOVN",0o212:"MOVNM",
       0o260:"PUSHJ",0o261:"PUSH",0o262:"POP",0o263:"POPJ",0o254:"JRST",0o255:"JFCL",
       0o270:"ADD",0o271:"ADDI",0o272:"ADDM",0o274:"SUB",0o275:"SUBI",0o276:"SUBM",
       0o250:"EXCH",0o312:"CAME",0o316:"CAMN",0o317:"CAMG",0o313:"CAMLE",0o315:"CAMGE",
       0o306:"CAIN",0o302:"CAIE",0o301:"CAIL",0o303:"CAILE",0o305:"CAIGE",0o307:"CAIG",
       0o332:"SKIPE",0o336:"SKIPN",0o335:"SKIPGE",0o550:"HRRZ",0o554:"HLRZ",
       0o500:"HLL",0o504:"HRL",0o510:"HLLZ",0o135:"LDB",0o137:"DPB",0o350:"AOS",
       0o320:"JUMP",0o321:"JUMPL",0o322:"JUMPE",0o323:"JUMPLE",0o324:"JUMPA",
       0o325:"JUMPGE",0o326:"JUMPN",0o327:"JUMPG",0o340:"AOJ",0o344:"AOJA",
       0o002:"MCALL",0o003:"ACALL",0o043:".CALL",0o400:"SETZ",0o402:"SETZM"}
from pymdl.pdp10 import _symbol_addresses
rev = {v: k for k, v in _symbol_addresses(ip).items()}
out = {}
for nm in ("G", "J"):
    EC.compile_function(ip, ev, nm, SRC[nm], verbose=False)
    r = None
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            r = ip.gval(a.name, a.oblist)
    words = [w.value if hasattr(w, "value") else int(w) for w in r.items[0].items]
    lines = []
    for i, w in enumerate(words):
        op = (w >> 27) & 0o777; ac = (w >> 23) & 0o17
        ind = (w >> 22) & 1; idx = (w >> 18) & 0o17; e = w & 0o777777
        tgt = rev.get(e, "")
        lines.append("%03o %-6s %o,%s%o%s %s" % (i, OPS.get(op, "op%03o" % op), ac,
                     "@" if ind else "", e, "(%o)" % idx if idx else "", tgt))
    out[nm] = lines
import itertools
print("%-46s | %s" % ("G  (I,S,N -- fails)", "J  (N,I,S -- works)"))
for g, j in itertools.zip_longest(out["G"], out["J"], fillvalue=""):
    mark = "  " if g[4:] == j[4:] else "<<"
    print("%-46s |%s %s" % (g, mark, j))
