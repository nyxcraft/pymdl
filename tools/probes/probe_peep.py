import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
for expr in ('<SET PEEP!-PEEPH!-PACKAGE <>>', '<SET PEEP!-PEEPH <>>'):
    try:
        print(expr, "=>", pymdl.unparse(ev(expr, 60))); break
    except Exception as e:
        print(expr, "!!", type(e).__name__, str(e)[:70])
for name, src in EC.SAMPLES:
    EC.compile_function(ip, ev, name, src)
