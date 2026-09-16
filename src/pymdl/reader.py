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
bracket used after ``#ROOM``/``#OBJECT``/etc.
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

# The COMMENT association indicator (manual 5.5/13).  A canonical ROOT-namespace
# atom (oblist tag None) used *without interning* -- associations key on
# (name, oblist), so this matches a user's `<GET x COMMENT>` (COMMENT resolves to
# the ROOT/default namespace) while never mutating the active read OBLIST path.
# (Interning a bare COMMENT into the path leaked it into ZAP's UNDEFINED oblist,
# aborting its undefined-symbol scan -- regression fixed here.)
_COMMENT_ATOM = T.Atom("COMMENT", None)


# ESC separates tokens like whitespace -- it is the era's activation character,
# and EDIT's macro facility relies on it ("put an ESC between commands",
# env-manual 3.2.2.6): MDL 55 (2026-08-16) reads "1<ESC>C" from an INT channel
# as the FIX 1 then the ATOM C, while other control characters do NOT break a
# token there ("1^AC" reads as the single ATOM 1C).
_WS = " \t\n\r\f\x1b"
# characters that always delimit / are syntactically special
_SPECIAL = set("()[]<>{}\";',.%#!\\ \t\n\r\f\x1b")


def _is_constituent(c: str) -> bool:
    return c != "" and c not in _SPECIAL


# OBLISTs whose interned atoms carry the default (None) namespace tag, so the
# existing (name, None) global keying is preserved: MDL's INITIAL (default user
# oblist) and ROOT (where the SUBRs live) both map to None here.
_DEFAULT_OBLISTS = ("INITIAL", "ROOT")


def _uniform(items):
    """stbuil's WRNGUT at construction: a ![...!] read whose elements are not
    all of one TYPE is TYPES-DIFFER-IN-UNIFORM-VECTOR (the 55: ![1 .A!] --
    a FIX and a FORM -- errors in READ).  A ReadEval element (%...) is
    whatever it evaluated to; comments are not elements."""
    if len(items) > 1:
        t0 = getattr(items[0], "type_name", None)
        for it in items[1:]:
            if getattr(it, "type_name", None) != t0:
                from .env import MDLError

                e = MDLError("TYPES-DIFFER-IN-UNIFORM-VECTOR", it)
                e._era_args = [T.Atom("TYPES-DIFFER-IN-UNIFORM-VECTOR", "ERRORS"), T.Atom("READ")]
                raise e
    return items


def _intern(ob, name: str) -> "T.Atom":
    """Find-or-create the atom NAME in OBLIST ``ob`` (one atom per pname/oblist).
    The find is the lineage's ILOOK (Oblist.find): the ITS personality walks
    the real bucket chain, so READ sees hand surgery there too (ch15.3)."""
    a = ob.find(name)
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
    if getattr(v, "type_name", None) == "OBLIST":  # 15.5: .OBLIST may be a single OBLIST
        return [v]
    if isinstance(v, T._Seq):
        path = [o for o in v.items if getattr(o, "type_name", None) == "OBLIST"]
        return path or None
    return None


def _default_insert_oblist(interp, path):
    """The OBLIST a newly-read ATOM is interned into (manual 15.3).  Normally the
    first OBLIST of the path, but if the ATOM ``DEFAULT`` appears in ``.OBLIST``,
    the OBLIST *following* it is used instead (ZAP relies on this to land new
    symbols in UNDEFINED rather than its LOCALS oblist)."""
    stk = interp.lvals.get("OBLIST") if interp is not None else None
    if stk:
        items = getattr(stk[-1], "items", None) or ()
        for k, o in enumerate(items):
            if isinstance(o, T.Atom) and o.name == "DEFAULT":
                for nxt in items[k + 1 :]:  # the OBLIST after DEFAULT
                    if getattr(nxt, "type_name", None) == "OBLIST":
                        return nxt
                break
    return path[0]


