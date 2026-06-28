"""The MDL reader (parser) — Phase 1, standard surface syntax.

Recursive-descent over a character buffer.  Covers the syntax used by the MDL
manual / Primer:

    < ... >      FORM            ( ... )   LIST          [ ... ]   VECTOR
    ![ ... !]    UVECTOR         !< ... !> SEGMENT        "str"     STRING
    .X ,X 'X     LVAL/GVAL/QUOTE shorthand                %X %%X    read-eval
    #TYPE obj    typed read      !\\c       CHARACTER      FOO!-OBL  atom trailer
    123  -5  1.5  1E3  *377*     numbers (decimal / float / octal)
    ;obj         comment (obj is read and discarded)

Deferred to Phase 4 (the game installs its own read-table macros): the ``{ ... }``
bracket used after ``#ROOM``/``#OBJECT``/etc. — see docs/PHASE0.md §3.
"""
from __future__ import annotations

import re

from . import types as T

# octal *377*  |  float (with '.' or exponent)  |  decimal int (opt trailing '.')
_NUMBER_RE = re.compile(
    r"""\*[0-7]+\*                       # octal
      | [+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?   # float w/ point
      | [+-]?\d+[eE][+-]?\d+             # float w/ exponent only
      | [+-]?\d+\.?                      # decimal int, optional radix dot
    """,
    re.VERBOSE,
)


class ReadError(Exception):
    pass


# sentinel returned for a read-time-evaluated `%%form` (eval for side effect,
# contribute nothing to the structure being built); callers skip it.
_SKIP = object()


_WS = " \t\n\r\f"
# characters that always delimit / are syntactically special
_SPECIAL = set("()[]<>{}\";',.%#!\\ \t\n\r\f")


def _is_constituent(c: str) -> bool:
    return c != "" and c not in _SPECIAL


# OBLISTs whose interned atoms carry the default (None) namespace tag, so the
# existing (name, None) global keying is preserved: MDL's INITIAL (default user
# oblist) and ROOT (where the SUBRs live) both map to None here.
_DEFAULT_OBLISTS = ("INITIAL", "ROOT")


def _intern(ob, name: str) -> "T.Atom":
    """Find-or-create the atom NAME in OBLIST ``ob`` (one atom per pname/oblist)."""
    a = ob.table.get(name)
    if a is None:
        a = T.Atom(name, None if ob.name in _DEFAULT_OBLISTS else ob.name)
        ob.table[name] = a
    return a


def _oblist_path(interp):
    """The reader's current OBLIST search path -- the LVAL of OBLIST (``.OBLIST``),
    a LIST of OBLISTs.  <BLOCK> rebinds it; the default is (INITIAL ROOT)."""
    if interp is None:
        return None
    stk = interp.lvals.get("OBLIST")
    if not stk:
        return None
    v = stk[-1]
    if isinstance(v, T._Seq):
        path = [o for o in v.items if getattr(o, "type_name", None) == "OBLIST"]
        return path or None
    return None


