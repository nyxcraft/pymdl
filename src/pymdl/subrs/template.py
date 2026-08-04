"""TEMPLATEs — the PRIMTYPE TEMPLATE (The MDL Programming Environment, ch6.6).

A TEMPLATE TYPE is a compact, fixed-shape record (like a C struct): each element
has a declared TYPE (and, for sized structured/string elements, a length), with
optional and rest sections.  ``<TEMPLATE name spec...>`` defines a new TYPE of
PRIMTYPE TEMPLATE and binds ``name``'s GVAL to a *generator* that builds instances
(``<name args...>`` -> ``#name {elements}``).  Element access (NTH/PUT) is
type-checked against the field specs; a bad PUT signals TEMPLATE-TYPE-VIOLATION.

pymdl models a TEMPLATE at the value level: it stores the elements like a VECTOR
and enforces the per-field TYPE and length, but ignores the manual's bit-packing
sizes; the 18-/36-bit widths carry their documented store semantics
for an interpreter (so e.g. a `(FIX 18)` field is not overflow-checked; the length
`count` of a `(STRING 36 n)` / `(UVECTOR 18 n)` field *is* enforced).
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr


# -- field-spec parsing -----------------------------------------------------

def _parse_field(s, section):
    """One element spec -> {type, count, section}.  Accepts a bare TYPE atom, or a
    (type length) / (type length count) LIST; ``count`` (the 3rd element) is the
    element/char length to enforce for sized structured/string fields."""
    if isinstance(s, T.Atom):
        return {"type": s.name, "width": None, "count": None, "section": section}
    if isinstance(s, T._Seq) and s.items:
        items = s.items
        t = items[0].name if isinstance(items[0], T.Atom) else "ANY"
        width = items[1].value if len(items) > 1 and isinstance(items[1], T.Fix) else None
        count = items[2].value if len(items) > 2 and isinstance(items[2], T.Fix) else None
        return {"type": t, "width": width, "count": count, "section": section}
    return {"type": "ANY", "count": None, "section": section}


def _parse_specs(spec_args):
    """The spec list -> ordered field dicts.  The STRINGs "OPTIONAL" and "REST"
    switch sections (ch6.6)."""
    fields = []
    section = "required"
    for s in spec_args:
        if isinstance(s, T.String):
            v = s.value.upper()
            if v == "OPTIONAL":
                section = "optional"; continue
            if v == "REST":
                section = "rest"; continue
        fields.append(_parse_field(s, section))
    return fields


def _sections(fields):
    req = [f for f in fields if f["section"] == "required"]
    opt = [f for f in fields if f["section"] == "optional"]
    rest = [f for f in fields if f["section"] == "rest"]
    return req, opt, rest


# -- per-field value check --------------------------------------------------

def _field_ok(interp, val, field):
    t = field["type"]
    if t in ("ANY", "BOOLEAN"):          # ANY: anything; BOOLEAN: any truth value
        ok = True
    else:
        ok = (val.type_name == t
              or getattr(val, "primtype", None) == t
              or interp.newtypes.get(val.type_name) == t)
    if ok and field["count"] is not None and hasattr(val, "length"):
        ok = (val.length() == field["count"])    # sized field: exact length
    return ok


def _field_for_index(fields, idx):
    """The field governing 1-based element ``idx`` (required, then optional, then
    the rest pattern cyclically), or None if past the rest-less end."""
    req, opt, rest = _sections(fields)
    if idx <= len(req):
        return req[idx - 1]
    idx -= len(req)
    if idx <= len(opt):
        return opt[idx - 1]
    idx -= len(opt)
    if rest:
        return rest[(idx - 1) % len(rest)]
    return None


# -- construction -----------------------------------------------------------

def _violation(name, obj):
    return MDLError("TEMPLATE-TYPE-VIOLATION", obj if obj is not None else T.Atom(name))


def _build(interp, name, args):
    fields = interp._templates[name]
    req, opt, rest = _sections(fields)
    elems = list(args)
    if len(elems) < len(req):
        raise _violation(name, T.Atom(name))         # too few required elements
    i = 0
    for f in req:
        if not _field_ok(interp, elems[i], f):
            raise _violation(name, elems[i])
        elems[i] = _field_store(interp, elems[i], f, name)
        i += 1
    for f in opt:                                    # optionals: present ones must match
        if i >= len(elems):
            break
        if not _field_ok(interp, elems[i], f):
            raise _violation(name, elems[i])
        elems[i] = _field_store(interp, elems[i], f, name)
        i += 1
    if i < len(elems):                               # remainder -> the rest pattern
        if not rest:
            raise _violation(name, elems[i])         # too many elements
        k = 0
        while i < len(elems):
            if not _field_ok(interp, elems[i], rest[k % len(rest)]):
                raise _violation(name, elems[i])
            elems[i] = _field_store(interp, elems[i], rest[k % len(rest)], name)
            i += 1; k += 1
    t = T.Template(elems)
    t.type_name = name
    return t


def _make_generator(name):
    def gen(interp, args):                           # <name args...> -> instance
        return _build(interp, name, args)
    return T.Subr(name, gen)


def _field_store(interp, val, f, name):
    """The value as the field actually stores it (ch6.6 bit-packing):
    (FIX 18) is a signed halfword CHECKED for overflow; (FIX n<18) is a
    positive n-bit field, masked, NOT checked; (FLOAT 18) keeps only the top
    halfword of the PDP-10 float word (restricted precision); BOOLEAN keeps
    one bit of truth."""
    t, w = f["type"], f.get("width")
    if t == "BOOLEAN":
        return T.False_() if T.is_false(val) else T.Atom("T")
    if t == "FIX" and isinstance(val, T.Fix) and w is not None and w < 36:
        if w == 18:
            if not (-(1 << 17) <= val.value <= (1 << 17) - 1):
                raise _violation(name, val)       # halfword: checked for overflow
            return val
        return T.Fix(val.value & ((1 << w) - 1))  # n<18: positive field, unchecked
    if t == "FLOAT" and isinstance(val, T.Float) and w == 18:
        word = T.float_to_word(val.value) & ~((1 << 18) - 1)
        return T.Float(T.word_to_float(word))
    return val


def template_store_value(interp, tmpl, idx, val):
    """Validate a PUT of ``val`` into element ``idx`` of TEMPLATE ``tmpl`` and
    return the value the field stores (possibly masked/rounded, ch6.6); raise
    TEMPLATE-TYPE-VIOLATION on a mismatch or a checked overflow."""
    fields = interp._templates.get(tmpl.type_name)
    if not fields:
        return val
    f = _field_for_index(fields, idx)
    if f is None:
        return val
    if not _field_ok(interp, val, f):
        raise _violation(tmpl.type_name, val)
    return _field_store(interp, val, f, tmpl.type_name)


def template_put_check(interp, tmpl, idx, val):
    """Compatibility wrapper: validate only."""
    template_store_value(interp, tmpl, idx, val)


# -- the TEMPLATE SUBR ------------------------------------------------------

@subr("TEMPLATE")
def s_template(interp, args):
    """<TEMPLATE name spec...> (ch6.6): define a TYPE ``name`` of PRIMTYPE TEMPLATE
    and bind ``name``'s GVAL to a generator of that TYPE.  Returns ``name``; if it
    is already a TEMPLATE TYPE, returns #FALSE ("ALREADY A TEMPLATE")."""
    if not args or not isinstance(args[0], T.Atom):
        raise MDLError("TEMPLATE needs a TYPE-name ATOM", args[0] if args else None)
    name = args[0].name
    if interp.newtypes.get(name) == "TEMPLATE":
        return T.False_([T.String("ALREADY A TEMPLATE")])
    fields = _parse_specs(args[1:])
    interp.newtypes[name] = "TEMPLATE"
    interp._templates[name] = fields
    interp.setg(name, _make_generator(name))
    return T.Atom(name)
