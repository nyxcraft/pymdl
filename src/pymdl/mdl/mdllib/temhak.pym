"""PACKAGE "TEMHAK" -- 'compiling' TEMPLATE definition files (env-manual ch6.6.2).

The era package (mbprog/temhak.fbin) rewrites a group so that loading it no
longer needs the TEMPLATE definition package: <USE "TEMPLATE"> becomes
<USE "TEMHLP">, and each top-level <TEMPLATE ...> call becomes the
BUILD-TEMPLATE form of its description.  FILE-TEMPLATE wraps the whole
service for a file: GROUP-LOAD, transform, GROUP-DUMP (default output: the
same file with second name "NBIN").
"""

PACKAGE = "TEMHAK"
ENTRIES = ["TEMPLATE-DUMP", "FILE-TEMPLATE"]
RENTRIES = []


def register(interp):
    import pymdl.types as T
    from pymdl.env import MDLError
    from pymdl import eval as _ev
    from pymdl import pymaclib
    from pymdl.pymaclib import define_entry

    def _temhlp_atom(interp, name):
        """The TEMHLP entry atom itself: an RENTRY, so the ROOT atom (the
        era's temhlp.fbin is <RPACKAGE "TEMHLP">) -- the dumped form's
        BUILD-TEMPLATE then reads bare anywhere."""
        pymaclib.load(interp, "TEMHLP")
        root = interp.oblists.get("ROOT")
        a = root.table.get(name) if root is not None else None
        return a if a is not None else T.Atom(name, None)

    def _grload_entry(interp, name):
        _ev.evaluate(interp, T.Form([T.Atom("USE"), T.String("GRLOAD")]))
        for tag in ("GRLOAD", None, "ROOT"):
            ob = interp.oblists.get(tag) if tag else None
            a = ob.table.get(name) if ob is not None else None
            if a is None and interp.gvals.get((name, tag if tag != "ROOT" else None)):
                a = T.Atom(name, None)
            if a is not None:
                return a
        raise MDLError("GRLOAD entry not found", T.Atom(name))

    def _transform(interp, group):
        build = _temhlp_atom(interp, "BUILD-TEMPLATE")
        for f in getattr(group, "items", []):
            if not (isinstance(f, T.Form) and f.items
                    and isinstance(f.items[0], T.Atom)):
                continue
            head = f.items[0].name
            if head == "USE":
                for k, a in enumerate(f.items):
                    if isinstance(a, T.String) and a.value == "TEMPLATE":
                        f.set(k + 1, T.String("TEMHLP"))
            elif head == "TEMPLATE":
                f.set(1, build)

    def template_dump(interp, args):
        """<TEMPLATE-DUMP group:atom> -- rewrite the group in place:
        <USE "TEMPLATE"> -> <USE "TEMHLP">, top-level <TEMPLATE ...> ->
        <BUILD-TEMPLATE ...> (ch6.6.2)."""
        if not args or not isinstance(args[0], T.Atom):
            raise MDLError("TEMPLATE-DUMP needs a group ATOM",
                           args[0] if args else None)
        g = args[0]
        group = interp.lval(g.name)
        _transform(interp, group)
        return g

    def file_template(interp, args):
        """<FILE-TEMPLATE input:string [output:string]> -- GROUP-LOAD the
        file, TEMPLATE-DUMP the group, GROUP-DUMP the result (default
        output: same names with second name "NBIN") (ch6.6.2)."""
        if not args or not isinstance(args[0], T.String):
            raise MDLError("FILE-TEMPLATE needs an input file STRING",
                           args[0] if args else None)
        instr = args[0].value
        if len(args) > 1 and isinstance(args[1], T.String):
            outstr = args[1].value
        else:
            # "dir; fn1 fn2" -> second name becomes NBIN
            d, _, fn = instr.rpartition(";")
            fn1 = fn.split()[0] if fn.split() else fn.strip()
            outstr = (d + ";" if d else "") + fn1 + " NBIN"
        gl = _grload_entry(interp, "GROUP-LOAD")
        gd = _grload_entry(interp, "GROUP-DUMP")
        gname = _ev.apply_evaluated(interp, interp.gval(gl.name, gl.oblist),
                                    [T.String(instr)])
        if isinstance(gname, T.False_):
            return gname
        template_dump(interp, [gname])
        return _ev.apply_evaluated(interp, interp.gval(gd.name, gd.oblist),
                                   [T.String(outstr), gname])

    define_entry(interp, "TEMPLATE-DUMP", template_dump)
    define_entry(interp, "FILE-TEMPLATE", file_template)
