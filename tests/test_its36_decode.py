"""The span-bulk its36 decoder against the straightforward reference.

The reference below is the original byte-at-a-time decoder; the production
decoder must agree with it EXACTLY on random encodings, on the
translation-table edge bytes, and on real corpus files.

READ THIS BEFORE TRUSTING THAT AGREEMENT.  The reference is pymdl's own
earlier implementation, so this file checks the span-bulk OPTIMISATION and
nothing else.  It is not an oracle for whether the decoding is RIGHT, and it
demonstrated the difference the hard way: both decoders dropped the final
word of a file ending in a truncated escape, agreed perfectly about it, and
this file stayed green for as long as the bug existed on both sides.

The external oracle is KLH10's `wfconv` (~/klh10), a decoder nobody here
wrote.  Measured against it, 2971 of 2971 u36 files in the era archives now
decode identically, the 42 that end in a truncated escape included.
`test_the_whole_archive_matches_klh10` runs that comparison when KLH10 is
built; it is the only check here that could have caught the bug it pins.
"""

import glob
import os
import random

from pymdl import its36
from pymdl.its36 import W36, _seven_bit


def _decode_ref(data):
    words = []
    acc = []
    i, n = 0, len(data)
    while i < n:
        b = data[i]
        if b >= 0o360:
            if acc:
                while len(acc) < 5:
                    acc.append(3)
                words.append(_asm(acc))
                acc = []
            if i + 4 >= n:
                # the missing octets are ^C-padded, not dropped and not
                # zero-padded -- see its36.decode, measured against KLH10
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
        for c in _seven_bit(b):
            acc.append(c)
            if len(acc) == 5:
                words.append(_asm(acc))
                acc = []
        i += 1
    if acc:
        while len(acc) < 5:
            acc.append(3)
        words.append(_asm(acc))
    return words


def _asm(chars):
    w = 0
    for c in chars:
        w = (w << 7) | (c & 0x7F)
    return (w << 1) & W36


def test_roundtrip_and_reference_on_random_words():
    rng = random.Random(20260829)
    words = [rng.randrange(1 << 36) for _ in range(4000)]
    # plus a run of pure-text words (safe 7-bit, low bit clear)
    words += [
        sum((0o101 + (i + k) % 26) << s for k, s in enumerate((29, 22, 15, 8, 1)))
        for i in range(2000)
    ]
    data = its36.encode(words)
    assert its36.decode(data) == _decode_ref(data) == words


def test_reference_on_translation_edges():
    rng = random.Random(7)
    # every byte value, shuffled, several times over -- exercises each
    # translation row, escapes mid-stream, and partial-word tails
    data = bytes(rng.randrange(256) for _ in range(6000))
    assert its36.decode(data) == _decode_ref(data)
    for tail in range(1, 6):
        assert its36.decode(data[:-tail]) == _decode_ref(data[:-tail])


def test_reference_on_the_corpus_itself():
    import pytest

    root = os.environ.get("PYMDL_ERA_CORPUS", os.path.expanduser("~/mdl-1971-1987/mdl"))
    if not os.path.isdir(root):
        pytest.skip("no era archive mounted")
    picks = []
    for pat in ("*/*.nbin", "*/*.fbin", "*/*/*.nbin", "*/*/*.fbin", "*/*/*.mud", "*/*.mud"):
        picks.extend(sorted(glob.glob(os.path.join(root, pat)))[:8])
    assert picks, "archive present but nothing matched"
    for f in picks[:40]:
        data = open(f, "rb").read()
        assert its36.decode(data) == _decode_ref(data), f


def test_a_truncated_trailing_escape_is_padded_not_dropped():
    """The bug both decoders shared.  A file ending in an escape byte with
    fewer than its four data octets used to have that word DROPPED.

    The expected value is not reasoned about here, it is what KLH10's wfconv
    answers for exactly this tail: mmemv.sav54 ends `00 00 00 00 F0 00 00 00`
    and wfconv's last word is 3 -- the escape's three present octets zero, the
    missing fourth padded with ^C.  Zero-padding would give 0, which is what
    made this worth measuring rather than deriving: wfconv's own usage text
    says it zero-pads at EOF, and for this case it does not."""
    data = bytes([0, 0, 0, 0, 0o360, 0, 0, 0])
    words = its36.decode(data)
    assert words[-1] == 3
    assert words == _decode_ref(data)


def test_the_whole_archive_matches_klh10():
    """The only check in this file that is not pymdl grading pymdl.

    KLH10's wfconv is an independent implementation of the same format.  Kept
    out of the default gate because it needs a built KLH10 and walks whole
    archives, but this is the comparison that matters -- a self-reference
    cannot find a shared wrong assumption, which is precisely the bug above."""
    import re
    import subprocess

    import pytest

    wf = os.path.expanduser("~/klh10/bld/lnx86-ks/wfconv")
    root = os.path.expanduser("~/mdl/build")
    if not (os.path.isfile(wf) and os.path.isdir(root)):
        pytest.skip("no KLH10 wfconv or no era build tree")
    checked = truncated = 0
    for dirpath, _, names in os.walk(root):
        if ".git" in dirpath.split(os.sep):
            continue
        for name in sorted(names):
            path = os.path.join(dirpath, name)
            try:
                data = open(path, "rb").read()
            except OSError:
                continue
            if not data or data[0] < 0o360:
                continue
            out = subprocess.run(
                [wf, "-uD"], input=data, capture_output=True, timeout=120
            ).stdout.decode("latin-1")
            theirs = []
            for line in out.splitlines():
                m = re.match(r"\s*(\d+):\s*(-?\d+),,\s*(-?\d+)", line)
                if m:
                    theirs.append((int(m.group(2), 8) << 18) | int(m.group(3), 8))
            assert its36.decode(data) == theirs, path
            checked += 1
            i, n = 0, len(data)
            while i < n:
                if data[i] >= 0o360:
                    if i + 4 >= n:
                        truncated += 1
                        break
                    i += 5
                else:
                    i += 1
    assert checked > 100, "archive present but almost nothing was compared"
    # the case that motivated this must actually OCCUR in what was compared,
    # or the gate is green for the wrong reason
    assert truncated > 0
