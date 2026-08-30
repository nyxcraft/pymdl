#!/usr/bin/env python3
"""Differential pymdl's Tenex/v105 personality against MDL 105 ITSELF.

The oracle is the era's own interpreter: ~/muddle/lcml/mdl105.exe (Alderson's
UChicago-lineage EXE, May 1981) executed by pdp10-apsim's TOPS-20 JSYS
surface (apsim 1cf165b: 29 JSYS to the listen loop, -p a36 reads the lcml
transport encoding in place).  Forms go in separated by ESC -- MDL's own
activation character -- and each answer comes back on its own line.

KNOWN ORACLE LIMITS (the apsim session's calibration plus this tool's,
2026-08-28): <VERSION> wants the missing .SAV; software interrupts are
accepted, never delivered (^G/^S inert); PMAP only maps the interpreter's
own image.  ORDINARY ALLOCATION WAS NEVER BROKEN (narrowed 2026-08-29):
vectors, lists, CONS all answer; what stays off the battery is COLLECTION
UNDER REAL PRESSURE (<LENGTH <ILIST 2000 0>> errors BAD-CHANNEL -- the
collector wants a channel to the missing .SAV -- cleanly, to level 2) and
GROW, which still loops as its own failure.  The early "allocation spins"
reading was an apsim PMAP defect zeroing pages the EXE loader had
populated -- including mdl105's OWN ERROR STUBS, so every failure died
inside the error path at 732063.  THE SIGNATURE TO KNOW: an illegal
instruction at 732063 on this oracle means "MDL had something to say",
not "the emulator broke".  ANY erroring FORM remains session-fatal (the
error handler wants the .SAV), so an erroring form proves only that both
sides error -- error NAMES stay unverifiable.  This differential covers
EVALUATION -- arithmetic, types, structures, strings, allocation, the
personality surface -- and file I/O, GC pressure and error names stay
with the ITS-side oracles for now.

WHY ERROR NAMES ARE PERMANENTLY OUT OF REACH HERE, settled 2026-08-29 by
the apsim session and confirmed independently: MDL 105's error reporter
loads a saved package, PS:<MDL>1NPCK.SAV105, and THAT FILE WAS NOT
PRESERVED.  It is nowhere in the archive, nor its .FIX105 partner (an MDL
package is a SAV/FIX pair), while sv/ keeps the complete 5/6/7NPCK set for
the 106 generation.  Getting there took two genuinely missing JSYS -- the
LONG-FORM GTJFN at 706147, whose AC1 is an argument BLOCK (device,
directory, name, extension as four pointers) rather than AC2-as-string,
and SIZEF (36), which SKIPS on success and leaves a WORD count in AC3 --
and substituting 5npck.sav106 opens and sizes cleanly, then dies on a
version guard, which is the positive control that makes "lost file" the
conclusion rather than merely a consistent story.  So this is a
HISTORICAL limit, not a tooling gap: no further JSYS work opens it.
ERROR NAMES SHOULD COME FROM MDL 55 INSTEAD -- the world whose files are
complete, and pymdl's own default personality.

First calibration answers, from the machine: ,MUDDLE is 105; ACTIVATE-CHARS
is GASSIGNED (both round-1/2 personality splits oracle-confirmed); <UNAME>
and <XUNAME> are IDENTICAL ("PS:<MU" -- the logged-in directory, truncated
to one SIXBIT word) and <JNAME> is "MDL105", ch23.2's Tenex column exactly.

Run: PYTHONPATH=src python3 tools/mdl105_difftest.py [group ...]
"""

import io
import os
import subprocess
import sys

sys.path.insert(0, "src")

APSIM = os.environ.get("PDP10_APSIM", os.path.expanduser("~/pdp10-xdev/bin/pdp10-apsim"))
MDL105 = os.environ.get("MDL105_EXE", os.path.expanduser("~/muddle/lcml/mdl105.exe"))


