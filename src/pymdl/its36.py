"""Alan Bawden's "evacuated file format": 36-bit ITS words in 8-bit bytes.

The corpus's binary ITS files (LIBMUD .nlib databases, NBIN/FBIN object
files) were extracted from DUMP tapes by itstar, which stores each 36-bit
word either as five 7-bit ASCII bytes (bits 35-1, bit 0 = 0 — so PDP-10
ASCII text is directly readable) or, for words that can't be written that
way, as a five-byte escape: a lead byte 0o360-0o377 carrying bits 35-32,
then four 8-bit bytes.  A translation table maps a handful of 8-bit values
to 7-bit pairs (CR/LF and Lisp-machine 0o177 sequences).

Decoder transcribed from the format note in itstar's pack.c (Bawden, 1992).
"""

import re as _re

W36 = (1 << 36) - 1


def _seven_bit(b):
    """The one or two 7-bit bytes an input byte 0-0o357 decodes to."""
    if b <= 0o11 or 0o13 <= b <= 0o14 or 0o16 <= b <= 0o176:
        return (b,)
    if b == 0o12:
        return (0o15, 0o12)
    if b == 0o15:
        return (0o12,)
    if b == 0o177:
        return (0o177, 0o7)
    if 0o200 <= b <= 0o206:
        return (0o177, b - 0o200)
    if b == 0o207:
        return (0o177, 0o177)
    if 0o210 <= b <= 0o211:
        return (0o177, b - 0o200)
    if b == 0o212:
        return (0o177, 0o15)
    if 0o213 <= b <= 0o214:
        return (0o177, b - 0o200)
    if b == 0o215:
        return (0o177, 0o12)
    if 0o216 <= b <= 0o355:
        return (0o177, b - 0o200)
    if b == 0o356:
        return (0o15,)
    if b == 0o357:
        return (0o177,)
    raise ValueError("escape byte in 7-bit context: %o" % b)


# every byte 0-0o357's 7-bit expansion, precomputed (the _seven_bit ladder
# ran per byte; see decode's span note)
_SEV_TABLE = tuple(_seven_bit(b) for b in range(0o360))

# bytes that are NOT self-mapping singles: the multi-byte translation rows
# (LF, CR, 0o177 and the 0o2xx pairs) and the 0o36x escapes.  Everything
# between two specials decodes as itself, one 7-bit char per byte.
_SPECIAL_RE = _re.compile(rb"[\x0a\x0d\x7f-\xff]")


