"""The span-bulk its36 decoder against the straightforward reference.

The reference below is the original byte-at-a-time decoder, verbatim; the
production decoder must agree with it EXACTLY on random encodings, on the
translation-table edge bytes, and -- the gate that matters -- on real
corpus files, binaries included, when an archive is present.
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
