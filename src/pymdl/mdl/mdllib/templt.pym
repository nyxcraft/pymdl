"""PACKAGE "TEMPLATE" -- TEMPLATE TYPE definition (env-manual ch6.6).

The era package (muddle/templt.fbin, <RPACKAGE "TEMPLATE">) is compiled code
over the TEMHLP runtime; this is the same package as this machine compiles
it.  The one entry, TEMPLATE, delegates to the engine's TEMPLATE machinery
(subrs/template.py) and additionally records each TYPE's raw element specs,
which is what TEMHLP's TEMPLATE-DATA and TEMHAK's dumps serve back.
"""

PACKAGE = "TEMPLATE"
ENTRIES = ["TEMPLATE"]
RENTRIES = []


def register(interp):
    import pymdl.types as T
    from pymdl.pymaclib import define_entry
    from pymdl.subrs.template import s_template

    def template(interp, args):
        """<TEMPLATE name spec...> (ch6.6): define a TEMPLATE TYPE and bind
        the generator; remember the raw specs for TEMPLATE-DATA/dumping."""
        r = s_template(interp, args)
        if not isinstance(r, T.False_) and args and isinstance(args[0], T.Atom):
            interp.__dict__.setdefault("_template_specs", {})[args[0].name] = \
                list(args[1:])
        return r

    define_entry(interp, "TEMPLATE", template)
