#!/usr/bin/env python3
"""Benchmark / stress workloads for the MDL interpreter, with profiling.

Each workload is a pure-MDL program: what is measured is the interpreter
interpreting, exactly as a user program exercises it -- dispatch, binding,
structures, MAPF, strings, the f36 float path, READ and PRINT.  Times are
the median of --reps runs of a fresh-interpreter workload (boot excluded).

    PYTHONPATH=src python3 tools/bench_mdl.py               # all, timed
    PYTHONPATH=src python3 tools/bench_mdl.py fib float     # a subset
    PYTHONPATH=src python3 tools/bench_mdl.py --profile fib # cProfile top

The numbers are for RELATIVE work -- before/after a change, run the same
subset interleaved (the load-measurement lesson: absolute wall times on a
busy machine mislead; medians of interleaved runs do not).

LEDGER of measured attempts (so nobody re-derives a negative):
  2026-08-29  __dict__.get -> plain attrs (eval hot path): ~12% on string,
              small elsewhere.  LANDED (3f2471c).
  2026-08-29  frame plumbing inlined at _eval_form + apply's SUBR arm:
              fib ~25%, string ~15%, float ~12%; era gate 38.6s vs ~43s.
              LANDED (4ed9acc).
  2026-08-29  argcheck three-tier specialization (precomputed MOST/CHECKS/
              CROSS): FLAT -- within machine noise on fib/loop/string over
              two interleaved pairs; the ~9% cProfile share was profiler
              inflation of many tiny calls.  REVERTED, do not re-try
              without a faster clock or a bigger workload.
  Remaining candidates (items()/_flat ~7%, head-resolution cache ~5%) are
  below this machine's honest noise floor by the same arithmetic.
  2026-08-29  deep/large workloads added (restwalk, nthbig, strputbig,
              memberbig, segsplice, deepnest, eqdeep, sortbig, growbig,
              internbig...): restwalk EXPOSED AN O(n^2) -- EMPTY? computed
              the full remaining length and REST's bounds check flattened
              the whole spine, so the idiomatic REST-walk of a 20000-list
              took 97 SECONDS.  Both now step nodes (the LENGTH? lesson):
              97.2s -> 0.84s, 116x.  LANDED with this entry.  deepnest's
              residual weight is _apply_function (FUNCTION binding cost),
              linear and a future micro-target; everything else measures
              linear.
  2026-08-29  the bug CLASS closed: the 89-site .length()/.items audit
              found no fifth instance (every stepping loop is node-based;
              range(length())+nth(i) is safe because length() builds the
              cache nth then hits), and tests/test_scaling_guards.py now
              gates the walk idioms on a DETERMINISTIC node-visit counter
              (types._NODE_VISITS) -- the next flatten-in-a-walk fails a
              test, not a stopwatch.  Counter overhead: within noise.
  2026-08-29  its36.decode span-bulk rewrite: equivalence-proven (random,
              all-256-bytes, 40 corpus files) and 1.4-1.7x micro on
              span-heavy files -- but the era-gate delta is NOISE.  The
              profile's "2.9s / ~8% of the gate" was cProfile inflating
              6.8M tiny _seven_bit calls; real cost was well under 1%.
              SECOND instance of the inflation trap (argcheck was the
              first): never size a win from tottime over millions of tiny
              calls -- wall-clock A/B first.  Kept for the equivalence
              test and the micro win.  The emulator (~half the gate by
              cumulative time, but in BIG functions, less inflation-prone)
              is the remaining candidate, to be sized by experiment; a C
              extension is on the table for its step loop ONLY IF a pure
              -Python pass lands real wins and then stalls.
  2026-08-29  THE EMULATOR IS ~6% OF THE ERA GATE, NOT HALF -- measured,
              see tools/emubench.py.  cProfile's CUMULATIVE time reads as
              though it were half, because Machine.step is RECURSIVE:
              emulated code calls back into MDL, and every callback's
              interpreter work is charged to the emulator.  Two
              independent measurements agree on 0.62-0.65 us/instruction
              (emubench's callback-free loop; the A/B in exec_op's own
              docstring), and an EC_RAW build executes 972,593
              instructions = ~0.6s of ~10s.  A causal probe (tax every
              step, watch the gate) came out consistent but noise-limited
              -- the gate's own run-to-run spread is 0.67s.  So: NO
              emulator optimisation, and NO C extension -- an infinitely
              fast emulator wins 6%.  Third distinct way the profiler
              misled in one session: tottime inflation (argcheck,
              its36), now cumtime attribution.
  WHERE THE TIME ACTUALLY IS: ~48% of an era build is MDL interpreter work
              reached THROUGH emulated code's callbacks -- the interpreter,
              which already took the frame-plumbing win (fib ~25%).  The
              remaining known interpreter lead is _apply_function's
              per-call closure/arglist rebuild (a parsed parameter plan
              cached on the FUNCTION at DEFINE time); it does not crack
              the era workload's top-16, so it is worth doing for
              interpreted-FUNCTION-heavy code and not for the gate.
  2026-08-29  FUNCTION application, told that INTERPRETED MDL is the forward
              usage (so bench_mdl -- not the era gate -- is the
              representative workload).  A focused instrument was needed
              first: <F 1> x40000 minus the bare loop, CPU time, medians --
              because this machine's spread on the composite workloads is
              +-20% and read nothing.  It costs ~26 us per application, and
              ABLATION (not a profiler) found where: turning DECL checking
              off dropped it to ~20 us, so re-deciding per call whether a
              body carries a #DECL -- two getattr scans plus a bound-name
              list -- was 25-33% of every application.  Whether a body has a
              #DECL is a property OF THE FUNCTION: eval._fn_decls now caches
              it, identity-validated against the body objects so a live PUT
              still takes effect.  With it, plus hoisting fn.items (arglist
              and body are PROPERTIES rebuilding a slice, read four times a
              call) and lifting five per-call closures to module level:
              ~8-10%, 3/3 interleaved pairs favouring it.  The parameter
              PLAN cache designed alongside was NOT built -- the binder walk
              is not where the cost is, and the remaining decl residue (a
              per-call module import, ~0.8%) sits under the noise floor,
              where this ledger's own rule says to stop.
  2026-08-29  PYCOMP CODEGEN, and first the framing: <PYCOMPILE F> is
              5-22x on these workloads (PYMDL_PYCOMPILE_ALL=1 applies it to
              every DEFINE), which dwarfs everything above -- interpreter
              tuning was the wrong lever for anyone who can compile.  And
              the generated code was 21x SLOWER than hand-written Python
              doing the same BOXED work (fib(20): bare ints 0.0004s, boxed
              values 0.0062s, pycompiled 0.132s), so it was nowhere near
              its own limit.  Four changes, each measured on a
              compiled-code harness: _call's per-call `from . import eval`
              bound once; FIX/FIX arithmetic and comparisons written out
              per operator instead of through _arith2's lambda + tuple +
              helper hop (0.42 -> 0.35 us); _intgo's getattr-with-default
              made a plain attribute read (0.362 -> 0.085 us);
              constant-true COND clauses (T/ELSE) folded at compile time;
              and the big one -- a compiled RSUBR's code slot resolved ONCE
              instead of two full apply_evaluated dispatches per call (~2
              us of ~4), validated against the live slot so a PUT still
              takes effect.  Result: fib 1.77x, arith 1.68x, loop 1.40x.
              STILL AVAILABLE: _gvat's per-call-site global lookup (~0.17
              us -- what the era's RSUBR-LINK caches, needing redefinition
              invalidation), then unboxing, where the natural limit sits.
"""

