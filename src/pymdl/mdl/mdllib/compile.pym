"""PACKAGE "COMPILE" -- the compiler interface (env-manual ch5.1).

pymdl generates no PDP-10 code; its compiled form is the one ch19 already
establishes: an RSUBR whose code slot holds an applicable substitute.  This
package provides the documented ch5.1.1 interface over that form -- COMPILE
wraps a FUNCTION into its RSUBR counterpart, FILE-COMPILE transforms a whole
file (call-graph ordered, RECORD file, failures left unchanged), FCOMP drives
FILE-COMPILE from a plan, and STATUS reports a running compilation -- with no
speed change: the RSUBR's code is the interpreted FUNCTION.

Like the real compiler (a separately-loaded MDL), none of this exists until
<USE "COMPILE">; and since ENTRYs live on the package OBLIST, the corpus's
compile-vs-interpret gate <LOOKUP "COMPILE" <ROOT>> stays FALSE even then.
"""
import os
import re
import time

PACKAGE = "COMPILE"
ENTRIES = ["COMPILE", "COMPILE-GROUP", "FILE-COMPILE", "FCOMP", "STATUS"]
RENTRIES = []
AUTOLOAD = False        # explicit <USE "COMPILE"> only -- the real compiler was a
                        # separately-loaded MDL, never reachable by dynamic loading


def _rsubr_for(interp, name_atom, fn):
    """The compiled counterpart of *fn*: #RSUBR [code name decl] with the
    (applicable) FUNCTION as the code slot -- ch19's substitute model."""
    import pymdl.types as T
    decl = next((b for b in getattr(fn, "items", [])
                 if getattr(b, "type_name", None) == "DECL"), T.False_())
    return T.Vector([fn, name_atom, decl]).chtype("RSUBR")


def _fn_names(text):
    return re.findall(r'<DEFINE\s+([A-Z0-9?!\-\.]+)', text)


def _calls(body_text, names):
    toks = set(re.findall(r"[A-Z0-9?!\-\.]+", body_text))
    return {n for n in names if n in toks}


