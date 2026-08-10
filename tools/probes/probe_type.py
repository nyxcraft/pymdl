import sys, os, io, signal
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
from pymdl.reader import Reader
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
def p(s):
    ip.out = io.StringIO()
    try:
        signal.alarm(60)
        return pymdl.unparse(_ev.evaluate(ip, Reader(s, ip).read()))
    except Exception as e: return "!! %s: %s" % (type(e).__name__, str(e)[:60])
    finally: signal.alarm(0)
src = ('<DEFINE KIND (X) #DECL ((VALUE) STRING) '
       '<COND (<TYPE? .X FIX> "fix") (<TYPE? .X STRING> "str") '
       '(<TYPE? .X LIST> "list") (ELSE "other")>>')
EC.compile_function(ip, ev, "KIND", src, verbose=False)
for call, want in (('<KIND 5>', '"fix"'), ('<KIND "q">', '"str"'),
                   ("<KIND '(1)>", '"list"'), ('<KIND T>', '"other"')):
    got = p(call)
    print("  %-14s -> %-10s %s" % (call, got, "OK" if got == want else "want " + want))
print()
print("<TYPE-C FIX>    =", p('<CHTYPE <TYPE-C FIX> FIX>'))
print("<TYPE-C STRING> =", p('<CHTYPE <TYPE-C STRING> FIX>'))
print("<TYPE-C LIST>   =", p('<CHTYPE <TYPE-C LIST> FIX>'))
print("(era TYPMAK: FIX 1, CHSTR/STRING 38, LIST 11)")
