import sys, os, io
sys.path.insert(0, os.path.expanduser("~/pymdl/src"))
sys.path.insert(0, os.path.expanduser("~/pymdl/tools"))
import era_compiler as EC, pymdl
EC.stage("/tmp/pymdl-era-compiler")
ip, ev = EC.load("/tmp/pymdl-era-compiler")
MORE = (
  ("SQ",    '<DEFINE SQ (X) #DECL ((VALUE) FIX (X) FIX) <* .X .X>>', '<SQ 7>', '49'),
  ("MAX2",  '<DEFINE MAX2 (X Y) #DECL ((VALUE) FIX (X Y) FIX) <COND (<G? .X .Y> .X) (ELSE .Y)>>',
             '<MAX2 3 9>', '9'),
  ("CNTDN", '<DEFINE CNTDN (N) #DECL ((VALUE) FIX (N) FIX) '
            '<REPEAT ((I .N) (C 0)) <COND (<L? .I 1> <RETURN .C>)> '
            '<SET C <+ .C .I>> <SET I <- .I 1>>>>', '<CNTDN 4>', '10'),
  ("FACT",  '<DEFINE FACT (N) #DECL ((VALUE) FIX (N) FIX) '
            '<COND (<L? .N 2> 1) (ELSE <* .N <FACT <- .N 1>>>)>>', '<FACT 5>', '120'),
  ("STRLEN",'<DEFINE STRLEN (S) #DECL ((VALUE) FIX (S) STRING) <LENGTH .S>>',
             '<STRLEN "hello">', '5'),
  ("LSTSUM",'<DEFINE LSTSUM (L) #DECL ((VALUE) FIX (L) <LIST [REST FIX]>) '
            '<REPEAT ((P .L) (S 0)) <COND (<EMPTY? .P> <RETURN .S>)> '
            '<SET S <+ .S <1 .P>>> <SET P <REST .P>>>>', "<LSTSUM '(1 2 3 4)>", '10'),
)
ok = 0
for name, src, call, want in MORE:
    r, v = EC.compile_function(ip, ev, name, src, verbose=False)
    ty = getattr(v, "type_name", "?")
    if ty == "RSUBR":
        good = EC.run_compiled(ip, name, call, want, verbose=False)
        ip.out = io.StringIO()
        try:
            from pymdl import eval as _ev
            from pymdl.reader import Reader
            got = pymdl.unparse(_ev.evaluate(ip, Reader(call, ip).read()))
        except Exception as e:
            got = "%s: %s" % (type(e).__name__, str(e)[:52])
        print("  %-7s RSUBR   %-22s -> %-14s %s" % (name, call, got, "OK" if got == want else "want "+want))
        ok += (got == want)
    else:
        print("  %-7s %-8s %s" % (name, ty, r[:56]))
print("ran correctly: %d/%d" % (ok, len(MORE)))
