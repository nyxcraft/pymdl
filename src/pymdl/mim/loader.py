"""Load M-code -- the .mima files MIMC emits -- into Modules of Functions.

A .mima file is MDL syntax.  Every instruction is a FORM, a label is a bare
ATOM on a line of its own, and the file's top level carries ordinary MDL --
<PACKAGE "HASH">, <SETG PFIX 0>, <MANIFEST ...>, <ENDPACKAGE> -- between the
functions.  So pymdl's own reader parses it, and the top-level MDL is
EVALuated as it is read, read-one-eval-one as FLOAD does, so that a PACKAGE's
OBLIST is in force before the GFCNs that follow it are interned.

Two dialect points need help:

  * MUM's #TYPE literals -- #T$UNBOUND 0, #ADECL [...], #AC [...] -- name
    TYPEs no release-55 interpreter has heard of, and the reader's 6.3.4 gate
    refuses a #TYPE it does not know.  The loader pre-registers each #NAME the
    text contains as a NEWTYPE over the primtype of the object it wraps,
    inferred from that object's first character.
  * %<...> is evaluated at read time.  %<> is #FALSE (); the compiler modules
    also carry %<OFFSET 4 NODE> and friends, which need COMPDEC's types loaded
    first -- a module that needs them reports the ReadError; nothing is guessed.

The instruction shape, from the corpus rather than the design document (which
predates the shipped compiler and disagrees with it in 140 opcodes):

    <OP arg ... = dest (TYPE t) (RECORD-TYPE r) ...>   `=` names the result's
                                                        home; STACK is legal
    <PRED? a b + LABEL>   branch if true;   <PRED? a b - LABEL>  if false
    <JUMP + LABEL>        LABEL             a bare atom, on its own line
    <GFCN name (decl) params...>  <TEMP t1 t2:FIX (t3:FIX 0) ...>  ... <END name>
    <IFSYS "UNIX"> ... <ENDIF "UNIX">   per-target arms; the loader keeps one
    <DEAD var ...>        a liveness note -- 17% of all lines -- dropped here
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .. import types as T
from ..eval import evaluate
from ..reader import Reader

#: the per-target arms the corpus carries, and the one this machine keeps
SYSTEMS = ("UNIX", "TOPS20", "VAX")
DEFAULT_SYSTEM = "UNIX"


@dataclass
class Instr:
    """One M-code instruction.  ``args`` are the reader's objects, unresolved:
    an ATOM names a local (or a label, for DISPATCH), a <QUOTE x> FORM is a
    constant, a <TYPE-CODE t> FORM is a type code, anything else is itself."""

    op: str
    args: list
    dest: str | None = None  # a local's name, or "STACK"
    branch: tuple[bool, str] | None = None  # (branch-if-true?, label)
    hints: list = field(default_factory=list)  # (TYPE FIX), (BRANCH-FALSE + L) ...

    def hint(self, name):
        for h in self.hints:
            items = h.items
            if items and isinstance(items[0], T.Atom) and items[0].name == name:
                return items[1:]
        return None

    def __repr__(self):
        s = "<" + self.op + "".join(" " + _show(a) for a in self.args)
        if self.dest:
            s += " = " + self.dest
        if self.branch:
            s += (" + " if self.branch[0] else " - ") + self.branch[1]
        return s + ">"


def _show(a):
    if isinstance(a, T.Atom):
        return a.name
    if isinstance(a, T.Form):
        return "<" + " ".join(_show(x) for x in a.items) + ">"
    if isinstance(a, T.Fix):
        return str(a.value)
    return type(a).__name__


@dataclass
class Function:
    """A GFCN: what MIMC emitted for one MDL FUNCTION."""

    atom: T.Atom
    decl: T.List
    params: list  # local names, in order
    temps: dict  # local name -> initial value (an object) or None
    code: list  # of Instr
    labels: dict  # label -> index into code
    word: T.Object | None = None  # the #WORD *...* MIMC wrote above the GFCN
    kind: str = "GFCN"  # the header it came from: GFCN or FCN

    @property
    def name(self):
        return self.atom.name


@dataclass
class Module:
    name: str | None
    system: str
    functions: dict  # name -> Function, in file order
    toplevel: list  # the top-level MDL forms, as read (already evaluated)
    function_refs: set = field(default_factory=set)  # every ^Z-marked atom name
    dead_dropped: int = 0
    arms_dropped: int = 0  # instructions inside a non-selected <IFSYS> arm


# MIMC writes a SUB (^Z, 0x1A) in front of every atom that names an MSUBR -- the
# GFCN's own name, every FRAME/CALL/SCALL callee, END, FCN -- and never in front
# of a data atom ('T, 'ROOT, 'MANIFEST).  36,686 of them across the corpus: the
# linker's cue for which quoted atoms are call targets.  The loader lifts them
# out into Module.function_refs and reads the text without them.
_FUNCTION_MARK = re.compile(r"(?<!\\)\x1a([A-Z0-9$?!\-]+(?:!-[A-Z0-9$?!\-]*)?)")


_TYPE_LITERAL = re.compile(r"#([A-Z][A-Z0-9$?!\-]*)\s*(\S)")

# what a #TYPE literal's object is, by the character that starts it: the
# reader's 6.3.4 gate compares the object's PRIMTYPE with the TYPE's TYPEPRIM
_PRIMTYPE_BY_LEAD = {
    "[": T.VECTOR_PT,
    "!": T.UVECTOR_PT,  # ![ ... !]  (a bare !\c is a CHARACTER, but none occur)
    "(": T.LIST_PT,
    "<": T.LIST_PT,
    '"': T.STRING_PT,
}


def _primtype_for(lead):
    """The PRIMTYPE a #TYPE literal's object has, from the character that
    starts it.  A letter starts an ATOM -- MIMC writes its function names that
    way when it prints code rather than a linkable file, ``#FCN-ATOM ADD2``,
    where an archived .mima carries the ^Z marker instead -- and a digit or
    sign starts a number, whose PRIMTYPE is WORD."""
    pt = _PRIMTYPE_BY_LEAD.get(lead)
    if pt is not None:
        return pt
    return "ATOM" if lead.isalpha() else T.WORD


def register_mum_types(interp, text):
    """Pre-register every #NAME literal in ``text`` that the interpreter does
    not already know, as a NEWTYPE over the primtype its object has."""
    from ..subrs.type_ops import _typeprim_of

    seen = {}
    for name, lead in _TYPE_LITERAL.findall(text):
        if name in seen or _typeprim_of(interp, name) is not None:
            continue
        seen[name] = _primtype_for(lead)
    for name, pt in seen.items():
        interp.newtypes[name] = pt
    return seen


def load_text(interp, text, system=DEFAULT_SYSTEM, name=None):
    """Read M-code, evaluating its top-level MDL as it goes, and return the
    Module.  ``system`` picks which <IFSYS> arms survive."""
    if system not in SYSTEMS:
        raise ValueError(f"system must be one of {SYSTEMS}, not {system!r}")
    refs = set(_FUNCTION_MARK.findall(text))
    # ^Z lifted, NUL (TOPS-20 padding) dropped -- except behind a backslash,
    # where `!\^@` is the CHARACTER literal for NUL itself (io-utils writes
    # one) and `!\^Z` is the CHARACTER for the marker itself: COMPDEC's
    # CTLZ-PRINT is the code that writes the ^Z in front of function atoms.
    text = re.sub(r"(?<!\\)[\x1a\x00]", "", text)
    register_mum_types(interp, text)
    reader = Reader(text, interp)
    mod = Module(name=name, system=system, functions={}, toplevel=[], function_refs=refs)
    pending_word = None
    fn = None  # the Function being collected, between GFCN and END
    skipping = False  # inside an <IFSYS> arm for another system
    while not reader.at_end():
        out = []
        reader._read_element(out)  # a top-level read-macro may splice several
        for obj in out:
            if fn is None:
                # ---- top level ------------------------------------------------
                if isinstance(obj, T.Fix) and obj.type_name == "WORD":
                    pending_word = obj  # MIMC's checksum word, kept on the GFCN
                    continue
                if _head(obj) in ("GFCN", "FCN"):
                    # two function headers: #WORD, <GFCN name (decl) params...>
                    # or <FCN ...>, then the body, then <END name>.  What the G
                    # distinguishes is not established; both are kept, marked.
                    fn = _start_function(obj, pending_word)
                    pending_word = None
                    continue
                if isinstance(obj, T.Atom):
                    continue  # a stray label outside any function: nothing owns it
                mod.toplevel.append(obj)
                evaluate(interp, obj)
                continue
            # ---- inside a function -----------------------------------------
            if isinstance(obj, T.Atom):
                if not skipping:
                    fn.labels[obj.name] = len(fn.code)
                continue
            head = _head(obj)
            if head == "IFSYS":
                skipping = obj.items[1].value != system
                continue
            if head == "ENDIF":
                skipping = False
                continue
            if skipping:
                mod.arms_dropped += 1
                continue
            if head == "END":
                mod.functions[fn.name] = fn
                fn = None
                continue
            if head == "DEAD":
                mod.dead_dropped += 1
                continue
            if head == "TEMP":
                _declare_temps(fn, obj)
                fn.code.append(Instr("TEMP", []))  # marks the end of arg binding
                continue
            fn.code.append(_instruction(obj))
    if fn is not None:
        raise ValueError(f"{fn.name}: GFCN without END")
    if mod.name is None:
        for obj in mod.toplevel:
            if _head(obj) == "PACKAGE":
                mod.name = obj.items[1].value
                break
    return mod


def load_file(interp, path, system=DEFAULT_SYSTEM):
    with open(path, encoding="latin-1") as f:
        text = f.read()
    return load_text(interp, text, system=system, name=None)


# --------------------------------------------------------------------------- pieces


def _head(obj):
    if isinstance(obj, T.Form):
        items = obj.items
        if items and isinstance(items[0], T.Atom):
            return items[0].name
    return None


def _local_name(x):
    """A TEMP or parameter name.  MIMC writes it two ways: `NAME:TYPE`, where
    `:` is a constituent to the reader so the TYPE rides along in the ATOM's
    name; or MIM's own ADECL literal `#ADECL [NAME TYPE]`, a VECTOR of the two."""
    if isinstance(x, T.Atom):
        return x.name.split(":", 1)[0]
    if isinstance(x, T._Seq) and x.type_name == "ADECL":
        return _local_name(x.items[0])
    raise ValueError(f"not a local's name: {_show(x)}")


def _start_function(form, word):
    items = form.items  # GFCN|FCN name (decl) params...
    atom, decl = items[1], items[2]
    params = [_local_name(p) for p in items[3:]]
    return Function(
        atom=atom,
        decl=decl,
        params=params,
        temps={},
        code=[],
        labels={},
        word=word,
        kind=items[0].name,
    )


def _declare_temps(fn, form):
    for t in form.items[1:]:
        if isinstance(t, T.List):  # (NAME:TYPE init)
            fn.temps[_local_name(t.items[0])] = t.items[1]
        else:
            fn.temps[_local_name(t)] = None


def _instruction(form):
    items = form.items
    op = items[0].name
    args, dest, branch, hints = [], None, None, []
    i = 1
    while i < len(items):
        x = items[i]
        if isinstance(x, T.Atom) and x.name == "=":
            dest = items[i + 1].name
            i += 2
        elif isinstance(x, T.Atom) and x.name in ("+", "-"):
            branch = (x.name == "+", items[i + 1].name)
            i += 2
        elif isinstance(x, T.List):
            hints.append(x)
            i += 1
        else:
            args.append(x)
            i += 1
    return Instr(op, args, dest, branch, hints)