import argparse
import cProfile
import io
import pstats
import sys
import time

sys.path.insert(0, "src")

WORKLOADS = {
    # dispatch + binding + frames: deep FUNCTION recursion
    "fib": (
        "<DEFINE FIB (N) <COND (<L? .N 2> .N) (T <+ <FIB <- .N 1>> <FIB <- .N 2>>>)>>",
        "<FIB 17>",
    ),
    # REPEAT/SET/arithmetic: the tight interpreted loop
    "loop": (
        "<DEFINE LP (N) <REPEAT ((I 0) (S 0))"
        " <COND (<G? .I .N> <RETURN .S>)>"
        " <SET S <+ .S .I>> <SET I <+ .I 1>>>>",
        "<LP 30000>",
    ),
    # structure walking and mutation
    "struct": (
        "<DEFINE ST (N) <PROG ((V <IVECTOR 200 0>))"
        " <REPEAT ((I 1))"
        "  <COND (<G? .I .N> <RETURN <NTH .V 100>>)>"
        "  <PUT .V <+ <MOD .I 200> 1> .I>"
        "  <SET I <+ .I 1>>>>>",
        "<ST 20000>",
    ),
    # MAPF machinery with a FUNCTION body
    "mapf": (
        "<DEFINE MF (L) <REPEAT ((I 0))"
        " <COND (<G? .I 300> <RETURN T>)>"
        " <MAPF ,LIST <FUNCTION (X) <+ .X 1>> .L>"
        " <SET I <+ .I 1>>>>",
        "<MF (1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20)>",
    ),
    # string building and access
    "string": (
        "<DEFINE SB (N) <PROG ((S <ISTRING 100 !\\A>))"
        " <REPEAT ((I 1))"
        "  <COND (<G? .I .N> <RETURN <LENGTH .S>>)>"
        "  <PUT .S <+ <MOD .I 100> 1> <NTH .S <+ <MOD <+ .I 3> 100> 1>>>"
        "  <SET I <+ .I 1>>>>>",
        "<SB 20000>",
    ),
    # the f36 word-level float path (round 4's change)
    "float": (
        "<DEFINE FL (N) <REPEAT ((I 0) (S 0.0))"
        " <COND (<G? .I .N> <RETURN .S>)>"
        " <SET S <+ .S <* 1.0001 </ .S <+ .S 1.5>>>>>"
        " <SET I <+ .I 1>>>>",
        "<FL 15000>",
    ),
    # READer: parse a chunky form repeatedly
    "read": (
        "<DEFINE RD (N) <REPEAT ((I 0)"
        ' (S "<COND (<G? .A 1> <+ .B 2 (1 2 [3 4] !\\\\X \\"str\\")>)>"))'
        " <COND (<G? .I .N> <RETURN T>)>"
        " <PARSE .S> <SET I <+ .I 1>>>>",
        "<RD 4000>",
    ),
    # PRINTer: unparse a nested structure repeatedly
    "print": (
        '<DEFINE PR (N) <PROG ((X (1 2.5 [A B (C [D !\\E] "FG")] \'<+ 1 2>)))'
        " <REPEAT ((I 0))"
        "  <COND (<G? .I .N> <RETURN T>)>"
        "  <UNPARSE .X> <SET I <+ .I 1>>>>>",
        "<PR 4000>",
    ),
    # allocation churn: fresh structure per iteration, dropped at once
    "alloc": (
        "<DEFINE AL (N) <REPEAT ((I 0))"
        " <COND (<G? .I .N> <RETURN T>)>"
        " <ILIST 50 0> <IVECTOR 50 0> <ISTRING 50 !\\X>"
        " <SET I <+ .I 1>>>>",
        "<AL 4000>",
    ),
    # -- deep / large constructs (2026-08-29): sized to expose ALGORITHMIC
    # behaviour -- a linear engine shrugs these off, a quadratic one shows
    # itself immediately (REST-walks, per-mutation copies, deep nesting)
    "restwalk": (
        "<DEFINE RW (L) <REPEAT ((X .L) (N 0))"
        " <COND (<EMPTY? .X> <RETURN .N>)>"
        " <SET N <+ .N 1>> <SET X <REST .X>>>>",
        "<RW <ILIST 20000 7>>",
    ),
    "nthbig": (
        "<DEFINE NB (V) <REPEAT ((I 1) (S 0))"
        " <COND (<G? .I 10000> <RETURN .S>)>"
        " <SET S <+ .S <NTH .V .I>>> <SET I <+ .I 1>>>>",
        "<NB <IVECTOR 10000 3>>",
    ),
    "listnth": (
        "<DEFINE LN (L) <REPEAT ((I 1) (S 0))"
        " <COND (<G? .I 2000> <RETURN .S>)>"
        " <SET S <+ .S <NTH .L .I>>> <SET I <+ .I 1>>>>",
        "<LN <ILIST 2000 3>>",
    ),
    "strputbig": (
        "<DEFINE SP (S) <REPEAT ((I 1))"
        " <COND (<G? .I 4000> <RETURN <LENGTH .S>>)>"
        " <PUT .S .I !\\Z> <SET I <+ .I 1>>>>",
        "<SP <ISTRING 4000 !\\A>>",
    ),
    "vecputbig": (
        "<DEFINE VP (V) <REPEAT ((I 1))"
        " <COND (<G? .I 20000> <RETURN T>)>"
        " <PUT .V .I .I> <SET I <+ .I 1>>>>",
        "<VP <IVECTOR 20000 0>>",
    ),
    "memberbig": (
        "<DEFINE MB (L) <REPEAT ((I 0))"
        " <COND (<G? .I 200> <RETURN T>)>"
        " <MEMQ NOPE .L> <SET I <+ .I 1>>>>",
        "<MB <ILIST 5000 7>>",
    ),
    "segsplice": (
        "<DEFINE SG (L) <REPEAT ((I 0))"
        " <COND (<G? .I 100> <RETURN T>)>"
        " (!.L !.L) <SET I <+ .I 1>>>>",
        "<SG <ILIST 2000 1>>",
    ),
    "deepnest": (
        "<DEFINE DN (D) <COND (<0? .D> (0)) (T (<DN <- .D 1>>))>>"
        "<DEFINE WK (X) <COND (<TYPE? .X LIST> <COND (<EMPTY? .X> 0)"
        " (T <+ 1 <WK <1 .X>>>)>) (T 0)>>",
        "<REPEAT ((I 0)) <COND (<G? .I 200> <RETURN T>)> <WK <DN 150>> <SET I <+ .I 1>>>",
    ),
    "eqdeep": (
        "<DEFINE MK (D) <COND (<0? .D> (0)) (T (<MK <- .D 1>> 1))>>",
        "<PROG ((A <MK 150>) (B <MK 150>))"
        " <REPEAT ((I 0)) <COND (<G? .I 300> <RETURN T>)>"
        "  <=? .A .B> <SET I <+ .I 1>>>>",
    ),
    "sortbig": (
        "<DEFINE SO () <REPEAT ((I 0))"
        " <COND (<G? .I 20> <RETURN T>)>"
        " <SORT <> <IUVECTOR 3000 '<MOD <RANDOM> 1000>>>"
        " <SET I <+ .I 1>>>>",
        "<SO>",
    ),
    "growbig": (
        "<DEFINE GR () <REPEAT ((I 0) (V [0]))"
        " <COND (<G? .I 400> <RETURN <LENGTH .V>>)>"
        " <SET V <GROW .V 64 0>> <SET I <+ .I 1>>>>",
        "<GR>",
    ),
    "internbig": (
        "<DEFINE INTB (N) <REPEAT ((I 0))"
        " <COND (<G? .I .N> <RETURN T>)>"
        ' <PARSE <STRING "SYM" <UNPARSE .I>>> <SET I <+ .I 1>>>>',
        "<INTB 4000>",
    ),
}


