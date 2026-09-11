"""PACKAGE "COMPILE" -- the compiler (env-manual ch5.1).

**The default compiler is NATIVE**: `pymdl.pycomp` turns each FUNCTION into
Python, and FILE-COMPILE writes a Python OBJECT FILE beside the source -- the
generated code as text, plus its constant table and #DECL patterns as MDL text
that is re-read on load.  Nothing here needs the PDP-10 emulator, and nothing
here reads from `tools/` or `tests/`: a package must not depend on the
development tree it happens to live in.

ch5.1.1's flow is kept whichever compiler runs: call-graph ordering (leaves
first), a RECORD file, failures left unchanged in the output, STATUS reporting
progress.

WHICH COMPILER RUNS IS A SWITCH, in GROUP-DUMP's own idiom -- an OPTIONAL
argument, else a GVAL:

    <FILE-COMPILE "prog.mud">                 the default
    <FILE-COMPILE "prog.mud" "out.nbin" ERA>  this call only
    <COMPILE FOO <> ERA>                      likewise, for one FUNCTION
    <SETG COMPILER ERA>                       every call after it

and with nothing said, ERA when PYMDL_ERA_COMPILER points at a checkout's
`tools/` directory and NATIVE otherwise -- which is what that variable meant
before the switch existed, so the compiler gates and test_compile_package are
unaffected.  The era path drives the authentic ncompi binaries in a companion
session and GROUP-DUMPs a real NBIN.  It is not the unconditional default
because it requires era material this package does not ship.

`<PYCOMPILE FOO>` is always native and never consults the switch.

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
AUTOLOAD = False  # explicit <USE "COMPILE"> only -- the real compiler was a
# separately-loaded MDL, never reachable by dynamic loading


def _fn_names(text):
    return re.findall(r"<DEFINE\s+([A-Z0-9?!\-\.]+)", text)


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
    # OPT-IN, and never by guessing at the repo layout: a package that reaches
    # into tools/ or tests/ is depending on a development tree it has no right
    # to assume.  PYMDL_ERA_COMPILER names the directory holding
    # era_compiler.py; without it the era path is simply unavailable and the
    # native compiler serves.
    tools = os.environ.get("PYMDL_ERA_COMPILER")
    if not tools or not os.path.isfile(os.path.join(tools, "era_compiler.py")):
        raise RuntimeError(
            "the era compiler is not available (set PYMDL_ERA_COMPILER to a "
            "directory holding era_compiler.py); the native compiler is used "
            "by default"
        )
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import era_compiler as EC

    from pymdl import eval as _ev
    from pymdl.reader import Reader

    root = os.environ.get("PYMDL_PCOMP_ROOT", "/tmp/pymdl-pcomp")
    # TWO MODES.
    #
    #   RAW (default)  stage the era FBINs and run them -- the authentic path,
    #                  which is what this door exists for.
    #   SOURCE         stage MDL instead: the same compiler, with nothing
    #                  PDP-10 underneath it.  PYMDL_ERA_SOURCE=1 asks for it
    #                  (EC_SOURCE, the gate's own spelling, is honoured too).
    #                  PYMDL_NO_PDP10 implies it, since RAW cannot even load
    #                  with the emulator refused.  That frees the COMPILER,
    #                  not its OUTPUT: code generation still emits PDP-10
    #                  words, so applying the result goes through
    #                  execute_rsubr either way.
    #
    # ALWAYS STAGE FRESH.  A staged root is single-use: the load WRITES into
    # it -- compil/sbrnam.nbin is the compiler's own output, and era_compiler
    # keeps its own mode marker at root/ccmode -- so a reused root loads the
    # last run's leavings and fails far away, with NON-APPLICABLE-TYPE or a
    # COMPILE that was never defined.  There used to be a marker here to reuse
    # roots across sessions; it produced FOUR false measurements in one day,
    # each looking exactly like the change under test, and it was saving
    # 0.14 seconds.  Staging is cheap; correctness is not.
    src = (
        os.environ.get("PYMDL_ERA_SOURCE")
        or os.environ.get("EC_SOURCE")
        or ("all" if os.environ.get("PYMDL_NO_PDP10") else "")
    )
    if src == "1":
        src = "all"
    # The mode has to be in the ENVIRONMENT for staging AND loading alike:
    # era_compiler reads EC_SOURCE in three places, one of them inside load().
    _prev = {k: os.environ.get(k) for k in ("EC_RAW", "EC_SOURCE")}
    if src:
        os.environ["EC_SOURCE"] = src
        os.environ.pop("EC_RAW", None)
    else:
        os.environ["EC_RAW"] = "1"
    try:
        EC.stage(root)
        if not src:
            EC.stage_fbins(root)  # SOURCE mode wants the MDL left alone
        ip, _ev_fn = EC.load(root, verbose=bool(os.environ.get("PYMDL_ERA_VERBOSE")))
    finally:
        for k, v in _prev.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    ip._pdp10_budget = 3_000_000_000
    # GRAB COMPILE FIRST.  Both era load shapes end by moving it to ROOT, so
    # that is where to look -- but the lookup has to happen before anything
    # else USEs a package, because a USE can put another oblist carrying its
    # own unassigned COMPILE ahead of ROOT on the path.  In SOURCE mode
    # <USE "GRLOAD"> does exactly that, and the session then fails with
    # GVAL-of-unassigned-COMPILE while the value sits one oblist away.
    try:
        comp = ip.gval("COMPILE", ip.oblists["ROOT"].table["COMPILE"].oblist)
    except Exception:
        try:
            comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())
        except Exception:
            where = ", ".join(
                "%s=%s" % (nm, ip.gassigned(a.name, a.oblist))
                for nm, ob in ip.oblists.items()
                for a in [getattr(ob, "table", {}).get("COMPILE")]
                if a
            )
            raise RuntimeError(
                "the era compiler session loaded but COMPILE is not assigned "
                "(found on: %s) -- the load did not get far enough to define "
                "the driver" % (where or "no oblist")
            )
    for form in ("<SET REDEFINE T>", '<USE "GRLOAD">'):
        try:
            _ev.evaluate(ip, Reader(form, ip).read())
        except Exception:
            pass
    pymdl._pcomp_session = (ip, EC, comp, root)
    return pymdl._pcomp_session


def _in_session(sip, text, secs=600):
    """Evaluate one form (text) in the compiler session; unparse the value."""
    import io
    import signal

    from pymdl import eval as _ev
    from pymdl.printer import unparse
    from pymdl.reader import Reader

    sip.out = io.StringIO()
    signal.alarm(secs)
    try:
        return unparse(_ev.evaluate(sip, Reader(text, sip).read()))
    finally:
        signal.alarm(0)


def _session_atom(sip, name):
    """The atom the session's own <DEFINE name ...> just bound.

    READ it in the session rather than guess an oblist.  INITIAL and ROOT are
    right for a RAW session, but in SOURCE mode a package oblist sits at the
    front of the path, the DEFINE interns the name there, and a search of
    those two alone misses it -- the compile then fails "no such FUNCTION in
    the compiler session" on a FUNCTION that is plainly there."""
    import pymdl.types as T
    from pymdl.reader import Reader

    read = None
    try:
        read = Reader(name, sip).read()
        if isinstance(read, T.Atom) and sip.gassigned(read.name, read.oblist):
            return read
    except Exception:
        read = None
    for obl in ("INITIAL", "ROOT"):
        a = sip.oblists[obl].table.get(name)
        if a is not None:
            return a
    return read if isinstance(read, T.Atom) else None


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


