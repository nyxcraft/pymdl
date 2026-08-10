import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
ev('<SET PEEP!-PEEPH!-PACKAGE <>>')
for name, src in EC.SAMPLES[:2]:
    EC.compile_function(ip, ev, name, src)
def p(s):
    ip.out = io.StringIO()
    try: return pymdl.unparse(_ev.evaluate(ip, Reader(s, ip).read()))
    except Exception as e: return "!! %s: %s" % (type(e).__name__, str(e)[:100])
print()
for s in ['<TYPE ,ONE>', '<ONE>', '<TYPE ,IDFIX>', '<IDFIX 5>', '<IDFIX 42>']:
    print("%-16s ==> %s" % (s, p(s)))