class Reader:
    def __init__(
        self,
        text: str,
        interp=None,
        eval_pct=True,
        table_atom="READ-TABLE",
        read_table=None,
        radix=10,
        eof_closes=False,
    ):
        self.s = text
        self.i = 0
        self.n = len(text)
        # eof_closes: end-of-input closes any open structure instead of
        # erroring -- MDL 55's reader behavior, oracle-verified for PARSE
        # (<PARSE "("> is ()); file loads keep the strict default until the
        # wider surface is oracle-checked.
        self.eof_closes = eof_closes
        self.interp = interp  # when set, honor an active <BLOCK> read path
        # MIM reads `OBJECT:DECL` as an ADECL -- `AP:ATOM`, `L:<PRIMTYPE LIST>`,
        # even `<1 .CODE>:FORM` -- where 55/105 reads ':' as an ordinary
        # constituent and makes `AP:ATOM` one ATOM of that name.  The two
        # readings are incompatible (our own PDP-10 compiler has 1396 atoms
        # like MOVE:ARG and BRANCH:TAG), so this follows the interpreter:
        # mim/dialect.py sets ._mim, and only then is `read` the ADECL one.
        self._adecl = bool(getattr(interp, "_mim", False))
        if self._adecl:
            self.read = self._read_adecl
        # input radix for FIXes (manual 2.6.1 / PARSE radix arg); 10 by default.
        # FLOATs and *octal* are always their own radix.  NOT clamped to >= 2:
        # the era simply multiplies by whatever it was given, so <PARSE "123" 0>
        # is 3 and <PARSE "123" 1> is 6 (see _int_in_radix).
        self.radix = radix if isinstance(radix, int) else 10
        # eval_pct: evaluate % / %% *immediately* during READ (ch17.1.1) -- MDL's
        # true semantics: `%E` means "use EVAL of E in place of E", at read time.
        # This is the default; it needs `interp`, so a Reader built without one
        # (pure parsing) still defers into a ReadEval node.  Read-one-eval-one in
        # the file loader makes the globals an earlier form defined available, and
        # the inline-macro idiom `%%<SETG ERR '<...>>` + `%,ERR` (zork-1979, ZAP)
        # works because the FORM is spliced into the body before DEFINE stores it.
        self.eval_pct = eval_pct
        # read-table (ch17.1.3): program-defined macro-characters.  The active
        # table is an explicit override, else the LVAL of table_atom (READ-TABLE
        # for READ, PARSE-TABLE for PARSE/LPARSE) if assigned, else none.
        self.table_atom = table_atom
        self._read_table = read_table
        # comment capture (manual 5.5 / 13): a ;comment is "remembered and
        # associated by READ with the place ... where it appeared".  While reading
        # a structure, _seq_stack's top is the (items, comments) being built, so a
        # comment is recorded at position len(items); a top-level comment (outside
        # any structure) lands in top_comment for the CHANNEL (13, GC-READ note).
        self._seq_stack = []
        self.top_comment = None

    def _macro_table(self):
        """The active read-macro VECTOR, or None (the common case -> no overhead)."""
        if self._read_table is not None:
            return self._read_table
        interp = self.interp
        if interp is None or self.table_atom is None:
            return None
        # asked per character: test the binding first -- raising and catching
        # an Unbound per character was 3M exceptions on a load (2026-08-15).
        # And asked CHEAPLY: assigned()-then-lval() walks the environment
        # twice per character (12M calls over a CI run), so the plain-context
        # case reads the binding stack once, directly.  The guarded contexts
        # -- <EVAL form env>, multiprocess, SPECIAL-CHECK -- keep the full
        # path, because each changes WHICH binding is current.
        if (
            not interp._env_ctx
            and not interp._multiproc
            and not interp.__dict__.get("_special_check")
        ):
            stk = interp.lvals.get(self.table_atom)
            if not stk:
                return None
            t = stk[-1]
            # UNASSIGNED (bound, no value) is a plain sentinel object, so the
            # isinstance below already rejects it -- stated so nobody reads
            # that as an accident.
            return t if isinstance(t, T._Seq) else None
        if not interp.assigned(self.table_atom):
            return None
        try:
            t = interp.lval(self.table_atom)
        except Exception:
            return None
        return t if isinstance(t, T._Seq) else None

    def _xlates_to_ws(self, c):
        """True if the read-table translates/aliases ``c`` to a whitespace
        character -- then it reads as a separator (consumed in _skip_ws)."""
        me = self._macro_entry(c)
        return me is not None and me[0] in ("xlate", "alias") and me[1] in _WS

    def _macro_entry(self, c):
        """The read-table action for character ``c`` (ch17.1.3.1), or None.

        Returns one of: ('xlate', ch)  translate c -> CHARACTER ch (then handle
        normally); ('alias', ch, brk)  give c the same *treatment* as ASCII ch
        (its lexical class), breaking iff brk -- the ORIGINAL c is what ends up in
        the token, not ch; ('apply', fn, brk)  APPLY fn to the CHARACTER, a break
        char iff brk.

        A FIX entry is the ASCII value of the character whose treatment to borrow
        (ch17.1.3.1: "given the same treatment as the character with the ASCII
        value of the FIX") -- e.g. a table whose entries are all the ASCII value
        of A makes every character a constituent, but each character keeps its
        own identity."""
        table = self._macro_table()
        if table is None:
            return None
        idx = ord(c)  # element = <NTH table <+ 1 <ASCII c>>>
        # Read the one element DIRECTLY rather than through table.items, which
        # for a VECTOR is a store slice -- a fresh 128+-element copy PER
        # CHARACTER while a read table is active.  Sampled at 5.3% of an era
        # compiler load in types.items, most of it from this line; the era
        # semantics is <NTH table i>, one element, which is what this is.
        try:
            e = table.nth(idx + 1)
        except Exception:
            return None
        if e is None:
            return None
        if isinstance(e, T.Fix):
            if e.value == 0:
                return None
            return ("alias", chr(e.value & 0x7F), True)
        if isinstance(e, T.Character):
            return ("xlate", e.ch)
        if T.is_applicable(e):
            return ("apply", e, True)
        if isinstance(e, T._Seq) and e.type_name == "LIST" and e.items:
            inner = e.items[0]
            if isinstance(inner, T.Fix):
                return ("alias", chr(inner.value & 0x7F), False)
            if T.is_applicable(inner):
                return ("apply", inner, False)
        # MIM's read-table entry is a VECTOR.  Its format is not written down
        # (mim.txt promises "more on this in a bit" and the document ends
        # first), so it is read from the ONE the corpus builds -- COMPDEC's,
        # installing its own backquote reader under the MIM arm of the same
        # <TYPEPRIM FIX> test used elsewhere:
        #     <PUT .READ-TABLE ,BQ+1 [!\` <ASCII !\`> T ,BQ-RD <>]>
        #     ... the 55 arm next to it being <PUT .READ-TABLE ,BQ+1 ,BQ-RD>
        # so element 4 is the macro the bare entry would have been, and
        # element 3 the break flag a bare applicable gets implicitly.
        if self._adecl and isinstance(e, T._Seq) and e.type_name == "VECTOR":
            it = e.items
            if len(it) >= 4 and T.is_applicable(it[3]):
                return ("apply", it[3], not T.is_false(it[2]))
        return None

    def _run_read_macro(self, fn, c):
        """A macro-character's function is APPLYed to the CHARACTER (ch17.1.3.1).
        Its result is what was read; a SPLICE result asks the caller to splice
        its (PRIMTYPE LIST) elements in.  While it runs, <READ> continues from
        this reader (so a routine like <LIST COLON <READ>> works)."""
        from . import eval as _ev

        self.i += 1  # consume the macro character
        prev = getattr(self.interp, "_active_reader", None)
        self.interp._active_reader = self
        try:
            return _ev.apply_evaluated(self.interp, fn, [T.Character(c)])
        finally:
            self.interp._active_reader = prev

    def _intern_bare(self, name: str) -> "T.Atom":
        """Resolve a bare PNAME against the reader's current OBLIST path -- MDL's
        ``.OBLIST`` mechanism (manual ch.15).

        Search the path oblists in order and reuse the first interned atom found;
        a builtin/global resolves in the default namespace -- but ONLY when ROOT is
        on the path (manual ch.15.5): the SUBRs/default globals live in (or via)
        ROOT, so a program that rebinds ``.OBLIST`` without ROOT (e.g. ZAP's
        ``(.LOCALS ,GLOBALS DEFAULT <GET UNDEFINED OBLIST>)``) deliberately hides
        them and a bare name must intern fresh.  Otherwise intern the PNAME into the
        path's FIRST oblist (or the one after a DEFAULT marker, 15.3).  ``<BLOCK>``
        rebinds the path (e.g. ``(FLAG INITIAL ROOT)`` in rooms.99), so a
        never-before-seen flag name is interned into FLAG -- the same atom dung.56
        reaches via ``KITCHEN-WINDOW!-FLAG`` -- while known atoms stay in default."""
        interp = self.interp
        path = _oblist_path(interp)
        if not path:
            return T.Atom(name, None)
        for ob in path:
            a = ob.find(name)
            if a is not None:
                return a
        # default-namespace builtins/globals are reachable only through ROOT; if the
        # active path includes ROOT, a bare known name resolves to the default atom.
        if any(getattr(ob, "name", None) == "ROOT" for ob in path) and interp.gassigned(name, None):
            return T.Atom(name, None)
        # new atom: first oblist of the path, or the one after a DEFAULT marker (15.3)
        return _intern(_default_insert_oblist(interp, path), name)

    def _intern_trailer(self, name: str, parts: "list[str]") -> "T.Atom":
        """Intern a trailered ``PNAME!-A!-B...`` (ch15.3), sharing one atom per
        (pname, oblist) so trailered references and block-interned atoms unify.

        ``parts`` is the trailer chain left-to-right.  The RIGHTMOST component
        resolves as a plain oblist name; each component leftward is an ATOM
        looked up (created and inserted if absent) in the oblist resolved so
        far, and the OBLIST *named by* that atom -- its OBLIST association,
        created 13-bucket if absent -- carries the resolution one step left."""
        interp = self.interp
        # ROOT's PNAME is the empty string, so an empty trailer ``NAME!-`` means
        # ``NAME!-ROOT`` (ch15) -- the SUBR oblist, oblist tag None.  Programs pin a
        # builtin past local rebinding this way, e.g. <RETURN!- ...> in ZILCH macros.
        oblist_name = parts[-1] or "ROOT"
        obls = getattr(interp, "oblists", None)
        if obls is None:
            tag = "!-".join(parts[:-1] + [oblist_name])
            return T.Atom(name, tag)
        from .subrs.oblist import get_oblist, oblist_named_by

        if not parts[-1]:
            # the empty trailer IS ROOT, whatever .OBLIST is (op.mud's whole
            # body reads NEWTYPE!- / SETG!- / ENDBLOCK!- inside a <BLOCK
            # (OP-only)>; the 55 reads TYPE!- under <BLOCK (.ZZ)> fine)
            ob = get_oblist(interp, "ROOT")
        else:
            # a named trailer: the rightmost component is an ATOM read in
            # the usual way (looked up along .OBLIST, made in the default if
            # new) and the OBLIST is the one it NAMES -- so ``QQ!-NEWOB``
            # leaves <GET NEWOB OBLIST> the oblist and <GET <that> OBLIST>
            # the atom, NEWOB interned in <1 .OBLIST> (15.3; the 55)
            ob = oblist_named_by(interp, self._intern_bare(oblist_name))
        for comp in reversed(parts[:-1]):
            ob = oblist_named_by(interp, _intern(ob, comp))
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

        A program-defined read-table may promote an otherwise-ignorable character
        (whitespace, or ``;``) to a significant token; such a character is left
        for ``read()`` to dispatch instead of being skipped here.
        """
        # the active read-table, if any -- consulted only when one is set, so the
        # common (no-table) whitespace skip stays a plain membership test
        table = self._macro_table() if self.interp is not None else None
        while self.i < self.n:
            c = self.s[self.i]
            if c in _WS:
                if table is not None and self._macro_entry(c) is not None:
                    break  # the read-table makes this whitespace significant
                self.i += 1
            elif (
                c == "\x03"
                and getattr(self, "_nbin_words", None) is not None
                and all(ch in "\x03\x00" for ch in self.s[self.i :])
            ):
                # ITS pads a text file's last word with ^C: pad at the tail is
                # end-of-file, not the start of an NBIN binary portion (19.8)
                self.i = self.n
            elif c == "\\" and (self.i + 1 >= self.n or self.s[self.i + 1] in "\n\r"):
                # a lone '\' at the end of a line: a page/section separator in
                # the sources.  Only before a NEWLINE -- 2.6.3.3 makes backslash
                # an escape for ANY character, so `\ ` is the ATOM whose PNAME
                # is one space (MIMC writes `<PUSH '\ >` for it), and _read_token
                # must see it.
                self.i += 1
            elif table is not None and c not in _WS and c not in '<([{">' and self._xlates_to_ws(c):
                # a read-table entry that TRANSLATES a non-whitespace character
                # to whitespace makes it a separator -- e.g. the assembler's
                # backquote (CODING sets slot 96+1 to CHARACTER space), a
                # readability marker before opcodes that must vanish so the
                # opcode atom is read on its own (ch17.1.3.1)
                self.i += 1
            elif c == ";":
                # ';' is the built-in comment reader of the DEFAULT read-table; a
                # program-defined read-table may override it (e.g. ZAP's
                # FLUSH-COMMENT), in which case leave it for read() to dispatch.
                if table is not None and self._macro_entry(";") is not None:
                    break
                self.i += 1
                cobj = self.read()  # the single object that is the comment (5.5)
                # remember it: on the structure being read (at the current
                # position -- it follows the len(items)-th element) or, at top
                # level, as the channel comment (13).
                if self._seq_stack:
                    items, comments = self._seq_stack[-1]
                    comments.append((len(items), cobj))
                else:
                    self.top_comment = cobj
            else:
                break

    # -- public -------------------------------------------------------------
    def at_end(self) -> bool:
        self._skip_ws()
        return self.i >= self.n

    def read_all(self):
        out = []
        while not self.at_end():
            # _read_element splices a SPLICE returned by a top-level read-macro and
            # drops %%form (_SKIP), exactly as inside a structure (ch17.1.3.1)
            self._read_element(out)
        return out

    def _read_adecl(self) -> T.Object:
        """``read`` on a MIM interpreter: an object, then its ADECL if one
        follows -- ``AP:ATOM``, ``L:<PRIMTYPE LIST>``, ``<1 .CODE>:FORM``.

        The result is a real ADECL: a two-element VECTOR of the object and its
        DECL, CHTYPEd to ADECL.  Two elements exactly, because MIMC says so --
        PASS1 answers a longer one with <COMPILE-ERROR "Bad ADECL:  " .OBJ>
        and reads <1 .OBJ> and <2 .OBJ> (pass1.mud:249).

        It MATTERS that the DECL survives.  MIMC's own hash.mud declares
        <DEFINE HASH-ATOM (ATM:ATOM POS:FIX)> and carries NO #DECL at all, so
        the ADECL is the only statement of POS's type; dropping it (which this
        did until 2026-09-16) left MIMC unable to open-code <+ .POS ,ONE-IN-LH>
        and doubled the function's compiled length."""
        obj = Reader.read(self)
        while self.i < self.n and self.s[self.i] == ":":
            self.i += 1
            decl = Reader.read(self)
            v = T.Vector([obj, decl])
            v.type_name = "ADECL"
            obj = v
        return obj

    def read(self) -> T.Object:
        self._skip_ws()
        if self.i >= self.n:
            raise ReadError("unexpected end of input")
        c = self.s[self.i]

        # read-table macro-characters (ch17.1.3): a no-op unless a table is set.
        me = self._macro_entry(c) if self.interp is not None else None
        if me is not None:
            if me[0] == "apply":  # a reader-macro / break character
                return self._run_read_macro(me[1], c)
            c = me[1]  # translate / alias: dispatch on it

        if c == "\x03" and getattr(self, "_nbin_words", None) is not None:
            return self._read_nbin_rsubr()  # NBIN binary portion (ch19.8)
        if c == "<":
            return self._read_seq("<", ">", T.Form)
        if c == "(":
            return self._read_seq("(", ")", T.List)
        if c == "[":
            return self._read_seq("[", "]", T.Vector)
        if c == '"':
            return self._read_string()
        if c == ".":
            num = self._try_number()  # .5 -> float
            if num is not None:
                return num
            self.i += 1  # .X -> <LVAL X> (incl. .1ST)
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
            raise ReadError(f"'{c}' read-macro is a Phase-4 game extension, not yet supported")
        # otherwise: a token (atom / number / octal / char-name)
        return self._read_token()

    # -- structures ---------------------------------------------------------
    def _read_seq(self, open_c, close_c, cls):
        assert self.s[self.i] == open_c
        self.i += 1
        items = []
        comments = []
        self._seq_stack.append((items, comments))
        try:
            while True:
                self._skip_ws()
                if self.i >= self.n:
                    if self.eof_closes:  # MDL 55: EOF closes what is open
                        struct = cls(items)
                        if comments:
                            self._attach_comments(struct, comments)
                        return struct
                    raise ReadError(f"missing '{close_c}'")
                if self.s[self.i] == close_c:
                    self.i += 1
                    struct = cls(items)
                    if comments:
                        self._attach_comments(struct, comments)
                    return struct
                self._read_element(items)
        finally:
            self._seq_stack.pop()

    def _attach_comments(self, struct, comments):
        """Associate each captured ``(position, comment)`` with the structure, per
        manual 13: a comment following the P-th element is ``<PUT <REST struct P-1>
        COMMENT comment>`` -- keyed on the REST-view, so ``<GET <REST struct P-1>
        COMMENT>`` finds it (see the ``![A B C ;"..." D E]`` example)."""
        if self.interp is None:
            return
        from .subrs.assoc import putprop

        ind = _COMMENT_ATOM  # canonical, un-interned (see below)
        for p, cobj in comments:
            view = struct.view(p - 1) if p >= 1 else struct.view(0)
            putprop(self.interp, view, ind, cobj)

    def _read_element(self, items):
        """Read one element into ``items``.  A SPLICE *returned by a read-macro*
        (ch17.1.3.1) has its elements spliced in; a literal ``#SPLICE (...)`` read
        as data is appended as-is (so e.g. a read-macro FUNCTION can RETURN
        ``#SPLICE ()`` to contribute nothing -- ZAP's FLUSH-COMMENT)."""
        c0 = self.s[self.i] if self.i < self.n else ""
        me = self._macro_entry(c0) if (c0 and self.interp is not None) else None
        from_macro = me is not None and me[0] == "apply"
        obj = self.read()
        if obj is _SKIP:  # %%form: evaluated, splices nothing
            return
        if from_macro and getattr(obj, "type_name", None) == "SPLICE":
            items.extend(obj.items)
        else:
            items.append(obj)

    def _read_bang(self):
        """Handle the '!' family: ![ uvector, !< segment, !.X/!,X segment, !\\ char."""
        nxt = self._peek(1)
        # 17.1.3.1: a read table's second half -- element <+ 129 <ASCII c>> is
        # the treatment of the pair !c: an APPLICABLE there is applied to
        # the CHARACTER and its value is what was read (a SPLICE splices)
        table = self._macro_table()
        if table is not None and nxt:
            idx = 128 + ord(nxt)  # 0-based: element 129+ASCII
            items = table.items
            if idx < len(items):
                e = items[idx]
                fn = None
                if T.is_applicable(e):
                    fn = e
                elif (
                    isinstance(e, T._Seq)
                    and e.type_name == "LIST"
                    and e.items
                    and T.is_applicable(e.items[0])
                ):
                    fn = e.items[0]
                if fn is not None:
                    self.i += 1  # the '!'; the macro consumes c
                    return self._run_read_macro(fn, nxt)
        if nxt == "[":
            self.i += 1  # consume '!', leaving '['
            return self._read_uvector()
        if nxt == "\\":
            self.i += 2  # consume '!\'
            ch = self._next()
            if ch == "":
                raise ReadError("EOF after !\\")
            if ch == "\\":
                # The character may itself be backslash-escaped: `!\\ ` is the
                # CHARACTER space and `!\\\` the CHARACTER backslash.  MDL 55
                # (2026-09-15): <ASCII <1 '(!\\ X)>> is 32, <ASCII <1 '(!\\\ X)>>
                # is 92, both LISTs of length 2.  This is how grload.mud's
                # `<MAPRET !\\\ .C>` yields two values on the era; pymdl used
                # to get the same count by swallowing the `\ ` as a divider.
                ch = self._next()
                if ch == "":
                    raise ReadError("EOF after !\\\\")
            return T.Character(ch)
        if nxt == '"':
            # the archaic CHARACTER notation !"c (pre-!\ syntax; era tool
            # sources like subrfy.mud still carry it)
            self.i += 2
            ch = self._next()
            if ch == "":
                raise ReadError('EOF after !"')
            return T.Character(ch)
        if nxt == "<":
            self.i += 1  # consume '!', leaving '<'
            return self._read_segment_form()
        if nxt in ".,'":
            # ch7.7.1: "The pointed brackets can be implicit, as in the period
            # and comma notation for LVAL and GVAL" -- so !.FOO IS !<LVAL FOO>,
            # a two-element SEGMENT, not a SEGMENT wrapping one FORM.  The '!'
            # CHTYPEs the object that follows; it does not enclose it.  MDLLIB's
            # CASE depends on this: its segment clauses reach <1 .EXPR> for the
            # QUOTE and <2 .EXPR> for the structure behind it.
            self.i += 1  # consume '!', the macro reads next
            inner = self.read()
            if isinstance(inner, T.Form):
                return T.Segment(list(inner.items))
            return T.Segment([inner])
        # a bare '!' before anything else is DROPPED: mdl105 reads (!5 6)
        # as (5 6), (!FOO 7) as (FOO 7) and (!(1 2) 3) as ((1 2) 3) -- the
        # manual's 7.7.1 lists only !<...>, !. and !, as SEGMENT formers,
        # and the oracle confirms there is no literal-segment reading
        # (2026-08-29).  pymdl invented a SEGMENT of the next object here,
        # which SPLICED a literal list where the era keeps it whole.
        self.i += 1
        return self.read()

    def _read_uvector(self):
        assert self.s[self.i] == "["
        self.i += 1
        items = []
        comments = []
        self._seq_stack.append((items, comments))  # capture ;comments by position
        try:
            while True:
                self._skip_ws()
                if self.i >= self.n:
                    if self.eof_closes:  # MDL 55: EOF closes what is open
                        struct = T.Uvector(items)
                        if comments:
                            self._attach_comments(struct, comments)
                        return struct
                    raise ReadError("missing '!]'")
                closed = self.s[self.i] == "!" and self._peek(1) == "]"
                if not closed and self.s[self.i] == "!":
                    # the '!' of '!]' is decoration and the era reader let
                    # whitespace intervene: cargen.fbin's own 0SKPS table
                    # ends "`SKIPE !\\n]" and the era loaded it
                    j = self.i + 1
                    while j < self.n and self.s[j] in " \t\n\r\x0c":
                        j += 1
                    if j < self.n and self.s[j] == "]":
                        self.i = j + 1
                        struct = T.Uvector(items)
                        if comments:
                            self._attach_comments(struct, comments)
                        return struct
                if closed or self.s[self.i] == "]":  # tolerate a plain ']' close
                    self.i += 2 if closed else 1
                    struct = T.Uvector(_uniform(items))
                    if comments:
                        self._attach_comments(struct, comments)
                    return struct
                self._read_element(items)
        finally:
            self._seq_stack.pop()

    def _read_segment_form(self):
        assert self.s[self.i] == "<"
        self.i += 1
        items = []
        comments = []
        self._seq_stack.append((items, comments))  # capture ;comments by position
        try:
            while True:
                self._skip_ws()
                if self.i >= self.n:
                    raise ReadError("missing '!>'")
                closed = self.s[self.i] == "!" and self._peek(1) == ">"
                if closed or self.s[self.i] == ">":  # tolerate a plain '>' close
                    self.i += 2 if closed else 1
                    struct = T.Segment(items)
                    if comments:
                        self._attach_comments(struct, comments)
                    return struct
                items.append(self.read())
        finally:
            self._seq_stack.pop()

    def _read_string(self):
        assert self.s[self.i] == '"'
        self.i += 1
        buf = []
        while True:
            if self.i >= self.n:
                raise ReadError("unterminated string")
            c = self.s[self.i]
            self.i += 1
            if c == "\\":
                if self.i >= self.n:
                    raise ReadError("EOF after backslash in string")
                buf.append(self.s[self.i])
                self.i += 1
            elif c == '"':
                return T.String("".join(buf))
            else:
                buf.append(c)

    def _read_typed(self):
        """#TYPE obj  ->  CHTYPE obj to TYPE.

        Special game form  #TYPE { a b c }  ->  the constructor call <TYPE a b c>
        (this is how a game's #ROOM{...}/#EXIT{...}/#FIND-OBJ{...} templates
        read).
        """
        self._skip_ws()
        name = self._read_token()
        # #n {elts} -- a BYTES of byte-size n (7.2.5/7.6.7), e.g. #3 {4 1 7}
        if isinstance(name, T.Fix):
            self._skip_ws()
            if self._peek() == "{":
                return T.Bytes(self._read_braced(), name.value)
            raise ReadError("#n must be followed by { ... } (a BYTES)")
        if not isinstance(name, T.Atom):
            raise ReadError("#TYPE expects a type name")
        self._skip_ws()
        if self._peek() == "{":
            args = self._read_braced()
            return T.Form([name] + args)
        if name.name == "BYTES":
            # legacy/back-compat: #BYTES [elts] (size 8) or #BYTES n [elts]
            first = self.read()
            size = 8
            if isinstance(first, T.Fix):
                size = first.value
                self._skip_ws()
                first = self.read()
            elts = list(first.items) if isinstance(first, T._Seq) else [first]
            return T.Bytes(elts, size)
        if name.name == "PROCESS":
            raise ReadError("a PROCESS cannot be read in by READ (ch20.1)")
        obj = self.read()
        if name.name == "FALSE":
            return T.False_(obj.items if isinstance(obj, T._Seq) else [obj])
        if name.name in ("FUNCTION", "MACRO") and isinstance(obj, T._Seq):
            # #FUNCTION ((args) body...) must be an applicable FUNCTION object
            # (items[0]=arglist, rest=body) -- not a LIST whose body gets EVALed.
            fn = T.Function(list(obj.items))
            fn.type_name = name.name
            return fn
        # §6.3.4: a #TYPE literal must name a real TYPE whose TYPEPRIM equals the
        # object's PRIMTYPE -- the same check <CHTYPE> makes.  (Only when interp-aware;
        # a bare Reader with no type registry stays lenient.)
        if self.interp is not None:
            from .subrs.type_ops import _typeprim_of

            tp = _typeprim_of(self.interp, name.name)
            if tp is None:
                raise ReadError(f"#{name.name}: not a TYPE (6.3.4)")
            op = getattr(obj, "primtype", None)
            # `tp` came from the TYPE table, which a dialect may have rewritten
            # (MIM gives WORD PRIMTYPE FIX), while `op` is the Python storage
            # class and still says WORD.  Put the object's side through the
            # same table, exactly as CHTYPE does -- otherwise MIMC's own
            # `<SETG 32MASK #WORD *37777777777*>` cannot be READ.
            _over = getattr(self.interp, "_mim_primtypes", None)
            if _over is not None:
                op = _over.get(getattr(obj, "type_name", None), _over.get(op, op))
            if op != tp:
                raise ReadError(
                    f"#{name.name}: PRIMTYPE of object is not TYPEPRIM of the TYPE (6.3.4)"
                )
            # 14.6: a #TYPE literal for a DECLed NEWTYPE is checked like CHTYPE
            # ("#COMPLEX-NUMBER [1.0 2]" is an error when checking is on)
            from .subrs.type_ops import check_newtype_decl

            check_newtype_decl(self.interp, obj, name)
        # CHTYPE semantics: a NEW object of the new TYPE -- never mutate what was
        # read, which may be a shared/interned object.  (#DISMISS T in DEBUGR's
        # source must not retype the interned atom T for everyone.)
        if isinstance(obj, T.Atom):
            from .subrs.type_ops import _shallow_copy

            obj = _shallow_copy(obj)
        return obj.chtype(name.name)

    def _read_nbin_rsubr(self):
        """The NBIN binary portion (ch19.8): "the start of a binary portion is
        signalled to READ by the character control-C".  Reverse-engineered from
        the era object files (the channel serves 5-chars-per-word text over
        ``_nbin_words``, so char position i is word i//5):

            ^C  (pad to word boundary)
            N                          ; code length in words
            N words of PDP-10 code
            [0 name decl refs...]      ; the RSUBR VECTOR tail, as TEXT --
                                       ;   element 1 is a placeholder for the code
            (pad) L                    ; fixup block length, counting the release
            release                    ; e.g. 55
            L-1 fixup words            ; the ch19.9 "fast internal format"

        Returns the assembled RSUBR: the vector with a #CODE UVECTOR in slot 1,
        CHTYPEd to RSUBR.  When .KEEP-FIXUPS is bound and true, the fixups are
        kept via an association between the RSUBR and the ATOM RSUBR (19.9)."""
        words = self._nbin_words
        W36 = (1 << 36) - 1

        def sfix(w):
            w &= W36
            return T.Fix(w - (1 << 36) if w & (1 << 35) else w)

        self.i += 1  # past the ^C
        wp = (self.i + 4) // 5  # next word boundary
        n = words[wp] & W36
        code = T.Uvector([sfix(w) for w in words[wp + 1 : wp + 1 + n]])
        code.type_name = "CODE"
        self.i = (wp + 1 + n) * 5
        vec = self.read()  # the textual [0 name decl refs...]
        if isinstance(vec, T.Vector) and vec.length() >= 1:
            vec.set(1, code)  # the 0 placeholder -> the code
        wq = (self.i + 4) // 5  # fixup block, word-aligned
        L = words[wq] & W36
        fixups = T.Uvector([sfix(w) for w in words[wq + 1 : wq + 1 + L]])
        self.i = (wq + 1 + L) * 5
        rsubr = vec.chtype("RSUBR") if isinstance(vec, T.Vector) else vec
        ip = self.interp
        if ip is not None and fixups.length() > 1:
            # the era loader APPLIED fixups on every load (ch19.9) -- the
            # mechanism that let a binary compiled for one MUDDLE run on the
            # next; KEEP-FIXUPS below only controls retention
            from .pdp10 import apply_fixups

            try:
                apply_fixups(ip, code, fixups)
            except Exception:
                pass  # unresolvable: keep dumped words
        if ip is not None:
            try:
                keep = ip.assigned("KEEP-FIXUPS") and not T.is_false(ip.lval("KEEP-FIXUPS"))
            except Exception:
                keep = False
            if keep:  # 19.9: (rsubr RSUBR) association
                from .subrs.assoc import putprop

                putprop(ip, rsubr, T.Atom("RSUBR"), fixups)
        return rsubr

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
            if c == "\\":  # escape next char into atom
                self.i += 1
                if self.i < self.n:
                    buf.append(self.s[self.i])
                    self.i += 1
                continue
            if c == "!" and self._peek(1) == "-":  # OBLIST trailer
                break
            # read-table entry for this character (mid-token), if any
            me = self._macro_entry(c) if self.interp is not None else None
            if me is not None:
                kind = me[0]
                if kind == "xlate":  # translate -> add the CHARACTER
                    buf.append(me[1])
                    self.i += 1
                    continue
                if kind == "alias":  # borrow another char's treatment
                    ch, brk = me[1], me[2]
                    if brk and not _is_constituent(ch):
                        break  # a break alias terminates the token
                    # the alias gives c a class (constituent here); keep ORIGINAL c
                    buf.append(c)
                    self.i += 1
                    continue
                if kind == "apply":  # non-break macro -> part of token
                    if not me[2]:
                        buf.append(c)
                        self.i += 1
                        continue
                    break  # a break macro terminates the token
            if c == ".":
                # '.' is the LVAL prefix only at token START (handled in read());
                # mid-token it is part of the PNAME -- UNIQ.SIZE is one ATOM (the
                # era sources depend on it, e.g. CLEAN's hash machinery).
                buf.append(c)
                self.i += 1
                continue
            if c == ":" and self._adecl:
                break  # MIM: ':' opens an ADECL, so it ends the PNAME
            if not _is_constituent(c):
                break
            buf.append(c)
            self.i += 1
        tok = "".join(buf)
        # optional OBLIST trailer  FOO!-OBL, recursively FOO!-A!-OBL (ch15.3)
        trailer = None
        if self._peek() == "!" and self._peek(1) == "-":
            trailer = []
            while self._peek() == "!" and self._peek(1) == "-":
                self.i += 2
                tbuf = []
                while self.i < self.n and _is_constituent(self.s[self.i]):
                    tbuf.append(self.s[self.i])
                    self.i += 1
                trailer.append("".join(tbuf))
        if tok == "" and trailer is None:
            raise ReadError(f"empty token at {start}")
        # a non-decimal input radix reads the token's digits in that radix --
        # digits being 0-9 only (see _RDIGITS), so "FF" stays an ATOM as it does
        # on the 55.  The regex number path only sees leading digits.
        if trailer is None and self.radix != 10:
            v = _int_in_radix(tok, self.radix)
            if v is not None:
                return T.Fix(v)
        if self.interp is not None:  # intern via the OBLIST path
            a = (
                self._intern_trailer(tok, trailer)
                if trailer is not None
                else self._intern_bare(tok)
            )
            if isinstance(a, T.Link):  # a LINK substitutes its value
                return a.value
            return a
        return T.Atom(tok, "!-".join(trailer) if trailer is not None else None)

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
        if _is_constituent(after) or after in ("\\", "."):
            # e.g. "1ADD" / "1?" -> atom; a further '.' continues the token
            # too: 1.2.345 is ONE ATOM (the 55 prints it \1.2.345)
            return None
        tok = m.group(0)
        val = _parse_number(tok, self.radix)
        if val is None:
            return None
        self.i = end
        return val