def decode(data):
    """Decode evacuated-format bytes to a list of 36-bit words (ints).

    SPAN-BULK: the first profile of a real era-compiler build showed this
    decoder as the single heaviest line (2.9s over ten files, one Python
    call per byte).  Clean spans -- runs with no translated byte and no
    escape, i.e. most of every file -- are now located with one C-speed
    regex search and assembled five stride-slices at a time; only the
    special bytes take the per-byte path, through a precomputed table.
    tests/test_its36_decode.py holds this to the straightforward reference
    decoder over the corpus itself.
    """
    words = []
    acc = []  # pending 7-bit chars of the current word
    i, n = 0, len(data)
    search = _SPECIAL_RE.search
    while i < n:
        m = search(data, i)
        end = m.start() if m else n
        if end > i:
            j = i
            if acc:  # top up the pending word from the span's front
                take = min(5 - len(acc), end - j)
                acc.extend(data[j : j + take])
                j += take
                if len(acc) == 5:
                    words.append(_asm(acc))
                    acc = []
            k = j + ((end - j) // 5) * 5
            if k > j:  # whole words, five parallel stride-slices
                words.extend(
                    (((a << 28) | (b << 21) | (c << 14) | (d << 7) | e) << 1) & W36
                    for a, b, c, d, e in zip(
                        data[j:k:5],
                        data[j + 1 : k : 5],
                        data[j + 2 : k : 5],
                        data[j + 3 : k : 5],
                        data[j + 4 : k : 5],
                    )
                )
            acc.extend(data[k:end])
            i = end
            continue
        b = data[i]
        if b >= 0o360:  # escaped full word: 4+8+8+8+8 bits
            if acc:
                # a partial 7-bit word is not legal here; era encoders pad
                # with ^C -- tolerate by padding the same way
                while len(acc) < 5:
                    acc.append(3)
                words.append(_asm(acc))
                acc = []
            if i + 4 >= n:
                # A TRUNCATED TRAILING ESCAPE: the escape byte is here but
                # fewer than its four data octets are.  This used to `break`,
                # dropping the word -- and the drop is real, not theoretical:
                # 42 of 3370 u36 files in the era archives end this way,
                # SAVEs among them.
                #
                # The missing octets are padded with ^C, the same way the
                # partial-word case a few lines above already pads.  MEASURED
                # against KLH10's wfconv (~/klh10), an external decoder:
                # mmemv.sav54 ends `... 00 00 00 00 F0 00 00 00`, and wfconv's
                # last word is 3 -- (0xF0 & 0xF)<<32 with three zero octets and
                # the fourth padded 3.  Zero-padding would give 0.
                #
                # Worth the note: wfconv's own usage text says "EOF on input
                # always zero-pads up to a PDP-10 word boundary", and for this
                # case that is not what it does.  RUNNING it settled what
                # reading it would have got wrong.
                tail = list(data[i + 1 : n]) + [3] * (4 - (n - i - 1))
                words.append(
                    ((b & 0xF) << 32) | (tail[0] << 24) | (tail[1] << 16) | (tail[2] << 8) | tail[3]
                )
                break
            words.append(
                ((b & 0xF) << 32)
                | (data[i + 1] << 24)
                | (data[i + 2] << 16)
                | (data[i + 3] << 8)
                | data[i + 4]
            )
            i += 5
            continue
        for c in _SEV_TABLE[b]:
            acc.append(c)
            if len(acc) == 5:
                words.append(_asm(acc))
                acc = []
        i += 1
    if acc:  # trailing partial word: pad with ^C
        while len(acc) < 5:
            acc.append(3)
        words.append(_asm(acc))
    return words


def _asm(chars):
    w = 0
    for c in chars:
        w = (w << 7) | (c & 0x7F)
    return (w << 1) & W36


def ascii_word(w):
    """The five 7-bit ASCII characters packed in word w (bits 35-1)."""
    return "".join(chr((w >> s) & 0x7F) for s in (29, 22, 15, 8, 1))


def sixbit_word(w):
    """The six SIXBIT characters packed in word w."""
    return "".join(chr(((w >> s) & 0o77) + 0o40) for s in (30, 24, 18, 12, 6, 0))


# safe 7-bit values that encode as themselves (one byte, decodes back to the
# same single char): everything except the translated 0o12/0o15/0o177 rows
_SAFE7 = set(range(0, 0o177)) - {0o12, 0o15}


def pack_stream(items):
    """Pack a mixed output stream -- single characters and raw 36-bit ints --
    into words.  Characters fill five 7-bit fields per word (bits 35-1, the
    ascii_word layout); an int flushes the partial character word first,
    padded with ^C the way era encoders pad, and rides through whole.  The
    tail is ^C-padded too (the Reader treats trailing ^C/NUL as EOF).  This
    is the write half of the NBIN mixed text/binary format (ch19.8)."""
    words, acc = [], []

    def flush(pad):
        if not acc:
            return
        while len(acc) < 5:
            acc.append(pad)
        words.append(sum((b & 0x7F) << s for b, s in zip(acc, (29, 22, 15, 8, 1))))
        del acc[:]

    for it in items:
        if isinstance(it, int):
            flush(0o3)
            words.append(it & W36)
        else:
            acc.append(ord(it) & 0x7F)
            if len(acc) == 5:
                flush(0)
    flush(0o3)
    return words


def encode(words):
    """Encode 36-bit words into evacuated-format bytes (the pack.c inverse).

    A word whose five 7-bit fields are all "safe" (identity rows of the
    translation table) and whose bit 0 is zero is written as five ASCII
    bytes -- so text stays readable, as Bawden's note asks of a good encoder;
    anything else is written as the five-byte 0o36x escape."""
    out = bytearray()
    for w in words:
        w &= W36
        if not w & 1:
            chars = [(w >> s) & 0x7F for s in (29, 22, 15, 8, 1)]
            if all(c in _SAFE7 for c in chars):
                out.extend(chars)
                continue
        out.append(0o360 | ((w >> 32) & 0xF))
        out.append((w >> 24) & 0xFF)
        out.append((w >> 16) & 0xFF)
        out.append((w >> 8) & 0xFF)
        out.append(w & 0xFF)
    return bytes(out)