def run_105_one(entry, timeout=60):
    """One answer from the real MDL 105, in ITS OWN SESSION.

    Per-form isolation is load-bearing: this interpreter's error handler
    needs the .SAV file nobody has, so ANY erroring form ends the session
    ("FATAL ERROR CANT OPEN SAV FILE") and every later answer in a shared
    session would be garbage -- the first sweep lost 14 rows to one
    overflow.  `entry` is a form, or a tuple whose last form's answer is
    the one wanted (the rest are setup, e.g. a DEFINE).
    """
    forms = entry if isinstance(entry, tuple) else (entry,)
    inp = "".join(f + "\033" for f in forms)
    p = subprocess.run(
        [APSIM, "-u", "tops10", "-p", "a36", "-f", "exe", MDL105],
        input=inp.encode(),
        capture_output=True,
        timeout=timeout,
    )
    text = p.stdout.decode(errors="replace")
    if "FATAL ERROR" in text:
        return "<ORACLE-FATAL: %s>" % text.split("FATAL ERROR", 1)[1].strip()[:40]
    out = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    while out and ("IN OPERATION" in out[0] or "LISTENING" in out[0]):
        out.pop(0)
    return out[len(forms) - 1] if len(out) >= len(forms) else "<NO ANSWER>"


def run_pymdl_one(entry):
    import pymdl
    from pymdl.printer import unparse

    ip = pymdl.new_interpreter(os_name="TENEX")
    ip.out = io.StringIO()
    forms = entry if isinstance(entry, tuple) else (entry,)
    r = "<NO ANSWER>"
    for f in forms:
        ip.out = io.StringIO()  # capture per form
        try:
            r = unparse(pymdl.evaluate_str(f, ip))
        except Exception as e:
            r = "<%s: %s>" % (type(e).__name__, str(e)[:40])
    # a PRINCing form's oracle line is printed-chars + the REPL's echo of
    # the value, e.g. <PRINC "ABC"> answers ABC"ABC" -- prepending the
    # captured output mirrors that, and it is empty for pure evaluation
    return ip.out.getvalue().replace("\n", "") + r


