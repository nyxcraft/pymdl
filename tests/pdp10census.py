"""pytest plugin: which tests actually reach the PDP-10 layer, and by which door.

Wraps the emulator's production entry points and records, per test, which were
used.  Run:

    PYTHONPATH=src:<this dir> python -m pytest -q -p pdp10census
"""

import collections
import os

_HITS = collections.defaultdict(set)  # test nodeid -> {door}
_CUR = [None]
_COUNT = collections.Counter()  # door -> calls


def _wrap(mod, name):
    orig = getattr(mod, name, None)
    if orig is None:
        return

    def wrapper(*a, **k):
        _COUNT[name] += 1
        if _CUR[0]:
            _HITS[_CUR[0]].add(name)
        return orig(*a, **k)

    wrapper.__name__ = name
    setattr(mod, name, wrapper)


def pytest_configure(config):
    from pymdl import pdp10

    for door in (
        "execute_rsubr",
        "execute_pcode",
        "apply_fixups",
        "_machine_for",
        "_its_call",
        "_load_block",
    ):
        _wrap(pdp10, door)


def pytest_runtest_setup(item):
    _CUR[0] = item.nodeid


def pytest_sessionfinish(session, exitstatus):
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdp10-census.txt")
    byfile = collections.defaultdict(set)
    for nodeid, doors in _HITS.items():
        byfile[nodeid.split("::")[0]] |= doors
    with open(out, "w") as f:
        f.write("calls per door:\n")
        for d, n in _COUNT.most_common():
            f.write("  %-16s %d\n" % (d, n))
        f.write("\ntests that reached the emulator: %d\n" % len(_HITS))
        f.write("\nby test FILE:\n")
        for fn in sorted(byfile):
            f.write("  %-42s %s\n" % (fn, ",".join(sorted(byfile[fn]))))
        f.write("\nby test:\n")
        for nodeid in sorted(_HITS):
            f.write("  %-70s %s\n" % (nodeid, ",".join(sorted(_HITS[nodeid]))))