# --- the NATIVE compiler ----------------------------------------------------

_OBJ_HEADER = """# MDL object file -- written by <FILE-COMPILE %(src)s> (native compiler).
#
# The peer of an era NBIN: what the era compiler emitted as PDP-10 words, the
# native compiler emits as Python.  Each FUNCTION below is a ch19 RSUBR whose
# code slot is a Python callable; the constants and #DECL patterns travel as
# MDL TEXT and are re-read here, because an MDL object is not a Python literal.
#
# Loaded like any sidecar: reading %(src)s runs this automatically.

def install(interp):
    from pymdl import pycomp
    from pymdl.reader import Reader

    def _r(text):
        return Reader(text, interp).read()

"""


def _obj_entry(name, src, consts, decls, unparse):
    """One compiled FUNCTION, as installable Python."""
    out = ["    # --- %s ---" % name]
    out.append("    _k = [")
    for c in consts:
        out.append("        _r(%r)," % unparse(c))
    out.append("    ]")
    out.append("    _d = {")
    for k, v in (decls or {}).items():
        out.append("        %r: _r(%r)," % (k, unparse(v)))
    out.append("    }")
    out.append("    _src = %r" % src)
    out.append(
        "    interp.setg(%r, pycomp.rsubr_from_source(interp, %r, _src, _k, _d))" % (name, name)
    )
    out.append("")
    return "\n".join(out)


