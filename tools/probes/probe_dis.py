import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
for nm, src, call, want in EC.SAMPLES[:2]:
    EC.compile_function(ip, ev, nm, src, verbose=False)
def gv(nm):
    for onm, ob in list(ip.oblists.items()):
        a = ob.table.get(nm)
        if a is not None and ip.gassigned(a.name, a.oblist):
            return ip.gval(a.name, a.oblist)
OPS = {0o200:"MOVE",0o201:"MOVEI",0o202:"MOVEM",0o205:"HRLI",0o211:"MOVN",
       0o260:"PUSHJ",0o261:"PUSH",0o262:"POP",0o263:"POPJ",0o254:"JRST",
       0o270:"ADD",0o271:"ADDI",0o274:"SUB",0o275:"SUBI",0o250:"EXCH",
       0o312:"CAME",0o306:"CAIN",0o302:"CAIE",0o332:"SKIPE",0o336:"SKIPN",
       0o550:"HRRZ",0o554:"HLRZ",0o500:"HLL",0o504:"HRL",0o510:"HLLZ",
       0o135:"LDB",0o137:"DPB",0o002:"MCALL",0o003:"ACALL",0o043:".CALL",
       0o350:"AOS",0o340:"AOJ",0o320:"JUMP",0o324:"JUMPE",0o326:"JUMPN"}
for nm in ("ONE", "IDFIX"):
    r = gv(nm)
    words = [w.value if hasattr(w, "value") else int(w) for w in r.items[0].items]
    print("=== %s (%d words)" % (nm, len(words)))
    for i, w in enumerate(words):
        op = (w >> 27) & 0o777
        ac = (w >> 23) & 0o17
        ind = (w >> 22) & 1
        idx = (w >> 18) & 0o17
        e   = w & 0o777777
        print("  %06o  %012o  %-6s %o,%s%o%s" % (0o10000+i, w,
              OPS.get(op, "op%03o" % op), ac, "@" if ind else "", e,
              "(%o)" % idx if idx else ""))
