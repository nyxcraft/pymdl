"""PACKAGE "TEMHLP" -- runtime support for dumped TEMPLATEs (env-manual ch6.6.2).

The era package (librm4/temhlp) is what a TEMPLATE-DUMPed file USEs instead
of "TEMPLATE": enough machinery to rebuild the TEMPLATE TYPEs from their
dumped descriptions without the definition package proper.  BUILD-TEMPLATE
takes the same surface as TEMPLATE but rebuilds unconditionally (a dumped
file must be re-loadable); the era file also carried the generator RSUBRs
(machine code) -- here the generator is rebuilt from the description, which
is this machine's compiled form of the same thing.
"""

PACKAGE = "TEMHLP"
# the era's librm4/temhlp.fbin is <RPACKAGE "TEMHLP">: its entries live in
# ROOT, so a dumped file's <BUILD-TEMPLATE ...> reads bare anywhere
ENTRIES = []
RENTRIES = ["BUILD-TEMPLATE", "TEMPLATE?", "TEMPLATE-DATA",
            "TEMPLATE-LENGTH", "TEMPLATE-GET", "TEMPLATE-PUT"]


def register(interp):
    import pymdl.types as T
    from pymdl.env import MDLError
    from pymdl.pymaclib import define_entry
    from pymdl.subrs.template import (_parse_specs, _make_generator,
                                      template_store_value)

    def build_template(interp, args):
        """<BUILD-TEMPLATE name spec...> -- (re)build the TEMPLATE TYPE from
        its dumped description: the TYPE, its field checking, and the
        generator, exactly as loading the era NBIN left them."""
        if not args or not isinstance(args[0], T.Atom):
            raise MDLError("BUILD-TEMPLATE needs a TYPE-name ATOM",
                           args[0] if args else None)
        name = args[0].name
        specs = list(args[1:])
        interp.newtypes[name] = "TEMPLATE"
        interp._templates[name] = _parse_specs(specs)
        interp.__dict__.setdefault("_template_specs", {})[name] = specs
        interp.setg(name, _make_generator(name))
        return args[0]

    def template_p(interp, args):
        """<TEMPLATE? atom> -- is this a TEMPLATE TYPE?"""
        a = args[0] if args else None
        ok = isinstance(a, T.Atom) and interp.newtypes.get(a.name) == "TEMPLATE"
        return T.Atom("T") if ok else T.False_()

    def template_data(interp, args):
        """<TEMPLATE-DATA atom> -- the TYPE's element description (the spec
        list TEMPLATE was defined with), or #FALSE if not a TEMPLATE."""
        a = args[0] if args else None
        if not (isinstance(a, T.Atom) and interp.newtypes.get(a.name) == "TEMPLATE"):
            return T.False_()
        return T.List(list(interp.__dict__.get("_template_specs", {}).get(a.name, [])))

    def template_length(interp, args):
        return T.Fix(args[0].length())

    def template_get(interp, args):
        return args[0].nth(args[1].value)

    def template_put(interp, args):
        tmpl, idx, val = args[0], args[1].value, args[2]
        tmpl.set(idx, template_store_value(interp, tmpl, idx, val))
        return tmpl

    define_entry(interp, "BUILD-TEMPLATE", build_template)
    define_entry(interp, "TEMPLATE?", template_p)
    define_entry(interp, "TEMPLATE-DATA", template_data)
    define_entry(interp, "TEMPLATE-LENGTH", template_length)
    define_entry(interp, "TEMPLATE-GET", template_get)
    define_entry(interp, "TEMPLATE-PUT", template_put)