def run_workload(name):
    import pymdl

    setup, call = WORKLOADS[name]
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    pymdl.evaluate_str(setup, ip)
    t0 = time.perf_counter()
    pymdl.evaluate_str(call, ip)
    return time.perf_counter() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", default=None)
    ap.add_argument("--profile", action="store_true")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--top", type=int, default=18)
    a = ap.parse_args()
    names = a.names or sorted(WORKLOADS)
    for nm in names:
        if a.profile:
            import pymdl

            setup, call = WORKLOADS[nm]
            ip = pymdl.new_interpreter()
            ip.out = io.StringIO()
            pymdl.evaluate_str(setup, ip)
            pr = cProfile.Profile()
            pr.enable()
            pymdl.evaluate_str(call, ip)
            pr.disable()
            print("== %s" % nm)
            st = pstats.Stats(pr, stream=sys.stdout)
            st.strip_dirs().sort_stats("tottime").print_stats(a.top)
        else:
            try:
                ts = sorted(run_workload(nm) for _ in range(a.reps))
            except Exception as e:
                print("%-8s FAILED: %s: %s" % (nm, type(e).__name__, str(e)[:60]))
                continue
            print("%-8s %8.3fs  (median of %d)" % (nm, ts[len(ts) // 2], a.reps))


if __name__ == "__main__":
    main()