def _file_compile_native(interp, T, MDLError, unparse, _ev, _st, inpath, inname, base, root, args):
    """<FILE-COMPILE> with the NATIVE compiler (ch5.1.1's flow, Python output).

    The source is loaded into a SCRATCH interpreter -- the era compiled in a
    separate PCOMP job for the same reason: compiling must not disturb the
    session asking for it.  Each FUNCTION is compiled leaves-first; a refusal
    leaves it out of the object file, which is ch5.1.1's "failures unchanged".
    """
    import pymdl
    from pymdl import pycomp

    # The default output is the SIDECAR name for this source -- <source>.py,
    # full extension and all (embed.sidecar_path), not <stem>.py.  Those are
    # different files, and the difference cost the whole point of the object
    # file: FILE-COMPILE wrote prog.py, the loader looked for prog.mud.py, and
    # <FLOAD "PROG MUD"> quietly produced interpreted FUNCTIONs while a
    # compiled object file sat beside the source, never read.  The header this
    # file writes has always said "reading %(src)s runs this automatically".
    from pymdl.subrs.embed import sidecar_path

    outname = (
        args[1].value
        if len(args) > 1 and isinstance(args[1], T.String)
        else os.path.basename(sidecar_path(inpath))
    )
    outpath = outname if os.path.isabs(outname) else os.path.join(root, outname)
    recpath = os.path.join(os.path.dirname(outpath) or ".", base + ".record")
    text = open(inpath, encoding="latin-1").read().replace("\x00", "")

    scratch = pymdl.new_interpreter()
    # the scratch load exists to hand pycomp genuine FUNCTIONs; under the
    # PYMDL_PYCOMPILE_ALL harness DEFINE would compile them first and this
    # driver would refuse its own input "not a FUNCTION"
    scratch._no_pycompile_hook = True
    # THE COMPILE-MODE GATE.  In an era compiler image FILE-COMPILE is a ROOT
    # global (pcomp.load moves COMPILE and COMPILE-GROUP to ROOT and the batch
    # driver puts FILE-COMPILE there), and a file that STARTS something when
    # loaded tests for it: DOCTOR's last form is
    #     <OR <GASSIGNED? FILE-COMPILE!-> <DOCTOR>>   ;"START IT UP."
    # -- run the session unless we are being compiled.  The scratch load IS
    # the compiler reading the file, so it says so; a session of DOCTOR
    # reading the terminal in the middle of a compile was the alternative.
    scratch.setg("FILE-COMPILE", T.Atom("T"), None)
    import io as _io

    scratch.out = _io.StringIO()
    from pymdl.reader import Reader as _R

    r = _R(text, scratch)
    while True:
        try:
            form = r.read()
        except Exception:
            break
        if form is None:
            break
        try:
            _ev.evaluate(scratch, form)
        except Exception:
            pass  # a form we cannot evaluate

    names = _fn_names(text)
    bodies = {}
    for m in re.finditer(r"<DEFINE\s+([A-Z0-9?!\-\.]+)", text):
        nxt = text.find("<DEFINE ", m.end())
        bodies[m.group(1)] = text[m.start() : nxt if nxt > 0 else len(text)]
    st = _st(interp)
    group = re.sub(r"[^A-Z0-9-]", "-", base.upper()) or "GROUP"
    st.update(
        group=group,
        current=None,
        done=0,
        total=len(names),
        t0=time.monotonic(),
        cpu0=time.process_time(),
    )

    order, placed = [], set()
    while len(order) < len(names):
        progressed = False
        for nm in names:
            if nm in placed:
                continue
            if _calls(bodies.get(nm, ""), set(names) - placed - {nm}) == set():
                order.append(nm)
                placed.add(nm)
                progressed = True
        if not progressed:
            rest = [nm for nm in names if nm not in placed]
            order.extend(rest)
            placed.update(rest)
            break

    rec = open(recpath, "w", encoding="latin-1")
    rec.write("FILE-COMPILE %s\n" % inname)
    parts, compiled = [], 0
    for nm in order:
        st["current"] = nm
        try:
            fn = scratch.gval(nm)
            res = pycomp.python_source(scratch, fn, nm)
            parts.append(_obj_entry(nm, res.src, res.consts, res.decls, unparse))
            compiled += 1
            rec.write("compiled %s\n" % nm)
        except pycomp.Unsupported as e:
            rec.write("failed %s: %s\n" % (nm, str(e)[:60]))
        except Exception as e:
            rec.write("failed %s: %s\n" % (nm, str(getattr(e, "message", e))[:60]))
        st["done"] += 1
    st["current"] = None

    with open(outpath, "w", encoding="latin-1") as f:
        f.write(_OBJ_HEADER % {"src": os.path.basename(inpath)})
        f.write("\n".join(parts) if parts else "    pass\n")
    rec.write("done: %d of %d\n" % (compiled, st["total"]))
    rec.close()
    return T.String(outname)


