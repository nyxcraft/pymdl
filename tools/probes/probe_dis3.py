import sys, os
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
import pymdl.pdp10 as P
from pymdl.pdp10 import _symbol_addresses
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
rev = {v: k for k, v in _symbol_addresses(ip).items()}
blk = P._pure_block(ip, "3CACS")
ws = [w.value if hasattr(w, "value") else 0 for w in blk.items]
OPS = {0o200:"MOVE",0o201:"MOVEI",0o202:"MOVEM",0o203:"MOVES",0o205:"MOVSI",
       0o204:"MOVS",0o210:"MOVN",0o211:"MOVNI",0o213:"MOVNS",0o215:"MOVMI",
       0o260:"PUSHJ",0o261:"PUSH",0o262:"POP",0o263:"POPJ",0o254:"JRST",
       0o255:"JFCL",0o240:"ASH",0o241:"ROT",0o242:"LSH",0o270:"ADD",
       0o271:"ADDI",0o272:"ADDM",0o273:"ADDB",0o274:"SUB",0o275:"SUBI",
       0o276:"SUBM",0o250:"EXCH",0o300:"CAI",0o301:"CAIL",0o302:"CAIE",
       0o303:"CAILE",0o304:"CAIA",0o305:"CAIGE",0o306:"CAIN",0o307:"CAIG",
       0o310:"CAM",0o311:"CAML",0o312:"CAME",0o313:"CAMLE",0o314:"CAMA",
       0o315:"CAMGE",0o316:"CAMN",0o317:"CAMG",0o320:"JUMP",0o321:"JUMPL",
       0o322:"JUMPE",0o323:"JUMPLE",0o324:"JUMPA",0o325:"JUMPGE",
       0o326:"JUMPN",0o327:"JUMPG",0o330:"SKIP",0o331:"SKIPL",0o332:"SKIPE",
       0o333:"SKIPLE",0o334:"SKIPA",0o335:"SKIPGE",0o336:"SKIPN",
       0o337:"SKIPG",0o340:"AOJ",0o344:"AOJA",0o350:"AOS",0o360:"SOJ",
       0o370:"SOS",0o400:"SETZ",0o402:"SETZM",0o474:"SETO",0o476:"SETOM",
       0o500:"HLL",0o502:"HLLM",0o504:"HRL",0o510:"HLLZ",0o514:"HRLZ",
       0o515:"HRLZI",0o516:"HRLZM",0o520:"HLLO",0o530:"HLLE",0o540:"HRR",
       0o541:"HRRI",0o542:"HRRM",0o544:"HLR",0o550:"HRRZ",0o551:"HRRZI",
       0o552:"HRRZM",0o554:"HLRZ",0o555:"HLRZI",0o560:"HRRO",0o564:"HLRO",
       0o570:"HRRE",0o574:"HLRE",0o135:"LDB",0o137:"DPB",0o133:"IBP",
       0o134:"ILDB",0o136:"IDPB",0o251:"BLT",0o252:"AOBJP",0o253:"AOBJN",
       0o264:"JSR",0o265:"JSP",0o266:"JSA",0o267:"JRA",0o606:"TRNN",
       0o602:"TRNE",0o632:"TRZE",0o620:"TRZ",0o660:"TRO",0o661:"TLO",
       0o621:"TLZ",0o607:"TLNN",0o603:"TLNE"}
ACN = {0o11:"AB",0o12:"TB",0o13:"TP",0o14:"FRM",0o15:"M",0o16:"R",0o17:"P"}
for i in range(0, 40):
    w = ws[i]
    op=(w>>27)&0o777; ac=(w>>23)&0o17; ind=(w>>22)&1; idx=(w>>18)&0o17; e=w&0o777777
    idxs = "(%s)" % ACN.get(idx, "%o" % idx) if idx else ""
    tgt = rev.get(e, "")
    if not tgt and 1765 <= (e - 0o10000) and op in (0o254, 0o260, 0o320, 0o321,
            0o322, 0o323, 0o324, 0o325, 0o326, 0o327, 0o302, 0o306):
        tgt = "blk+%d" % (e - 0o10000)
    print("%4d(%05o) %-6s %o,%s%o%s %s" % (i, 0o10000+i,
          OPS.get(op, "op%03o" % op), ac, "@" if ind else "", e, idxs, tgt))
