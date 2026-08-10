import sys, os, io, re
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
src = open("/tmp/pymdl-era-compiler/compil/compdec.mud", encoding="latin-1").read()
forms = re.findall(r'<ENTRY\s+([^>]*)>', src)
print("ENTRY forms in compdec.mud:", len(forms))
names = []
for f in forms:
    names += f.split()
print("total names:", len(names))
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ent = ip.oblists.get("COMPDEC"); internal = ip.oblists.get("ICOMPDEC")
on_entry = [n for n in names if n in getattr(ent, "table", {})]
on_int  = [n for n in names if n not in getattr(ent, "table", {})
           and n in getattr(internal, "table", {})]
missing = [n for n in names if n not in getattr(ent, "table", {})
           and n not in getattr(internal, "table", {})]
print("on COMPDEC (entry): %d   only ICOMPDEC: %d   neither: %d"
      % (len(on_entry), len(on_int), len(missing)))
print("first few stuck internal:", on_int[:12])
if on_int:
    idx = names.index(on_int[0])
    print("first stuck is name #%d of %d; the one before it: %s" % (idx, len(names), names[idx-1] if idx else "-"))
