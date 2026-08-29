#!/usr/bin/env python3
"""Pure-emulator throughput: microseconds per emulated PDP-10 instruction.

WHY THIS EXISTS.  The emulator's cost was never actually known: bench_mdl
measures the INTERPRETER, and a cProfile of an era-compiler build reads as
though the emulator were half the run -- because Machine.step is RECURSIVE
(emulated compiled code calls back into MDL, which re-enters the machine),
so cumulative time counts every callback's interpreter work as emulator
time.  This runs a callback-free instruction loop instead, so what it times
is emulation and nothing else.

MEASURED 2026-08-29: 0.62 us/instruction (~1.6M instructions/sec) on a
MOVE/ADD/MOVEM/AOBJN mix -- which independently corroborates the A/B
recorded in pdp10.exec_op's docstring (exec_op plus every handler, 1.21s
over 1,860,240 instructions = 0.65 us).  An EC_RAW era-compiler build
executes 972,593 instructions, so emulation is ~0.6s of a ~10s build:
about 6%, NOT half.  Even an infinitely fast emulator wins 6%, which is
why the emulator is not where the optimising is (and nowhere near
justifying a C extension).

    PYTHONPATH=src python3 tools/emubench.py [iterations]
"""

import sys
import time

sys.path.insert(0, "src")

from pymdl.pdp10 import Halt, Machine


def build(n_iter):
    """A self-contained loop: MOVE / ADD / MOVEM / AOBJN, then HALT."""
    m = Machine(budget=10**9)
    m.ac[1] = ((-n_iter) & 0o777777) << 18  # AOBJN counter
    m.core[0o3000] = 0o123456
    m.core[0o3001] = 0o1
    for a, w in {
        0o1000: (0o200 << 27) | (2 << 23) | 0o3000,  # MOVE 2,3000
        0o1001: (0o270 << 27) | (2 << 23) | 0o3001,  # ADD 2,3001
        0o1002: (0o202 << 27) | (2 << 23) | 0o3002,  # MOVEM 2,3002
        0o1003: (0o252 << 27) | (1 << 23) | 0o1000,  # AOBJN 1,1000
        0o1004: 0o254200001004,  # HALT
    }.items():
        m.core[a] = w
    m.pc = 0o1000
    return m


def once(n_iter):
    m = build(n_iter)
    t0 = time.perf_counter()
    try:
        m.run()
    except Halt:
        pass
    return time.perf_counter() - t0, m.steps


def main(argv):
    n = int(argv[1]) if len(argv) > 1 else 200000
    dt, steps = min((once(n) for _ in range(3)), key=lambda r: r[0])
    print(
        "%d instructions in %.3fs = %.3f us/instruction (%.2f M instr/s)"
        % (steps, dt, 1e6 * dt / steps, steps / dt / 1e6)
    )


if __name__ == "__main__":
    main(sys.argv)
