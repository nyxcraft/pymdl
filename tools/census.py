#!/usr/bin/env python3
"""Phase-0 builtin census — FORM-head scan of the Zork MDL source.

Collects every FORM-head atom across the canonical Zork source files, subtracts
everything defined locally (DEFINE/DEFMAC/NEWTYPE/NEWSTRUC/FLAGWORD/SETG/...),
and ranks the remainder = the MDL primitives the interpreter must supply.

Expects the source clone at /home/su-nkisseberth/zork-1 (see docs/REFERENCES.md).
Run: python3 tools/census.py   (regenerates the work-list in docs/PHASE0.md §3).
"""
import re, collections, os

ZORK = "/home/su-nkisseberth/zork-1/zork"
ZORK_FILES = [
    f"{ZORK}/lcf/defs.63", f"{ZORK}/lcf/rooms.99", f"{ZORK}/dung.56",
    f"{ZORK}/lcf/act1.38", f"{ZORK}/act2.27", f"{ZORK}/lcf/act3.13",
    f"{ZORK}/lcf/np.93", f"{ZORK}/lcf/makstr.7",
]
LSRTNS = "/home/su-nkisseberth/muddle/<mdllib>/lsrtns.mud.20"
ATOM = r"[A-Za-z0-9?=!*$+\-/&|^~_:@.]+"

def blank_strings(s):
    out=[]; i=0; n=len(s)
    while i<n:
        c=s[i]
        if c=='"':
            j=i+1
            while j<n:
                if s[j]=='\\': j+=2; continue
                if s[j]=='"': break
                j+=1
            out.append(' '); i=j+1; continue
        out.append(c); i+=1
    return ''.join(out)

def match_angle(s, start):
    """start points at a '<'; return index just past the matching '>'."""
    depth=0; i=start; n=len(s)
    while i<n:
        c=s[i]
        if c=='<': depth+=1
        elif c=='>':
            depth-=1
            if depth==0: return i+1
        i+=1
    return n

def collect(path):
    raw=open(path,encoding="latin-1").read()
    clean=blank_strings(raw)
    heads=collections.Counter()
    for m in re.finditer(r"<\s*("+ATOM+r")", clean):
        heads[m.group(1)]+=1
    defined=set()
    for pat in [r"<DEFINE\s+("+ATOM+")", r"<DEFMAC\s+("+ATOM+")",
                r"<DEFINE20\s+("+ATOM+")", r"<NEWTYPE\s+("+ATOM+")",
                r"<GDECL\s*\(\s*("+ATOM+")", r"<SETG\s+("+ATOM+")",
                r"<PSETG\s+("+ATOM+")", r"<MSETG\s+("+ATOM+")",
                r"<MANIFEST\s+("+ATOM+")"]:
        for m in re.finditer(pat, clean): defined.add(m.group(1))
    # NEWSTRUC with balanced bracket body
    for m in re.finditer(r"<NEWSTRUC\s+("+ATOM+r")\s+("+ATOM+r")", clean):
        name=m.group(1); defined.add(name)
        end=match_angle(clean, m.start())
        body=clean[m.end():end]
        # fields: NAME  TYPEDECL pairs; grab first atom of each logical line
        for line in body.splitlines():
            line=line.strip()
            t=re.match(r"("+ATOM+r")", line)
            if t and not t.group(1).startswith(('<','>')):
                defined.add(t.group(1))
    # FLAGWORD names
    for m in re.finditer(r"<FLAGWORD\b", clean):
        end=match_angle(clean, m.start())
        for t in re.findall(ATOM, clean[m.start():end]):
            defined.add(t)
    return heads, defined

zh=collections.Counter(); zdef=set()
for f in ZORK_FILES:
    h,d=collect(f); zh.update(h); zdef|=d
lh,ldef=collect(LSRTNS)

# names LSRTNS provides (defined there)
lsrtns_provides=ldef
# MDL primitive list is small/known-ish; we just bucket by source of definition.
OPCODES=set("""JRST PUSHJ PUSH POP MOVSI MOVEI MOVEM MOVE MOVN MOVNS HRLI HRRZ HLRZ
HRRZS HLRE CAIN CAIE CAIL CAILE IDIVI IDIV ILDB LDB IBP DPB JFCL SKIPL SKIPE SKIPN
SKIPG ADJSP DPUSH ADDI SUBI ADD SUB AOBJ AOBJN JUMPE JUMPN JUMPL JUMPG SOJG AOJ
ROOT RGLOC TYPE-WORD TYPE-CODE GETYP GETBITS PUTBITS BITS FIELD MOVNI HRROI ANDB
ORB XORB EQVB LSH ASH ROT TLNN TRNN TLO TRO CONO CONI DATAI HRRI HRLZI""".split())

zbuiltins=collections.Counter()
for a,c in zh.items():
    if a in zdef: continue
    if re.fullmatch(r"[-+]?[0-9]+\.?", a): continue
    zbuiltins[a]=c

# classify
mdl_prim=collections.Counter(); via_lsrtns=collections.Counter(); opcode=collections.Counter(); unknown=collections.Counter()
for a,c in zbuiltins.items():
    if a in OPCODES: opcode[a]=c
    elif a in lsrtns_provides: via_lsrtns[a]=c
    else: mdl_prim[a]=c

print(f"Zork distinct heads: {len(zh)}; locally defined: {len(zdef)}")
print(f"Zork undefined heads: {len(zbuiltins)}")
print(f"  -> provided by LSRTNS: {len(via_lsrtns)}")
print(f"  -> PDP-10 opcodes (asm): {len(opcode)}")
print(f"  -> true MDL-primitive candidates: {len(mdl_prim)}")
print()
print("="*60)
print("MDL PRIMITIVE work-list (what the interpreter must implement)")
print("="*60)
for a,c in mdl_prim.most_common():
    print(f"{c:5d}  {a}")
print()
print("="*60)
print("Provided by LSRTNS library (load LSRTNS, or reimplement)")
print("="*60)
for a,c in via_lsrtns.most_common():
    print(f"{c:5d}  {a}")
print()
print("LSRTNS itself uses these PDP-10 opcodes (needs MDL assembler if loaded as source):")
lop=[a for a in lh if a in OPCODES]
print("  ", " ".join(sorted(lop)))
