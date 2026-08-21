"""PACKAGE "COMPILE" -- the compiler (env-manual ch5.1).

The compiler is the ERA'S OWN: the vendored ncompi binaries
(src/pymdl/mdl/compiler/, staged and loaded by tools/era_compiler.py)
running in a companion session, built lazily on first use -- the way
PCOMP took its minutes to come up.  COMPILE and FILE-COMPILE hand
FUNCTIONs across, the era compiler emits real PDP-10 code, GROUP-DUMP
writes the output NBIN (ch19.8 binary portions), and the output loads
into any session and runs on the in-process machine.  ch5.1.1's flow is
kept exactly: call-graph ordering (leaves first), a RECORD file,
failures left unchanged in the output, STATUS reporting progress.

Like the real compiler (a separately-loaded MDL), none of this exists
until <USE "COMPILE">; and since ENTRYs live on the package OBLIST, the
corpus's compile-vs-interpret gate <LOOKUP "COMPILE" <ROOT>> stays FALSE
even then.  The companion session is one per process and accumulates
code-region and heap use across compilations, as one PCOMP job did.
"""
import os
import re
import sys
import time

PACKAGE = "COMPILE"
ENTRIES = ["COMPILE", "COMPILE-GROUP", "FILE-COMPILE", "FCOMP", "STATUS"]
RENTRIES = []
AUTOLOAD = False        # explicit <USE "COMPILE"> only -- the real compiler was a
                        # separately-loaded MDL, never reachable by dynamic loading


def _fn_names(text):
    return re.findall(r'<DEFINE\s+([A-Z0-9?!\-\.]+)', text)


def _calls(body_text, names):
    toks = set(re.findall(r"[A-Z0-9?!\-\.]+", body_text))
    return {n for n in names if n in toks}