def register(interp):
    import pymdl.types as T
    from pymdl.env import MDLError
    from pymdl.reader import Reader
    from pymdl import eval as _ev
    from pymdl.printer import unparse
    from pymdl.pymaclib import define_entry

    def _st(interp):
        return interp.__dict__.setdefault(
            "_compile_status", {"group": None, "current": None, "done": 0,
                                "total": 0, "t0": None, "cpu0": None})

    def compile_(interp, args):
        """<COMPILE source [output-chan]> -- compile one FUNCTION (or a LIST of
        them, the mutually-recursive case) and print the generated RSUBR(s) on
        the channel (ch5.1.1)."""
        if not args:
            raise MDLError("COMPILE needs a FUNCTION or LIST", *args)
        src, chan = args[0], (args[1] if len(args) > 1 else None)
        fns = (list(src.items) if getattr(src, "primtype", None) == "LIST"
               else [src])
        out = None
        for f in fns:
            if isinstance(f, T.Atom):
                name, f = f, interp.gval(f.name, f.oblist)
            else:
                name = next((b for b in getattr(f, "items", [])
                             if isinstance(b, T.Atom)), T.Atom("ANONYMOUS"))
                name = getattr(f, "_defname", None) or name
            if not isinstance(name, T.Atom):
                name = T.Atom(str(name))
            out = _rsubr_for(interp, name, f)
            from pymdl.subrs.io import _emit
            _emit(interp, unparse(out) + "\n", chan)
        return out if out is not None else T.False_()

    def file_compile(interp, args):
        """<FILE-COMPILE input [output]> (ch5.1.1) -- read the input file,
        call-graph-order its FUNCTIONs (leaves first), compile each, and write
        an output file identical to the input except every <DEFINE ...> is
        replaced by <SETG name rsubr>; a FUNCTION that fails to compile is left
        unchanged.  Messages go to a RECORD file; STATUS reports progress."""
        if not args or not isinstance(args[0], T.String):
            raise MDLError("FILE-COMPILE needs an input file STRING")
        inname = args[0].value
        root = getattr(interp, "_file_root", None) or "."
        inpath = inname if os.path.isabs(inname) else os.path.join(root, inname)
        text = open(inpath, encoding="latin-1").read().replace("\x00", "")
        base = os.path.splitext(os.path.basename(inpath))[0]
        outname = (args[1].value if len(args) > 1 and isinstance(args[1], T.String)
                   else base + ".nbin")
        outpath = outname if os.path.isabs(outname) else os.path.join(root, outname)
        recpath = os.path.join(os.path.dirname(outpath), base + ".record")

        st = _st(interp)
        st.update(group=base.upper(), current=None, done=0, t0=time.monotonic(),
                  cpu0=time.process_time())
        rec = open(recpath, "w", encoding="latin-1")
        rec.write("FILE-COMPILE %s\n" % inname)

        # read the top-level forms, keeping each form's source text
        forms, r, n = [], Reader(text, interp), len(text)
        while True:
            try:
                r._skip_ws()
            except Exception:
                break
            if r.i >= n:
                break
            start = r.i
            try:
                obj = r.read()
            except Exception:
                nxt = text.find("\n<", start + 1)
                if nxt < 0:
                    break
                r.i = nxt + 1
                continue
            forms.append((obj, text[start:r.i]))

        def head(o):
            return (o.nth(1).name if (isinstance(o, T.Form) and o.length() >= 2
                                      and isinstance(o.nth(1), T.Atom)) else None)

        defines = {o.nth(2).name: (o, src) for o, src in forms
                   if head(o) == "DEFINE" and isinstance(o.nth(2), T.Atom)}
        st["total"] = len(defines)

        # the documented ordering: FUNCTIONs calling no others first (ch5.1.1)
        names = list(defines)
        order, placed = [], set()
        while len(order) < len(names):
            progressed = False
            for nm in names:
                if nm in placed:
                    continue
                if _calls(defines[nm][1], set(names) - placed - {nm}) == set():
                    order.append(nm); placed.add(nm); progressed = True
            if not progressed:                     # mutual recursion: group the rest
                rest = [nm for nm in names if nm not in placed]
                order.extend(rest); placed.update(rest)
                rec.write("mutually recursive: %s\n" % " ".join(rest))
                break

        compiled = {}
        from pymdl.env import redefine_allowed
        with redefine_allowed(interp):             # a compilation redefines freely
            for nm in order:
                st["current"] = nm
                obj, _src = defines[nm]
                try:
                    _ev.evaluate(interp, obj)      # define it, then wrap it
                    val = interp.gval(nm, defines[nm][0].nth(2).oblist)
                    compiled[nm] = _rsubr_for(interp, defines[nm][0].nth(2), val)
                    rec.write("compiled %s\n" % nm)
                except Exception as e:
                    rec.write("failed %s: %s\n"
                              % (nm, str(getattr(e, "message", e))[:60]))
                st["done"] += 1
        st["current"] = None

        with open(outpath, "w", encoding="latin-1") as f:
            for obj, src in forms:
                nm = o_nm = (obj.nth(2).name if head(obj) == "DEFINE"
                             and isinstance(obj.nth(2), T.Atom) else None)
                if nm is not None and nm in compiled:
                    f.write("<SETG %s %s>\n" % (nm, unparse(compiled[nm])))
                else:
                    f.write(src.rstrip("\n") + "\n")   # unchanged (incl. failures)
        rec.write("done: %d of %d\n" % (len(compiled), st["total"]))
        rec.close()
        return T.String(outname)

    def fcomp(interp, args):
        """<FCOMP %.INCHAN input output> -- the plan-file driver: passes the
        specification to FILE-COMPILE (ch5.1.1)."""
        rest = [a for a in args if isinstance(a, T.String)]
        if not rest:
            raise MDLError("FCOMP needs an input file")
        return file_compile(interp, [T.String(s.value) for s in rest])

    def status(interp, args):
        """<STATUS> -- how far the compilation has progressed: the group, the
        FUNCTION being worked on, how many remain, and the accumulated real and
        cpu time (ch5.1.1)."""
        st = _st(interp)
        out = getattr(interp, "out", None)
        w = out.write if out is not None else (lambda s: None)
        if st["t0"] is None:
            w("No compilation.\n")
            return T.False_()
        real = time.monotonic() - st["t0"]
        cpu = time.process_time() - st["cpu0"]
        w("Group: %s\n" % st["group"])
        if st["current"]:
            w("Compiling: %s (%d of %d)\n"
              % (st["current"], st["done"] + 1, st["total"]))
        else:
            w("Compiled %d of %d\n" % (st["done"], st["total"]))
        w("Real time: %.1f  CPU time: %.1f\n" % (real, cpu))
        return T.Atom("T")

    define_entry(interp, "COMPILE", compile_)
    define_entry(interp, "COMPILE-GROUP", compile_)
    define_entry(interp, "FILE-COMPILE", file_compile)
    define_entry(interp, "FCOMP", fcomp)
    define_entry(interp, "STATUS", status)