def _pick_compiler(interp, T, args, at):
    """Which compiler: an OPTIONAL argument, else the `COMPILER` GVAL.

    The era's own idiom -- GROUP-DUMP is `(PRINTER ,PPRINT)`, an optional
    defaulted from a GVAL -- so a caller may say which, and code that says
    nothing keeps working:

        <FILE-COMPILE "prog.mud">              the default
        <FILE-COMPILE "prog.mud" "out.nbin" ERA>   this call, era
        <SETG COMPILER ERA>                    every call after it

    Returns "ERA" or "NATIVE".  The env var PYMDL_ERA_COMPILER still says
    whether the era path is REACHABLE at all -- it names the directory holding
    era_compiler.py -- which is a different question from which is wanted.
    """
    want = None
    if len(args) > at and isinstance(args[at], T.Atom):
        want = args[at].name.upper()
    if want is None:
        try:
            g = interp.gval("COMPILER")
            if getattr(g, "type_name", None) == "ATOM":
                want = g.name.upper()
        except Exception:
            pass
    if want in ("ERA", "PDP10", "PDP-10"):
        return "ERA"
    if want in ("NATIVE", "PYCOMP", "PYTHON"):
        return "NATIVE"
    if want is not None:
        return want
    # Nothing asked.  PYMDL_ERA_COMPILER keeps meaning what it meant before
    # the switch existed: a session that points at the era compiler gets it.
    # Both compiler gates and test_compile_package depend on that, and a
    # switch that silently changed the default would have been a regression
    # dressed as a feature.
    import os as _os

    return "ERA" if _os.environ.get("PYMDL_ERA_COMPILER") else "NATIVE"