def _pcomp():
    """The one era-compiler session of this process, booted on first use.
    Returns (interp, era_compiler_module, COMPILE-applicable, staged-root)."""
    import pymdl
    s = getattr(pymdl, "_pcomp_session", None)
    if s is not None:
        return s
    repo = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(pymdl.__file__))))
    tools = os.path.join(repo, "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import era_compiler as EC
    from pymdl import eval as _ev
    from pymdl.reader import Reader
    root = os.environ.get("PYMDL_PCOMP_ROOT", "/tmp/pymdl-pcomp")
    mk = os.path.join(root, "ccmode")
    # The marker records the SOURCE the root was staged from, not just the
    # mode.  Without that a staged root outlives a move of the vendored tree
    # and the session fails far away with PURE-CODE-NOT-FOUND -- which is
    # exactly what happened when the era material moved to tests/data/pdp10/.
    want = "RAW " + os.path.abspath(getattr(EC, "CORPUS", ""))
    try:
        have = open(mk).read().strip() if os.path.isfile(mk) else ""
    except OSError:
        have = ""
    if have != want:
        prev = os.environ.get("EC_RAW")
        os.environ["EC_RAW"] = "1"
        try:
            EC.stage(root)
            EC.stage_fbins(root)
            with open(mk, "w") as fh:
                fh.write(want)
        finally:
            if prev is None:
                os.environ.pop("EC_RAW", None)
            else:
                os.environ["EC_RAW"] = prev
    ip, _ev_fn = EC.load(root, verbose=False)
    ip._pdp10_budget = 3_000_000_000
    for form in ('<SET REDEFINE T>', '<USE "GRLOAD">'):
        try:
            _ev.evaluate(ip, Reader(form, ip).read())
        except Exception:
            pass
    comp = ip.gval("COMPILE", ip.oblists["ROOT"].table["COMPILE"].oblist)
    pymdl._pcomp_session = (ip, EC, comp, root)
    return pymdl._pcomp_session


def _in_session(sip, text, secs=600):
    """Evaluate one form (text) in the compiler session; unparse the value."""
    import io
    import signal
    from pymdl import eval as _ev
    from pymdl.reader import Reader
    from pymdl.printer import unparse
    sip.out = io.StringIO()
    signal.alarm(secs)
    try:
        return unparse(_ev.evaluate(sip, Reader(text, sip).read()))
    finally:
        signal.alarm(0)


def _session_atom(sip, name):
    for obl in ("INITIAL", "ROOT"):
        a = sip.oblists[obl].table.get(name)
        if a is not None:
            return a
    return None


def _compile_in_session(sip, comp, name, secs=900):
    """Apply the era COMPILE to the session's atom *name*; the atom's GVAL
    becomes the real RSUBR.  Raises on a failed compilation."""
    import io
    import signal
    from pymdl import eval as _ev
    atom = _session_atom(sip, name)
    if atom is None:
        raise LookupError("no such FUNCTION in the compiler session: " + name)
    sip.out = io.StringIO()
    signal.alarm(secs)
    try:
        _ev.apply_evaluated(sip, comp, [atom])
    finally:
        signal.alarm(0)
    return sip.gval(atom.name, atom.oblist)


def register(interp):
    import pymdl.types as T
    from pymdl.env import MDLError
    from pymdl import eval as _ev
    from pymdl.printer import unparse
    from pymdl.pymaclib import define_entry

    def _st(interp):
        return interp.__dict__.setdefault(
            "_compile_status", {"group": None, "current": None, "done": 0,
                                "total": 0, "t0": None, "cpu0": None})

    def compile_(interp, args):
        """<COMPILE source [output-chan]> -- compile one FUNCTION (or a LIST
        of them) with the era compiler and print the generated RSUBR on the
        channel (ch5.1.1: 'used primarily for compiler debugging')."""
        if not args:
            raise MDLError("COMPILE needs a FUNCTION or LIST", *args)
        src, chan = args[0], (args[1] if len(args) > 1 else None)
        fns = (list(src.items) if getattr(src, "primtype", None) == "LIST"
               else [src])
        sip, _EC, comp, _root = _pcomp()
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
            if getattr(f, "type_name", None) != "FUNCTION":
                raise MDLError("COMPILE: not a FUNCTION", name)
            body = " ".join(unparse(it) for it in f.items)
            _in_session(sip, "<DEFINE %s %s>" % (name.name, body))
            out = _compile_in_session(sip, comp, name.name)
            from pymdl.subrs.io import _emit
            _emit(interp, unparse(out) + "\n", chan)
        return out if out is not None else T.False_()

    def file_compile(interp, args):
        """<FILE-COMPILE input [output]> (ch5.1.1) -- GROUP-LOAD the input in
        the compiler session, compile its FUNCTIONs leaves-first with the era
        compiler, and GROUP-DUMP an output NBIN identical to the input except
        each compiled <DEFINE ...> becomes <SETG name '#RSUBR ...> with a real
        binary portion; failures stay unchanged.  Messages go to a RECORD
        file; STATUS reports progress."""
        if not args or not isinstance(args[0], T.String):
            raise MDLError("FILE-COMPILE needs an input file STRING")
        inname = args[0].value
        root = getattr(interp, "_file_root", None) or "."
        inpath = inname if os.path.isabs(inname) else os.path.join(root, inname)
        text = open(inpath, encoding="latin-1").read().replace("\x00", "")
        base = os.path.splitext(os.path.basename(inpath))[0]
        group = re.sub(r"[^A-Z0-9-]", "-", base.upper()) or "GROUP"
        outname = (args[1].value if len(args) > 1 and isinstance(args[1], T.String)
                   else base + ".nbin")
        outpath = outname if os.path.isabs(outname) else os.path.join(root, outname)
        recpath = os.path.join(os.path.dirname(outpath), base + ".record")

        sip, _EC, comp, sroot = _pcomp()
        st = _st(interp)
        st.update(group=group, current=None, done=0, t0=time.monotonic(),
                  cpu0=time.process_time())
        rec = open(recpath, "w", encoding="latin-1")
        rec.write("FILE-COMPILE %s\n" % inname)

        os.makedirs(os.path.join(sroot, "work"), exist_ok=True)
        with open(os.path.join(sroot, "work", group.lower() + ".mud"), "w",
                  encoding="latin-1") as f:
            f.write(text)
        _in_session(sip, '<GROUP-LOAD "WORK;%s MUD">' % group)

        # the documented ordering: FUNCTIONs calling no others first (ch5.1.1)
        names = _fn_names(text)
        bodies = {}
        for m in re.finditer(r'<DEFINE\s+([A-Z0-9?!\-\.]+)', text):
            nxt = text.find("<DEFINE ", m.end())
            bodies[m.group(1)] = text[m.start():nxt if nxt > 0 else len(text)]
        st["total"] = len(names)
        order, placed = [], set()
        while len(order) < len(names):
            progressed = False
            for nm in names:
                if nm in placed:
                    continue
                if _calls(bodies.get(nm, ""), set(names) - placed - {nm}) == set():
                    order.append(nm); placed.add(nm); progressed = True
            if not progressed:                 # mutual recursion: group the rest
                rest = [nm for nm in names if nm not in placed]
                order.extend(rest); placed.update(rest)
                rec.write("mutually recursive: %s\n" % " ".join(rest))
                break

        compiled = 0
        for nm in order:
            st["current"] = nm
            try:
                val = _compile_in_session(sip, comp, nm)
                if getattr(val, "type_name", None) == "RSUBR":
                    compiled += 1
                    rec.write("compiled %s\n" % nm)
                else:
                    rec.write("failed %s: no RSUBR came back\n" % nm)
            except Exception as e:
                rec.write("failed %s: %s\n"
                          % (nm, str(getattr(e, "message", e))[:60]))
            st["done"] += 1
        st["current"] = None

        _in_session(sip, '<GROUP-DUMP "WORK;%s NBIN" %s ,PRINT>' % (group, group))
        produced = os.path.join(sroot, "work", group.lower() + ".nbin")
        with open(produced, "rb") as fsrc, open(outpath, "wb") as fdst:
            fdst.write(fsrc.read())
        rec.write("done: %d of %d\n" % (compiled, st["total"]))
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
