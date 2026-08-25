"""Generate LEGAL calls, to compare VALUES rather than error banners.

`errforms.py` probes what the 55 REJECTS.  This probes what it ANSWERS --
the other half, and the half the gap arc named as unprobed: a SUBR that
returns the wrong value agrees with the 55 as
far as the error battery can tell.

Feed the output to `errsweep.py` exactly as with the error battery; its
`VALUE ...` rows are the comparison.

    python3 tests/era_battery/valforms.py > forms.txt
    python3 tests/era_battery/valforms.py LENGTH REST NTH        # named SUBRs

Only SUBRs whose answer is DETERMINISTIC and environment-independent are
generated.  Excluded, because a difference there would be noise rather than
a finding:

  * anything reading the clock, the machine or the job (TIME, RUNTIMER,
    UNAME, JNAME, ...), and RANDOM
  * anything whose answer PRINTS an address or a live object (channels,
    oblists, frames, processes, RSUBRs)
  * anything with a side effect on the world (I/O, SETG, PUT, PUTPROP, ...)
    -- a value sweep should be repeatable in either order
  * the errforms SKIP set, which would end the session

Two harness facts the first run taught, both of which read as differences
and are not: the apsim TERMINAL UPCASES its input, so a lowercase literal
never reaches the 55 as typed (every case here is uppercase); and the 55
wraps output at 80 columns, which can split a long answer mid-token.

What remains is the pure core: arithmetic, strings, structures, types and
predicates -- where a wrong value is a real difference and a matching one is
real evidence.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import errforms

# (form, why it is worth asking) -- each must answer the SAME thing on a
# fresh 55 and a fresh pymdl, every time, in any order
CASES = [
    # --- arithmetic: the 36-bit word, and where FIX meets FLOAT -----------
    "<+ 1 2>",
    "<- 5 8>",
    "<* 6 7>",
    "</ 7 2>",
    "</ -7 2>",
    "<MOD -7 2>",
    "<MOD 7 -2>",
    "<MIN 3 1 2>",
    "<MAX 3 1 2>",
    "<ABS -5>",
    "<ABS -5.5>",
    "<+ 1 2.0>",
    "<* 2 0.5>",
    "</ 1 2>",
    "</ 1.0 2>",
    "<FIX 2.7>",
    "<FIX -2.7>",
    "<FLOAT 3>",
    "<+ 34359738367 1>",
    "<- -34359738368 1>",
    "<LSH 1 35>",
    "<LSH 1 36>",
    "<LSH -1 -1>",
    "<ROT 1 -1>",
    "<ROT -1 1>",
    "<ANDB 12 10>",
    "<ORB 12 10>",
    "<XORB 12 10>",
    "<EQVB 12 10>",
    "<0? 0>",
    "<0? 0.0>",
    "<1? 1>",
    "<G? 1 1.0>",
    "<L=? 1 1.0>",
    "<==? 1 1.0>",
    "<=? 1 1.0>",
    "<MIN>",
    "<MAX>",
    # --- strings and characters -------------------------------------------
    # UPPERCASE only: the apsim terminal upcases its input, so a lowercase
    # literal reaches the 55 as uppercase and every string answer "differs"
    '<LENGTH "">',
    '<LENGTH "ABC">',
    '<REST "ABC">',
    '<REST "ABC" 3>',
    '<NTH "ABC" 2>',
    '<SUBSTRUC "ABCD" 1 2>',
    '<STRING "A" "B">',
    "<STRING !\\A !\\B>",
    "<ASCII 65>",
    "<ASCII !\\A>",
    "<ASCII 0>",
    '<STRCOMP "A" "B">',
    '<STRCOMP "B" "A">',
    '<STRCOMP "A" "A">',
    '<STRCOMP "A" "AB">',
    '<PARSE "123">',
    '<PARSE "1.5">',
    "<UNPARSE 255>",
    "<UNPARSE 255 8>",
    "<UNPARSE 255 2>",
    "<UNPARSE 1.0>",
    '<UNPARSE "A">',
    "<UNPARSE '(1 2)>",
    "<UNPARSE !\\A>",
    '<FLATSIZE "ABC" 100>',
    "<FLATSIZE '(1 2) 100>",
    "<FLATSIZE '(1 2) 3>",
    "<ISTRING 3 !\\X>",
    '<EMPTY? "">',
    '<EMPTY? "A">',
    # --- structures --------------------------------------------------------
    "<LENGTH '(1 2 3)>",
    "<LENGTH '[1 2 3]>",
    "<REST '(1 2 3)>",
    "<REST '(1 2 3) 3>",
    "<NTH '(1 2 3) 3>",
    "<TOP <REST '[1 2 3] 2>>",
    "<BACK <REST '[1 2 3] 2>>",
    "<PUTREST '(1 2) '(9)>",
    "<CONS 1 '(2)>",
    "<MEMBER 2 '(1 2 3)>",
    "<MEMQ 2 '(1 2 3)>",
    "<MEMBER 9 '(1 2 3)>",
    "<LENGTH? '(1 2 3) 5>",
    "<LENGTH? '(1 2 3) 2>",
    "<ILIST 3 0>",
    "<IVECTOR 2 1>",
    "<SUBSTRUC '[1 2 3] 1 2>",
    "<EMPTY? '()>",
    "<REST '(1 2 3) 0>",
    "<GROW '[1] 1 0>",
    "<SORT <> '[3 1 2]>",
    # --- types and predicates ---------------------------------------------
    "<TYPE 1>",
    "<TYPE 1.0>",
    "<TYPE 'A>",
    "<TYPE '(1)>",
    "<TYPE '[1]>",
    '<TYPE "A">',
    "<TYPE !\\A>",
    "<TYPE '<+ 1 1>>",
    "<TYPE ,+>",
    "<PRIMTYPE '<+ 1 1>>",
    "<PRIMTYPE 'A>",
    "<TYPEPRIM FORM>",
    "<TYPEPRIM CHANNEL>",
    "<CHTYPE 1 WORD>",
    "<CHTYPE '(1) FORM>",
    "<STRUCTURED? '(1)>",
    "<STRUCTURED? 1>",
    "<APPLICABLE? ,+>",
    "<APPLICABLE? 1>",
    "<MONAD? 1>",
    "<MONAD? '(1)>",
    "<TYPE? 1 FIX>",
    "<VALID-TYPE? FIX>",
    "<VALID-TYPE? NOSUCHTYPE>",
    "<DECL? 1 FIX>",
    "<DECL? 1 '<OR FIX FLOAT>>",
    "<DECL? '(1 2) '<LIST FIX>>",
    "<DECL? '(1 2) '<LIST [REST FIX]>>",
    "<DECL? '[1 2] '<VECTOR [2 FIX]>>",
    # --- evaluation and control -------------------------------------------
    "<EVAL 1>",
    "<EVAL '<+ 1 2>>",
    "<COND (<> 1) (T 2)>",
    "<AND 1 2>",
    "<OR <> 2>",
    "<AND>",
    "<OR>",
    "<NOT <>>",
    "<NOT 1>",
    "<PROG () 1 2>",
    "<REPEAT ((N 0)) <COND (<G? .N 2> <RETURN .N>)> <SET N <+ .N 1>>>",
    '<MAPF ,+ ,LENGTH \'("AB" "CDE")>',
    "<MAPF ,LIST <FUNCTION (X) <* .X .X>> '(1 2 3)>",
    "<MAPR ,LIST <FUNCTION (X) <1 .X>> '(1 2)>",
    "<APPLY ,+ 1 2>",
    "<1 '(7 8)>",
    "<2 '[7 8]>",
]


if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for form in CASES:
        head = form[1:].split()[0].split(">")[0].upper()
        if want and head not in want:
            continue
        if head in errforms.SKIP:
            continue
        print(form)