def register(interp):
    import pymdl.types as T
    from pymdl import eval as _ev
    from pymdl.env import MDLError
    from pymdl.printer import unparse
    from pymdl.pymaclib import define_entry

    def _st(interp):
        return interp.__dict__.setdefault(
            "_compile_status",
            {"group": None, "current": None, "done": 0, "total": 0, "t0": None, "cpu0": None},
        )

    def compile_(interp, args):
        """<COMPILE source [output-chan]> -- compile one FUNCTION (or a LIST
        of them) with the era compiler and print the generated RSUBR on the
        channel (ch5.1.1: 'used primarily for compiler debugging')."""
        if not args:
            raise MDLError("COMPILE needs a FUNCTION or LIST", *args)
        src, chan = args[0], (args[1] if len(args) > 1 else None)
        fns = list(src.items) if getattr(src, "primtype", None) == "LIST" else [src]
        # `<COMPILE FOO <> NATIVE>` -- same switch, same order as FILE-COMPILE
        if _pick_compiler(interp, T, args, 2) == "NATIVE":
            from pymdl import pycomp

            out = None
            for f in fns:
                if isinstance(f, T.Atom):
                    nm, fn = f, interp.gval(f.name, f.oblist)
                else:
                    nm, fn = T.Atom("ANONYMOUS"), f
                if getattr(fn, "type_name", None) != "FUNCTION":
                    kept = getattr(fn, "_pycomp_fn", None)
                    if getattr(kept, "type_name", None) == "FUNCTION":
                        fn = kept
                    else:
                        raise MDLError("COMPILE: not a FUNCTION", nm)
                from pymdl.subrs.io import _emit

                try:
                    out = pycomp.compile_function(interp, fn, nm.name)
                except pycomp.Unsupported as e:
                    # ch5.1.1: a FUNCTION that does not compile is left
                    # unchanged and the reason goes to the RECORD -- the
                    # same answer PYCOMPILE gives, not a Python exception
                    pycomp.record(interp, nm.name, False, e)
                    _emit(interp, "failed %s: %s\n" % (nm.name, e), chan)
                    out = T.False_([T.String(str(e))])
                    continue
                pycomp.record(interp, nm.name, True)
                if isinstance(f, T.Atom):
                    interp.setg(f.name, out, f.oblist)
                _emit(interp, unparse(out) + "\n", chan)
            return out if out is not None else T.False_()
        sip, _EC, comp, _root = _pcomp()
        out = None
        for f in fns:
            args_f = f
            if isinstance(f, T.Atom):
                name, f = f, interp.gval(f.name, f.oblist)
            else:
                name = next(
                    (b for b in getattr(f, "items", []) if isinstance(b, T.Atom)),
                    T.Atom("ANONYMOUS"),
                )
                name = getattr(f, "_defname", None) or name
            if not isinstance(name, T.Atom):
                name = T.Atom(str(name))
            if getattr(f, "type_name", None) != "FUNCTION":
                kept = getattr(f, "_pycomp_fn", None)
                if getattr(kept, "type_name", None) == "FUNCTION":
                    f = kept  # the DEFINE hook's RSUBR carries its source
                else:
                    raise MDLError("COMPILE: not a FUNCTION", name)
            body = " ".join(unparse(it) for it in f.items)
            _in_session(sip, "<DEFINE %s %s>" % (name.name, body))
            out = _compile_in_session(sip, comp, name.name)
            # the era's COMPILE (cdrive.mud COMP2) SETLOCs the RSUBR into the
            # atom's GLOC: the caller's ,NAME is the compiled code afterwards,
            # as it is on the native path above
            if isinstance(f_in := args_f, T.Atom) and getattr(out, "type_name", None) == "RSUBR":
                interp.setg(f_in.name, out, f_in.oblist)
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
        outname = (
            args[1].value if len(args) > 1 and isinstance(args[1], T.String) else base + ".nbin"
        )
        outpath = outname if os.path.isabs(outname) else os.path.join(root, outname)
        recpath = os.path.join(os.path.dirname(outpath), base + ".record")

        # an ATOM in the third position, or ,COMPILER, chooses; the env var
        # only says whether the era path is REACHABLE
        want = _pick_compiler(interp, T, args, 2)
        era = want == "ERA" and bool(os.environ.get("PYMDL_ERA_COMPILER"))
        if want == "ERA" and not era:
            raise MDLError(
                "COMPILER is ERA but the era compiler is not available "
                "(set PYMDL_ERA_COMPILER to a directory holding "
                "era_compiler.py)",
                args[0],
            )
        if not era:
            return _file_compile_native(
                interp, T, MDLError, unparse, _ev, _st, inpath, inname, base, root, args
            )
        sip, _EC, comp, sroot = _pcomp()
        st = _st(interp)
        st.update(group=group, current=None, done=0, t0=time.monotonic(), cpu0=time.process_time())
        rec = open(recpath, "w", encoding="latin-1")
        rec.write("FILE-COMPILE %s\n" % inname)

        os.makedirs(os.path.join(sroot, "work"), exist_ok=True)
        with open(
            os.path.join(sroot, "work", group.lower() + ".mud"), "w", encoding="latin-1"
        ) as f:
            f.write(text)
        _in_session(sip, '<GROUP-LOAD "WORK;%s MUD">' % group)

        # the documented ordering: FUNCTIONs calling no others first (ch5.1.1)
        names = _fn_names(text)
        bodies = {}
        for m in re.finditer(r"<DEFINE\s+([A-Z0-9?!\-\.]+)", text):
            nxt = text.find("<DEFINE ", m.end())
            bodies[m.group(1)] = text[m.start() : nxt if nxt > 0 else len(text)]
        st["total"] = len(names)
        order, placed = [], set()
        while len(order) < len(names):
            progressed = False
            for nm in names:
                if nm in placed:
                    continue
                if _calls(bodies.get(nm, ""), set(names) - placed - {nm}) == set():
                    order.append(nm)
                    placed.add(nm)
                    progressed = True
            if not progressed:  # mutual recursion: group the rest
                rest = [nm for nm in names if nm not in placed]
                order.extend(rest)
                placed.update(rest)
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
                rec.write("failed %s: %s\n" % (nm, str(getattr(e, "message", e))[:60]))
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
            w("Compiling: %s (%d of %d)\n" % (st["current"], st["done"] + 1, st["total"]))
        else:
            w("Compiled %d of %d\n" % (st["done"], st["total"]))
        w("Real time: %.1f  CPU time: %.1f\n" % (real, cpu))
        return T.Atom("T")

    define_entry(interp, "COMPILE", compile_)
    define_entry(interp, "COMPILE-GROUP", compile_)
    define_entry(interp, "FILE-COMPILE", file_compile)
    define_entry(interp, "FCOMP", fcomp)
    define_entry(interp, "STATUS", status)