class Reader:
    def __init__(self, text: str, interp=None, eval_pct=False):
        self.s = text
        self.i = 0
        self.n = len(text)
        self.interp = interp        # when set, honor an active <BLOCK> read path
        # eval_pct: evaluate % / %% *immediately* during READ (ch17.1.1).  This is
        # MDL's true semantics, but the file-LOAD pipeline is built around deferred
        # ReadEval nodes (a file's %,GVAL may reference a global defined by a later
        # form, and game macro/object templates bake % at apply time), so LOAD
        # leaves this off.  PARSE/LPARSE turn it on, which is what the ch17.2.1
        # "PARSE + %" macro idiom needs: % must see the macro's just-bound args.
        self.eval_pct = eval_pct

    def _intern_bare(self, name: str) -> "T.Atom":
        """Resolve a bare PNAME against the reader's current OBLIST path -- MDL's
        ``.OBLIST`` mechanism (manual ch.15).

        Search the path oblists in order and reuse the first interned atom found;
        a builtin/global resolves in the default namespace; otherwise intern the
        PNAME into the path's FIRST oblist.  ``<BLOCK>`` rebinds the path (e.g.
        ``(FLAG INITIAL ROOT)`` in rooms.99), so a never-before-seen flag name is
        interned into FLAG -- the same atom dung.56 reaches via
        ``KITCHEN-WINDOW!-FLAG`` -- while known atoms (UVECTOR, the GDECL'd
        FLAG-NAMES var) stay in the default namespace."""
        interp = self.interp
        path = _oblist_path(interp)
        if not path:
            return T.Atom(name, None)
        for ob in path:
            a = ob.table.get(name)
            if a is not None:
                return a
        if interp.gassigned(name, None):          # builtin/global -> default end
            return T.Atom(name, None)
        return _intern(path[0], name)             # new -> first oblist of the path

    def _intern_trailer(self, name: str, oblist_name: str) -> "T.Atom":
        """Intern ``PNAME!-OBL`` into the named OBLIST, sharing one atom per
        (pname, oblist) so trailered references and block-interned atoms unify."""
        interp = self.interp
        obls = getattr(interp, "oblists", None)
        if obls is None:
            return T.Atom(name, oblist_name)
        ob = obls.get(oblist_name)
        if ob is None:
            from .subrs.oblist import get_oblist
            ob = get_oblist(interp, oblist_name)
        return _intern(ob, name)

    # -- low-level ----------------------------------------------------------
    def _peek(self, k: int = 0) -> str:
        j = self.i + k
        return self.s[j] if j < self.n else ""

    def _next(self) -> str:
        c = self._peek()
        self.i += 1
        return c

    def _skip_ws(self) -> None:
        """Skip the ignorable: whitespace, lone backslashes, and comments.

        A comment ``;obj`` reads and discards the following object (which may be
        a nested structure), so it is handled here rather than as an object.
        """
        while self.i < self.n:
            c = self.s[self.i]
            if c in _WS:
                self.i += 1
            elif c == "\\" and (self.i + 1 >= self.n or self.s[self.i + 1] in _WS):
                # a lone '\' used as a page/section separator in the sources
                self.i += 1
            elif c == ";":
                self.i += 1
                self.read()          # discard the commented object
            else:
                break

    # -- public -------------------------------------------------------------
    def at_end(self) -> bool:
        self._skip_ws()
        return self.i >= self.n

    def read_all(self):
        out = []
        while not self.at_end():
            obj = self.read()
            if obj is not _SKIP:                 # %%form at top level: side effect only
                out.append(obj)
        return out

    def read(self) -> T.Object:
        self._skip_ws()
        if self.i >= self.n:
            raise ReadError("unexpected end of input")
        c = self.s[self.i]

        if c == "<":
            return self._read_seq("<", ">", T.Form)
        if c == "(":
            return self._read_seq("(", ")", T.List)
        if c == "[":
            return self._read_seq("[", "]", T.Vector)
        if c == '"':
            return self._read_string()
        if c == ".":
            num = self._try_number()                 # .5 -> float
            if num is not None:
                return num
            self.i += 1                              # .X -> <LVAL X> (incl. .1ST)
            return T.Form([T.Atom("LVAL"), self.read()])
        if c == ",":
            self.i += 1
            return T.Form([T.Atom("GVAL"), self.read()])
        if c == "'":
            self.i += 1
            return T.Form([T.Atom("QUOTE"), self.read()])
        if c == "%":
            self.i += 1
            discard = False
            if self._peek() == "%":
                self.i += 1
                discard = True
            inner = self.read()
            # Immediate read-time eval only when eval_pct is set (PARSE/LPARSE);
            # otherwise defer via a ReadEval node (file LOAD, pure parsing).
            if self.eval_pct and self.interp is not None:
                from . import eval as _ev
                val = _ev.evaluate(self.interp, inner)
                return _SKIP if discard else val
            return T.ReadEval(inner, discard=discard)
        if c == "#":
            self.i += 1
            return self._read_typed()
        if c == "!":
            return self._read_bang()
        if c in ")]>}":
            raise ReadError(f"unbalanced '{c}' at {self.i}")
        if c in "{}":
            raise ReadError(
                f"'{c}' read-macro is a Phase-4 game extension, not yet supported")
        # otherwise: a token (atom / number / octal / char-name)
        return self._read_token()

    # -- structures ---------------------------------------------------------
    def _read_seq(self, open_c, close_c, cls):
        assert self.s[self.i] == open_c
        self.i += 1
        items = []
        while True:
            self._skip_ws()
            if self.i >= self.n:
                raise ReadError(f"missing '{close_c}'")
            if self.s[self.i] == close_c:
                self.i += 1
                return cls(items)
            obj = self.read()
            if obj is not _SKIP:                 # %%form: evaluated, splices nothing
                items.append(obj)

    def _read_bang(self):
        """Handle the '!' family: ![ uvector, !< segment, !.X/!,X segment, !\\ char."""
        nxt = self._peek(1)
        if nxt == "[":
            self.i += 1                      # consume '!', leaving '['
            return self._read_uvector()
        if nxt == "\\":
            self.i += 2                      # consume '!\'
            ch = self._next()
            if ch == "":
                raise ReadError("EOF after !\\")
            return T.Character(ch)
        if nxt == "<":
            self.i += 1                      # consume '!', leaving '<'
            return self._read_segment_form()
        if nxt in ".,'":
            self.i += 1                      # consume '!', the macro reads next
            inner = self.read()
            return T.Segment([inner])
        # bare '!' before something else: treat as segment of the next object
        self.i += 1
        return T.Segment([self.read()])

    def _read_uvector(self):
        assert self.s[self.i] == "["
        self.i += 1
        items = []
        while True:
            self._skip_ws()
            if self.i >= self.n:
                raise ReadError("missing '!]'")
            if self.s[self.i] == "!" and self._peek(1) == "]":
                self.i += 2
                return T.Uvector(items)
            if self.s[self.i] == "]":             # tolerate plain ']' close
                self.i += 1
                return T.Uvector(items)
            obj = self.read()
            if obj is not _SKIP:                  # %%form: evaluated, splices nothing
                items.append(obj)

    def _read_segment_form(self):
        assert self.s[self.i] == "<"
        self.i += 1
        items = []
        while True:
            self._skip_ws()
            if self.i >= self.n:
                raise ReadError("missing '!>'")
            if self.s[self.i] == "!" and self._peek(1) == ">":
                self.i += 2
                return T.Segment(items)
            if self.s[self.i] == ">":             # tolerate plain '>' close
                self.i += 1
                return T.Segment(items)
            items.append(self.read())

    def _read_string(self):
        assert self.s[self.i] == '"'
        self.i += 1
        buf = []
        while True:
            if self.i >= self.n:
                raise ReadError("unterminated string")
            c = self.s[self.i]; self.i += 1
            if c == "\\":
                if self.i >= self.n:
                    raise ReadError("EOF after backslash in string")
                buf.append(self.s[self.i]); self.i += 1
            elif c == '"':
                return T.String("".join(buf))
            else:
                buf.append(c)

    def _read_typed(self):
        """#TYPE obj  ->  CHTYPE obj to TYPE.

        Special game form  #TYPE { a b c }  ->  the constructor call <TYPE a b c>
        (this is how a game's #ROOM{...}/#EXIT{...}/#FIND-OBJ{...} templates read;
        see docs/PHASE0.md §3 and PHASE4.md).
        """
        self._skip_ws()
        name = self._read_token()
        if not isinstance(name, T.Atom):
            raise ReadError("#TYPE expects a type name")
        self._skip_ws()
        if self._peek() == "{":
            args = self._read_braced()
            return T.Form([name] + args)
        obj = self.read()
        if name.name == "FALSE":
            return T.False_(obj.items if isinstance(obj, T._Seq) else [obj])
        if name.name in ("FUNCTION", "MACRO") and isinstance(obj, T._Seq):
            # #FUNCTION ((args) body...) must be an applicable FUNCTION object
            # (items[0]=arglist, rest=body) -- not a LIST whose body gets EVALed.
            fn = T.Function(list(obj.items))
            fn.type_name = name.name
            return fn
        return obj.chtype(name.name)

    def _read_braced(self):
        """Read a { ... } group, returning the element list."""
        assert self.s[self.i] == "{"
        self.i += 1
        items = []
        while True:
            self._skip_ws()
            if self.i >= self.n:
                raise ReadError("missing '}'")
            if self.s[self.i] == "}":
                self.i += 1
                return items
            items.append(self.read())

    # -- tokens (atoms / numbers) ------------------------------------------
    def _read_token(self):
        start = self.i
        # try a numeric literal first; accept only if it ends at a delimiter
        # (so "1ADD-ACTION" and "1?" stay atoms, but "1.5" / "-7" are numbers)
        num = self._try_number()
        if num is not None:
            return num
        buf = []
        while self.i < self.n:
            c = self.s[self.i]
            if c == "\\":                         # escape next char into atom
                self.i += 1
                if self.i < self.n:
                    buf.append(self.s[self.i]); self.i += 1
                continue
            if c == "!" and self._peek(1) == "-":  # OBLIST trailer
                break
            if not _is_constituent(c):
                break
            buf.append(c); self.i += 1
        tok = "".join(buf)
        # optional OBLIST trailer  FOO!-OBL
        trailer = None
        if self._peek() == "!" and self._peek(1) == "-":
            self.i += 2
            tbuf = []
            while self.i < self.n and _is_constituent(self.s[self.i]):
                tbuf.append(self.s[self.i]); self.i += 1
            trailer = "".join(tbuf)
        if tok == "" and trailer is None:
            raise ReadError(f"empty token at {start}")
        if self.interp is not None:               # intern via the OBLIST path
            return (self._intern_trailer(tok, trailer) if trailer is not None
                    else self._intern_bare(tok))
        return T.Atom(tok, trailer)

    def _try_number(self):
        """Match a number at the cursor; consume + return it, or return None.

        A match is accepted only when the literal is followed by a delimiter
        (or EOF) — otherwise the digits are really the start of an atom.
        """
        m = _NUMBER_RE.match(self.s, self.i)
        if not m:
            return None
        end = m.end()
        after = self.s[end] if end < self.n else ""
        if _is_constituent(after) or after == "\\":
            return None                            # e.g. "1ADD" / "1?" -> atom
        tok = m.group(0)
        val = _parse_number(tok)
        if val is None:
            return None
        self.i = end
        return val


