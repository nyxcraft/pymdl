import sys, os, io, signal, inspect
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
from pymdl import eval as _ev
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
src = inspect.getsource(_ev)
# wrap the raiser by patching MDLError creation is messy; instead trace evaluate
orig = _ev._eval_segment if hasattr(_ev, "_eval_segment") else None
print("has _eval_segment:", orig is not None)
import re
print(open("src/pymdl/eval.py").read().splitlines()[175:190])