GROUPS = {
    "arith": [
        "<+ 2 2>",
        "<- 5 9>",
        "<* 1000000 1000000>",
        "</ 7 2>",
        "</ 7.0 2>",
        "<+ 1.5 2.5>",
        "<MOD 7 3>",
        "<ABS -5>",
        "<MIN 3 1 2>",
        "<MAX 3 1 2>",
        "<FIX 3.7>",
        "<FLOAT 3>",
        "<SQRT 4.0>",
        "<0? 0>",
        "<1? 2>",
        "<G? 3 2>",
        "<L=? 2 2>",
        "<==? 1.0 1>",
    ],
    "types": [
        "<TYPE 1>",
        "<TYPE 1.0>",
        '<TYPE "S">',
        "<TYPE A>",
        "<TYPE (1 2)>",
        "<TYPE [1 2]>",
        "<TYPE <>>",
        "<TYPE T>",
        "<TYPEPRIM WORD>",
        "<CHTYPE 65 CHARACTER>",
        "<ASCII 65>",
        "<ASCII !\\A>",
    ],
    "structs": [
        "<NTH (A B C) 2>",
        "<REST (A B C)>",
        "<LENGTH [1 2 3]>",
        "<PUT [1 2 3] 2 9>",
        "<MEMBER 2 (1 2 3)>",
        "<MEMQ C (A B C)>",
        "<TOP <REST [1 2 3] 2>>",
        "<BACK <REST [1 2 3] 2> 1>",
        "(1 2 . 3)",
        "<EMPTY? ()>",
        "<LIST 1 2 3>",
        "<VECTOR 1 2>",
        "<ILIST 3 0>",
    ],
    "strings": [
        '<LENGTH "ABC">',
        '<NTH "ABC" 2>',
        '<PUT "ABC" 1 !\\X>',
        "<STRING !\\A !\\B>",
        '<SUBSTRUC "ABCDE" 1 3>',
        '<PARSE "FOO">',
        "<UNPARSE 105>",
        "<SPNAME FOO>",
    ],
    "alloc": [
        "<LENGTH <ILIST 100 0>>",
        "<LENGTH <IVECTOR 200 9>>",
        "<CONS 1 (2 3)>",
        "<LENGTH <ISTRING 40 !\\A>>",
        "<REST <ILIST 50 7> 49>",
        "[[1] [2] [3]]",
        # answers longer than one console line defeat the one-line-per-form
        # parser, so big structures are probed by extraction, not display
        "<100 <PUT <IVECTOR 100 0> 100 1>>",
    ],
    "personality": [
        ",MUDDLE",
        "<GASSIGNED? ACTIVATE-CHARS>",
        "<ACTIVATE-CHARS>",
        "<=? <UNAME> <XUNAME>>",
        "<=? <JNAME> <XJNAME>>",
        # <JNAME> itself is SUBSTRATE -- the SETNM name is the program's own
        # name, "MDL105" there, "MDL" here; the identity RELATIONS are the
        # era observables.  GROW is oracle-blocked (see the limits note).
    ],
    "float": [
        "0.1",
        "<+ 0.1 0.2>",
        "<- 0.3 0.1>",
        "<- 5 0.5>",
        "<- 0.1 0.3>",
        "<+ 3.1415926 2.7182818>",
        "<+ 1 2.5>",
        "<* 3 0.5>",
        "</ 10 4.0>",
        "<+ -0.5 0.25>",
        "<- -0.5 -0.25>",
        "<+ 1E10 0.1>",
        "<+ 0.1 1E10>",
        "<- 0.1 1E10>",
        "</ 1.0 3.0>",
        "<* 1.1 1.1>",
        "1.0E-10",
        "123456789.0",
        "<FLOAT 123456789>",
        "1E38",
        "1.5E-38",
        "<CHTYPE *232323232323* FLOAT>",
        # MIXED-ARITY rows: MDL's FIX-to-FLOAT transition is PROGRESSIVE and
        # left to right, so </ 11 7 2.0> is 0.5 (11/7 is the FIX 1 first),
        # not 0.78571428.  The battery held only two-operand rows and missed
        # a real regression to exactly this; the manual example caught it.
        "</ 11 7 2.0>",
        "<+ 1 2 3.0>",
        "<* 2 3 0.5>",
        "</ 100 3 2.0>",
        "<- 10 3 0.5>",
        "<+ 1000000 1 0.5>",
        "</ 2.0 7 11>",
        "<* 0.5 3 2>",
        "</ 11 7 2>",
        "<+ 1 2 3>",
    ],
    "bits": [
        "<ANDB *252525252525* *525252525252*>",
        "<ORB *252525252525* *525252525252*>",
        "<XORB *777777777777* *252525252525*>",
        "<EQVB *777* *770*>",
        "<GETBITS *777777777777* <BITS 3 3>>",
        "<PUTBITS *0* <BITS 6 6> *77*>",
        "<CHTYPE <ANDB 6 5> FIX>",
        "<LSH 1 3>",
        "<LSH -8 -2>",
        "<ORB>",
        "<ANDB>",
    ],
    "mapf": [
        ("<DEFINE INC (X) <+ .X 1>>", "<MAPF ,LIST ,INC (1 2 3)>"),
        "<MAPF ,VECTOR ,- (5 3) (1 2)>",
        "<MAPR ,LIST <FUNCTION (X) <1 .X>> (7 8)>",
        '<MAPF ,+ ,LENGTH ("AB" "CDE")>',
        ("<DEFINE D (X) <COND (<0? .X> <MAPSTOP 99>) (T .X)>>", "<MAPF ,LIST ,D (1 0 2)>"),
        "(!(1 2) 3)",  # the era does NOT splice a literal segment
        "<+ !(1 2 3)>",  # ...so this is + of a LIST: both sides error
        "(!5 6)",
        "(!FOO 7)",
        "<TYPE !(1 2)>",
        "(!<LIST 1 2> 3)",
    ],
    "atoms": [
        "<SPNAME +>",
        '<PNAME "FOO">',
        # <OBLIST? FOO> is EXPECTED-DIVERGENT: the era prints an OBLIST as
        # its raw 151-bucket UVECTOR, whose layout is the era's own atom
        # hash -- unmodelled here (pymdl prints a compressed form).  The
        # identity rows below are the observables this harness can hold.
        "<==? <OBLIST? +> <ROOT>>",
        '<LOOKUP "T" <ROOT>>',
        "<GASSIGNED? GASSIGNED?>",
        "<ASSIGNED? OBLIST>",
        "<LEGAL? T>",
        "<TYPE <GLOC GASSIGNED?>>",
    ],
    "assoc": [
        ("<PUT A B C>", "<GET A B>"),
        ("<PUT A B C>", "<TYPE <ASSOCIATIONS>>"),
        ("<PUT A B C>", "<AVALUE <ASSOCIATIONS>>"),
        ("<PUT A B C>", "<INDICATOR <ASSOCIATIONS>>"),
        ("<PUTPROP FOO BAR 42>", "<GETPROP FOO BAR>"),
        "<GETPROP FOO BAR>",
    ],
    "sortc": [
        "<SORT <> ![3 1 2]>",
        "<SORT <> [3 1 2]>",
        '<SORT <> ["C" "A" "B"]>',
        '<STRCOMP "AB" "AC">',
        "<STRCOMP AB AB>",
        '<STRCOMP "B" "AB">',
    ],
    "coerce": [
        "<CHTYPE 1 FLOAT>",
        "<CHTYPE 1.0 FIX>",
        "<CHTYPE A FORM>",  # both sides error: primtypes differ
        "<UTYPE ![1 2]>",
        ("<SET U ![1 2]>", "<CHUTYPE .U FLOAT>"),
        "<TYPEPRIM SEGMENT>",
        "<VALID-TYPE? FLOAT>",
    ],
    "misc7": [
        "<=? (1 (2)) (1 (2))>",
        '<=? "AB" "AB">',
        '<==? "AB" "AB">',
        "<N==? 1 1.0>",
        "<LENGTH? (1 2 3) 2>",
        "<LENGTH? (1 2 3) 5>",
        "<NTH <TOP <REST [10 20 30] 3>> 2>",
        "<PUTREST (1 2) (9)>",
        "<ASCII 7>",
        "<TYPE <ME>>",
        # <LVAL OBLIST> and a bare <BLOCK ...> echo span many lines (the
        # era prints whole oblists, buckets and all) -- outside a one-line
        # harness; the oblist-print divergence is documented under "atoms".
    ],
    "print": [
        '<PRINC "ABC">',
        "<PRINC 105>",
        "<PRINC 1.5>",
        "<PRINC FOO>",
        '<PRIN1 "ABC">',
        "<PRINC !\\A>",
        "<PRIN1 !\\A>",
        '<PRINC (A "B" C)>',
        "<PRINC [1 2]>",
        "<PRINC <>>",
        '<PRIN1 (A "B" C)>',
        "<PRINC '<+ 1 2>>",
    ],
    # OPEN FAILS INFORMATIVELY on the oracle -- its #FALSE echoes the
    # RESOLVED filespec -- so the whole ch11.2.1 resolution surface is
    # observable without a file ever opening.  Compared with the SNAME
    # ELIDED: the era's is its own login directory ("MUDDLE"), which this
    # host has no way to have, while everything else (device, <dir> form,
    # the first-separator name split, the MUD default) is era behaviour.
    "filespec": [
        '<OPEN "READ" "A;B">',
        '<OPEN "READ" "A.B">',
        '<OPEN "READ" "A B">',
        '<OPEN "READ" "A;B.C">',
        '<OPEN "READ" "<D>A.B">',
        '<OPEN "READ" "A">',
        '<OPEN "READ" "A.B.C">',
        '<OPEN "READ" "DEV:A.B">',
        '<OPEN "READ" "FOO" "BAR" "DSK" "GUEST">',
        '<OPEN "READ" "TPL" ">">',
        '<OPEN "READ" "PS:<COMPIL>NEWOP.MUD">',
        '<OPEN "READ" "COMPIL;NEWOP >">',
    ],
    # ch11.2.8's CHANNEL slots, observable on the CONSOLE channels even
    # though OPEN cannot reach a file: slot 1 is "the channel number (ITS)
    # or JFN", and MDL 105's console JFNs are TOPS-20's own primaries --
    # 64 = .PRIIN, 65 = .PRIOU -- where ITS numbers them 1 and 2.
    "channel": [
        "<TYPE ,INCHAN>",
        "<LENGTH ,INCHAN>",
        "<1 ,INCHAN>",
        "<1 ,OUTCHAN>",
        "<2 ,INCHAN>",
        "<3 ,INCHAN>",
        "<4 ,INCHAN>",
        "<5 ,INCHAN>",
        "<6 ,INCHAN>",
        "<7 ,INCHAN>",
        "<8 ,INCHAN>",
        "<9 ,INCHAN>",
        "<10 ,INCHAN>",
        "<4 ,OUTCHAN>",
        "<8 ,OUTCHAN>",
        "<LINPOS ,OUTCHAN>",
    ],
    # Appendix 5's initial settings, as the machine actually answers them.
    # All clean on first contact (2026-08-29) -- including <LENGTH .OBLIST>
    # = 4, which I had flagged as a probable divergence and was not: the
    # value of asking rather than assuming cuts both ways.  Kept because an
    # initial state is exactly what drifts silently.
    "initial": [
        "<DECL-CHECK>",
        "<OVERFLOW>",
        "<GC-MON>",
        "<RSUBR-LINK>",
        "<SPECIAL-CHECK>",
        "<SPECIAL-MODE>",
        "<PRIMTYPE-C FIX>",
        "<TYPE-C FIX>",
        "<TYPE-W FIX>",
        "<LENGTH .OBLIST>",
        "<TYPE .OBLIST>",
        "<GASSIGNED? DEV>",
        "<GASSIGNED? NM1>",
        "<GASSIGNED? NM2>",
        "<GASSIGNED? KEEP-FIXUPS>",
        "<GASSIGNED? REDEFINE>",
        "<ASSIGNED? OBLIST>",
        "<TYPE <ROOT>>",
        "<==? <ROOT> <ROOT>>",
    ],
    "read": [
        "*777*",
        "*377777777777*",
        "!\\A",
        '<LENGTH "A\\"B">',
        ';"comment" 42',
        "'FOO",
        "#FALSE (1)",
        "10000000000",
    ],
    "control": [
        "<COND (<G? 1 2> A) (T B)>",
        "<AND 1 2 3>",
        "<OR <> 4>",
        "<PROG (X) <SET X 5> .X>",
        "<REPEAT ((N 0)) <SET N <+ .N 1>> <COND (<G? .N 2> <RETURN .N>)>>",
        ("<DEFINE F (X) <* .X .X>>", "<F 6>"),
        "<APPLY ,+ 1 2>",
        "<EVAL '<+ 1 2>>",
    ],
}


def main(names):
    for name in names or sorted(GROUPS):
        d = 0
        for entry in GROUPS[name]:
            av = run_105_one(entry)
            bv = run_pymdl_one(entry)
            if name == "filespec":  # see the group's note
                av, bv = av.replace("<MUDDLE>", ""), bv.replace("<MUDDLE>", "")
                # the failure REASON and status are the host's (a real
                # TOPS-20 I/O code vs "file not found"); the SPEC is the
                # era observable, so compare that
                import re as _re

                ma, mb = _re.search(r'"([^"]*)" \d+\)', av), _re.search(r'"([^"]*)" \d+\)', bv)
                if ma and mb:
                    av, bv = ma.group(1), mb.group(1)
            if av.startswith("<ORACLE-FATAL") and bv.startswith("<MDLError"):
                continue  # both ERRORED; this oracle cannot name its errors
            if av.strip() != bv.strip():
                d += 1
                label = entry[-1] if isinstance(entry, tuple) else entry
                print("  DIFF %-34s 105:%-28r pymdl:%r" % (label, av, bv))
        print("%-12s %2d/%d differ" % (name, d, len(GROUPS[name])), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