def _parse_number(tok: str):
    """Return a Fix/Float for a numeric token, else None."""
    if tok == "":
        return None
    # octal  *377*  -- a 36-bit word pattern, so sign-extend: a value with the
    # top (2^35) bit set is a negative FIX in two's complement (e.g.
    # *400000000000* is -2^35, *777777777777* is -1).
    if len(tok) >= 3 and tok[0] == "*" and tok[-1] == "*":
        body = tok[1:-1]
        if body and all(ch in "01234567" for ch in body):
            v = int(body, 8)
            return T.Fix(((v + (1 << 35)) % (1 << 36)) - (1 << 35))
        return None
    body = tok
    sign = ""
    if body[0] in "+-":
        sign, body = body[0], body[1:]
    if body == "":
        return None
    # float: has '.' (not just trailing) or an exponent
    has_dot = "." in body
    has_exp = "e" in body.lower()
    if has_exp or (has_dot and not body.endswith(".")):
        try:
            return T.Float(float(tok))
        except ValueError:
            return None
    # decimal integer, possibly with a trailing '.' (radix marker)
    digits = body[:-1] if body.endswith(".") else body
    if digits and digits.isdigit():
        return T.Fix(int(sign + digits))
    return None


def read(text: str) -> T.Object:
    """Read a single MDL object from text."""
    return Reader(text).read()


def read_all(text: str):
    """Read every MDL object from text."""
    return Reader(text).read_all()
