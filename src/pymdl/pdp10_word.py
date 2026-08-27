"""The PDP-10 word: its masks, its sign, and the encodings carried in it.

Split out of pdp10.py because two modules need it and neither should need the
other.  Nothing here CALLS into ITS or the interpreter -- SIXBIT is named for
what the ITS layer above does with it, but the encoding is the word's, not the
operating system's.  That is what lets this sit underneath both the CPU and
the OS layer without a cycle.
"""

W36 = (1 << 36) - 1
W18 = (1 << 18) - 1


def _sgn(w):
    w &= W36
    return w - (1 << 36) if w & (1 << 35) else w


def _word(v):
    return v & W36


def _sixbit(w):
    return "".join(chr(((w >> (30 - 6 * k)) & 0o77) + 0o40) for k in range(6)).strip()


def _sixbit_of(s):
    """SIXBIT for an ITS name: six characters, blank-padded.

    None when the string cannot BE one -- longer than six, or holding a
    character outside SIXBIT's printable range (ASCII 40 through 137, so
    lower case is out).  That is not a limitation to work around by
    truncating: a pymdl channel opened on a host path carries the whole path
    in its name slot, and six characters of it would be a plausible-looking
    lie where a failure is the truth."""
    if len(s) > 6:
        return None
    w = 0
    for c in (s + "      ")[:6]:
        v = ord(c) - 0o40
        if not 0 <= v <= 0o77:
            return None
        w = (w << 6) | v
    return w


# A DOUBLE LENGTH number (Processor Reference Manual, "Double Length Numbers"):
# the 70-bit magnitude lives in bits 1-35 of BOTH words, the sign in bit 0 of
# the high word, and a COPY of the sign in bit 0 of the low word.  So the value
# is (sign-extended high) * 2^35 + (low bits 1-35) -- not a plain 72-bit
# two's-complement, which is the detail that trips up every implementation.
# Used by MUL, DIV and the double-length shifts.
_DW_MAG = 0o377777777777  # bits 1-35


def _dw_get(hi, lo):
    """The arithmetic value of the double-length number in (hi, lo)."""
    return (_sgn(hi) << 35) | (lo & _DW_MAG)


def _dw_put(v):
    """(hi, lo) for the value v, with the sign copied into the low word."""
    h = (v >> 35) & W36
    lo = v & _DW_MAG
    if h & (1 << 35):
        lo |= 1 << 35
    return h, lo