# The reader's digits are '0'..'9' and nothing else, at EVERY radix -- the same
# `'0' + d` arithmetic PRINT does (printer._DIGITS), read backwards.  MDL 55
# (2026-08-16): <PARSE "FF" 16> answers the ATOM FF and <PARSE "ABC" 16> the
# ATOM ABC, not 255 and 2748; <PARSE "1:" 16> is the ATOM `1:` as well, because
# ':' is not in the token's digit run.  So a radix above 10 is PRINT-ONLY on
# both sides: the era can print a FIX it cannot read back.
_RDIGITS = "0123456789"


def _int_in_radix(tok: str, radix: int):
    """The integer value of TOK read in RADIX, or None if TOK is not made of
    digits.

    The era runs `val = val*radix + (ch - '0')` over the token and checks
    NOTHING else -- not that a digit is less than the radix, not that the radix
    is sane.  MDL 55 (2026-08-16):

        <PARSE "123" 3>    18     (1*3+2 = 5, 5*3+3 = 18 -- '3' is taken)
        <PARSE "123" 1>     6     (1, 1+2 = 3, 3+3 = 6)
        <PARSE "123" 0>     3     (the last digit: 0*0+3)
        <PARSE "123" -2>    3

    so this reproduces the arithmetic rather than validating it.  A character
    outside 0-9 still ends the attempt (the token is an ATOM then): the 55
    answers the ATOM FF to <PARSE "FF" 16>."""
    if not tok:
        return None
    body, neg = tok, False
    if body[0] in "+-":
        neg = body[0] == "-"
        body = body[1:]
    if not body:
        return None
    val = 0
    for ch in body:
        d = _RDIGITS.find(ch)
        if d < 0:
            return None
        val = val * radix + d
    return -val if neg else val


def _era_float(tok: str):
    """A float literal as the era READ built it (reader.mcr342 FLOATIT):
    the digits as ONE integer, times 10^(explicit exponent + implicit
    fraction exponent), computed in single precision (f36.read_float) --
    so `.1` is 0.09999999... exactly as on MDL 55, and the printed text
    round-trips against the live oracle.  None when the era conversion
    does not apply (mantissa past 35 bits, exponent out of range): the
    caller keeps the double (the recorded floats-are-doubles extension)."""
    from . import f36
    from .types import word_to_float

    body = tok
    sign = 1
    if body and body[0] in "+-":
        sign = -1 if body[0] == "-" else 1
        body = body[1:]
    mant, _, exp = body.lower().partition("e")
    try:
        e = int(exp) if exp else 0
    except ValueError:
        return None
    ip, _, fp = mant.partition(".")
    digits = ip + fp
    if not digits.isdigit():
        return None
    dnum = int(digits)
    if dnum >= (1 << 35):  # the era accumulator's range
        return None
    w = f36.read_float(dnum, e - len(fp))
    if w is None:
        return None
    if sign < 0:
        w = (-w) & f36.W36
    return T.Float(word_to_float(w))


def _parse_number(tok: str, radix: int = 10):
    """Return a Fix/Float for a numeric token, else None.  ``radix`` is the input
    radix for FIXes (PARSE radix arg); octal ``*..*`` and FLOATs are unaffected."""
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
    # a non-decimal input radix: FLOATs are still decimal, a trailing '.' still
    # forces decimal (10. == ten, manual 2.6.1), otherwise read the token's
    # 0-9 digits in the radix.
    if radix != 10:
        if "." in body and not body.endswith("."):
            f = _era_float(tok)
            if f is not None:
                return f
            try:
                return T.Float(float(tok))
            except ValueError:
                return None
        if body.endswith("."):
            d = body[:-1]
            return T.Fix(int(sign + d)) if d.isdigit() else None
        v = _int_in_radix(sign + body, radix)
        return T.Fix(v) if v is not None else None
    # float: has '.' (not just trailing) or an exponent
    has_dot = "." in body
    has_exp = "e" in body.lower()
    _FIXMAX = (1 << 35) - 1
    if has_exp or (has_dot and not body.endswith(".")):
        # scientific notation with an INTEGER mantissa and a POSITIVE exponent,
        # giving an in-range value, is a FIX -- not a FLOAT (manual 2.6.2):
        # 10E1 -> FIX 100, but 10E-1 -> FLOAT 1.0 and 1.0E2 -> FLOAT.
        if has_exp and not has_dot:
            mant, _, exp = body.lower().partition("e")
            try:
                e = int(exp)
            except ValueError:
                e = -1
            if mant.isdigit() and e > 0:
                v = int(sign + mant) * (10**e)
                if -_FIXMAX - 1 <= v <= _FIXMAX:
                    return T.Fix(v)
        f = _era_float(tok)
        if f is not None:
            return f
        try:
            return T.Float(float(tok))
        except ValueError:
            return None
    # decimal integer, possibly with a trailing '.' (radix marker)
    digits = body[:-1] if body.endswith(".") else body
    if digits and digits.isdigit():
        v = int(sign + digits)
        # the MAGNITUDE is what is checked, so -34359738368 (-2^35) is not a
        # writable literal on the 55 even though it is a representable FIX:
        # READ takes the digits first and 2^35 is already past the largest
        if int(digits) <= _FIXMAX:
            return T.Fix(v)
        # MANUAL vs ERA, and the era wins -- this project's standard.  2.6.1 says
        # "if you attempt to type in a FIX outside that range, READ converts
        # it to a FLOAT" -- but MDL 55 (2026-08-16) refuses to read it:
        #   34359738368     *ERROR* NUMBER-OUT-OF-RANGE READ
        #   -34359738368    *ERROR* NUMBER-OUT-OF-RANGE READ   (-2^35: the
        #                   digits are read as a MAGNITUDE first, and 2^35
        #                   is already past the largest FIX)
        # while 34359738367 and -34359738367 read as FIXes and 1e20 reads as
        # a FLOAT.  pymdl answered FLOAT 3.4359738E+10, following the manual.
        from .env import MDLError

        e = MDLError("NUMBER-OUT-OF-RANGE", T.Atom("READ"))
        e._era_args = [T.Atom("NUMBER-OUT-OF-RANGE", "ERRORS"), T.Atom("READ")]
        raise e
    return None


def read(text: str) -> T.Object:
    """Read a single MDL object from text."""
    return Reader(text).read()


def read_all(text: str, interp=None):
    """Read every MDL object from text.

    Pass ``interp`` whenever the objects will be EVALuated: without it the
    reader has no OBLIST path, so every ATOM comes back UNINTERNED -- a
    trailered ``T!-`` builds a fresh atom instead of resolving into ROOT, and
    the era-correct behaviour READ has (manual 15.5: the bare ``!-`` trailer
    "will always cause references to that OBLIST") is silently lost.  That
    gap is what the MDL 55 oracle's trailer rows were really seeing
    (2026-08-12); the interp-attached path already matched the era."""
    return Reader(text, interp).read_all()
