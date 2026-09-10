# CHANGES

What is in this directory, how it differs from the era source it came from,
and why each difference exists.

## The shape of it

| | count |
| --- | --- |
| `.mud` files BYTE-IDENTICAL to an archived original | **39** |
| modified here, with the diff recorded below | **11** (`symana`, `cacs`, `newrep`, `cdrive`, `codgen`, `pass1`, `strgen`, `bitsgen`, `comsub`, `backan`, `mapgen`) |
| era source plus a package wrapper | **1** (`spcgen`) |
| no era MDL original at all -- reconstructions | **5** |
| **total** | **56** |

The archive referred to throughout is `~/mdl-1971-1987/mdl`, and paths below
are relative to it. It is read-only; nothing in this project writes to it.

`../MANIFEST.tsv` records provenance, era date and sha1 for every file, and
marks the modified ones "NOT byte-equal ... see compil/CHANGES.md". Regenerate
it with `python tools/mdl_manifest.py` after any change here; `--check` exits
non-zero if it is stale.

## Why the changes are IN these files

They did not used to be. Six repairs were applied at *stage time* by
`tools/era_compiler.py`, which copied this directory to `/tmp` and edited the
copy. That kept the directory pristine, but it meant **the file you opened was
not the file the compiler ran** -- an invisible divergence, and a standing
invitation to debug the wrong text. They are now in the files, and
`era_compiler.stage()` is a plain copy.

The tradeoff is deliberate: this directory is no longer a faithful transcript
of the tapes, so the record of what changed has to be exact. That is what the
rest of this file is.

## The eleven modified files

### `symana.mud`

Four changes, all against `7005458/xcompi/symana.ucr062`.

**`"PASS1"` added to the `<USE>` list -- paired with the `pass1.mud` change
below, and read with it.**

```diff
--- 7005458/xcompi/symana.ucr062
+++ compil/symana.mud
@@ -10,1 +10,1 @@
-<USE "CHKDCL" "SUBRTY" "COMPDEC" "STRANA" "CARANA" "BITANA" "NOTANA" "ADVMESS" "MAPANA">
+<USE "CHKDCL" "SUBRTY" "COMPDEC" "STRANA" "CARANA" "BITANA" "NOTANA" "ADVMESS" "MAPANA" "PASS1">
```

**LIFE restored to the ENTRY list.** `LIFE` is DEFINEd in symana and read by
`mapana.mud` -- a different package that does `<USE "SYMANA">` -- as a
caller-bound SPECIAL in six places. Every other cross-file SPECIAL it reads
that way (TMPS, HTMPS, STMPS, SHTMPS) IS in the ENTRY list. A non-ENTRY name is
package-private, so the caller's `LIFE` is a different atom. The era never hit
this because its build was flattened fbins with bare atoms -- one `LIFE` by
default -- rather than a package per module.

**It is a RESTORATION, not an addition** (established 2026-09-07). Only three
archived `symana`s carry an `<ENTRY>` list at all -- the rest are bare ITS
bodies, which declare nothing -- and of the two that are MDL 55 compiler
revisions, `muddle/<mdl.comp>/symana.mud.70` and `2100099/mdl/comp/symana.mud.70`,
**both name LIFE**. Only our `7005458/xcompi` lineage omits it.

**GVAL-ANA reads TEM1, not TEM.** The clause sets `TEM1` and then tests `TEM`.
Whoever PACKAGE-ified this branch rewrote the lookup and left the old variable
behind. Measured: cacs 36/55 -> 48/55, symana 85/91 -> 91/91.

```diff
--- 7005458/xcompi/symana.ucr062
+++ compil/symana.mud
@@ -1,7 +1,7 @@
 <PACKAGE "SYMANA">
 
 
-<ENTRY ANA EANA SET-CURRENT-TYPE  TYPE-NTH-REST WHO TMPS GET-TMP TRUTH UNTRUTH SEGFLUSH
+<ENTRY LIFE ANA EANA SET-CURRENT-TYPE  TYPE-NTH-REST WHO TMPS GET-TMP TRUTH UNTRUTH SEGFLUSH
 	KILL-REM BUILD-TYPE-LIST ANALYSIS GET-CURRENT-TYPE ADD-TYPE-LIST PUT-FLUSH WHON
@@ -678,7 +678,7 @@
 			    (<AND <GBOUND? .TEM1> <SET TEM1 <GET-DECL <GLOC .TEM1>>>>
-			     <TYPE-OK? .TEM .RTYP>)
+			     <TYPE-OK? .TEM1 .RTYP>)
 			    (ELSE <TYPE-OK? ANY .RTYP>)>)
```

**`BOOL-AN`'s empty-argument branch sets the variable it returns -- an ERA
BUG, fixed here (2026-09-10).**

```diff
--- 7005458/xcompi/symana.ucr062
+++ compil/symana.mud
@@ -879,1 +879,1 @@
-      (<EMPTY? .L> <SET FTYP <TYPE-OK? FALSE .RTYP>>)
+      (<EMPTY? .L> <SET FTY <TYPE-OK? <COND (.ORER FALSE) (ELSE ATOM)> .RTYP>>)
```

`BOOL-AN` analyses `<AND ...>` and `<OR ...>` and returns `.FTY`, which the
non-empty branch sets through the `MAPR`. With NO arguments it set `FTYP` and
returned the unassigned `FTY`. One letter, in every copy in every corpus -- 15
files, from `100159/symana.mud.1` through the MDL 55 tapes and the 2100099
era-comp tree to the MIM compiler's `symana.mud`, the last lineage there is;
nobody ever fixed it. Its effects differ by how the compiler runs: the era's
COMPILED symana read the unassigned slot as garbage, which landed in the
RSUBR's DECL, so MDL 55 compiles `<DEFINE FA5 () <AND>>` to 12 words and
CALLING it dies `BAD-TYPE-SPECIFICATION DECL-ELEMENT-NOT-FORM-OR-ATOM #LOSE
*0*` (measured on ecomp.55save, 2026-09-08); our INTERPRETED symana refused
to compile it, `LVAL of unassigned atom: FTY`.

Behind the letter sits a second one: the line types an empty AND as FALSE,
and `<AND>` is `T` (an ATOM) -- only `<OR>` is `#FALSE`. So the type is
`ATOM` for AND and `FALSE` for OR, and `codgen.mud`'s `BOOL-GEN` has the
matching fix for the VALUE (below). With both, the compiled `<AND>` answers
`T` and `<OR>` `#FALSE`, as the interpreter does. `era_oracle.py` FA5 and FA6
record it: the era's words are the garbage-DECL build and stay in the table
as what MDL 55 did, so both rows DIFFER by design.

### `cacs.mud`

Two changes, both against `7005458/xcompi/cacs.ucr025`.

**UNPREFER restored to the ENTRY list.** Same shape as LIFE: DEFINEd here,
called from `mapgen.mud` under `<USE "CACS">`, absent from the ENTRY list. 24 of
the interpreted compiler's failures were "undefined function: UNPREFER".

**Also a RESTORATION** (established 2026-09-07). Ten of the twelve archived
`cacs` revisions are bare ITS bodies with no `<ENTRY>` list to consult. Of the
two that have one, `muddle/<mdl.comp>/cacs.mud.28` **does** export `UNPREFER` --
at the end of its list, where ours has it at the front -- and only our
`7005458/xcompi` lineage omits it.

**RET-TMP-AC's unsupplied OPTIONAL.** `RET-TMP-AC` reads `.D` on a branch that
ten one-argument callers reach, where it is UNASSIGNED-VARIABLE. **Every
revision in the archive carries the identical line**, so this is a latent
source bug the flattened build masked: in the era's COMPILED cacs the D slot
held the TUNBOU pair, whose only use is `<==? <1 .ACL> .D>`, and TUNBOU
compares equal to nothing. The change spells that out -- "unlink nothing".

```diff
--- 7005458/xcompi/cacs.ucr025
+++ compil/cacs.mud
@@ -1,6 +1,6 @@
 <PACKAGE "CACS">
 
-<ENTRY GETREG SGETREG RET-TMP-AC TOACT TOACV FLUSH-RESIDUE TOACT FLUSH-RESIDUE 
+<ENTRY UNPREFER GETREG SGETREG RET-TMP-AC TOACT TOACV FLUSH-RESIDUE TOACT FLUSH-RESIDUE 
 	SAVE-STATE MUNG-AC TOACV AC+1OK? DATTYP-FLUSH SAVE:RES PREFER-DATUM
@@ -307,7 +307,7 @@
 <DEFINE RET-TMP-AC (ADR "OPTIONAL" D "AUX" (AD .ADR)) 
 	#DECL ((D) DATUM)
-	<COND (<TYPE? .ADR AC> <RELREG .ADR .D>)
+	<COND (<TYPE? .ADR AC> <RELREG .ADR <COND (<ASSIGNED? D> .D) (ELSE '<>)>>)
 	      (<TYPE? .ADR TEMP> <RETTMP .ADR>)
```

### `cdrive.mud`

One change, against `7005458/xcompi/cdrive.ucr012`.

**FCN declared SPECIAL in COMPILE-FUNCTION.** It binds `FCN` as an ordinary
parameter, and `mapgen.mud` (five sites) and `comcod.mud` (two) read `.FCN`
FREE -- `<TOTARGS .FCN>` -- across a package boundary. A free read finds an
INTERPRETED caller's binding on the stack; it cannot find a COMPILED caller's,
which is a local (ch5: a compiled FUNCTION's parameters are locals unless
SPECIAL, and 14.7.2's SPECIAL-check exists to catch exactly this read). So the
declaration is what the source always needed and never said.

Nothing in the interpreted build depended on it, which is why it survived: the
fault appears only when something COMPILES the compiler. `tools/pycomp_bootstrap.py`
does, and this was the first thing it found -- installing pycomp's compiled
COMPILE-FUNCTION alone is enough to break the compiler with
`LVAL of unbound atom: FCN!-COMPDEC`, and this line is enough to fix it.

```diff
--- 7005458/xcompi/cdrive.ucr012
+++ compil/cdrive.mud
@@ -194,1 +194,1 @@
 <DEFINE COMPILE-FUNCTION (FCN NAME "OPTIONAL" (RNAME .NAME) "AUX" INAME (LOCAL-TAGS ())
 	(VP (())))
-	#DECL ((LOCAL-TAGS) <SPECIAL LIST>)
+	#DECL ((LOCAL-TAGS) <SPECIAL LIST> (FCN) <SPECIAL ANY>)
```

### `pass1.mud`

One change, against `2100099/mdl/comp/pass1.mud.45`, and it is paired with the
`<USE "PASS1">` added to `symana.mud`.

**`SPECIALIZE` added to the ENTRY list.** `pass1.mud` DEFINEs it (line 564) and
`symana.mud` CALLS it (line 520) -- from a different package, which neither
exported it nor used pass1. Compiling anything that reaches that arm therefore
dies `undefined function / unassigned atom: SPECIALIZE`.

The arm is `ANA`'s ELSE for a FORM whose operator is not a known function, so
it is reached only by unusual shapes -- which is why the entire compiler builds
without it. `era_oracle.py` case NE1, `<DEFINE NE1 (A) <<FUNCTION (X) .X> .A>>`
(an anonymous FUNCTION applied in operator position), is one: MDL 55 compiles
it to 26 words, and we could not compile it at all. With the export **we match
those 26 words exactly.**

**THIS IS NOT A RESTORATION.** Every archived `pass1` with an `<ENTRY>` list --
`muddle/<mdl.comp>/pass1.mud.45`, four `7005458/xcompi` revisions, `2100099`,
and the two `mim` copies -- omits `SPECIALIZE`, and `7005401` and `100159` are
bare ITS bodies with no list at all. Nobody exported it, ever.

It is the same *kind* of latent fault as `RET-TMP-AC`'s unsupplied OPTIONAL: an
error the era's build could not hit because it was flattened fbins with bare
atoms -- one `SPECIALIZE`, visible everywhere -- rather than a package per
module. Making the reference resolve is what our packaging costs; it changes no
logic, and the compiled output is byte-identical to MDL 55's.

```diff
--- 2100099/mdl/comp/pass1.mud.45
+++ compil/pass1.mud
@@ -3,1 +3,1 @@
-<ENTRY PASS1 PCOMP PMACRO PAPPLY-OBJECT PAPPLY-TYPE PTHIS-OBJECT PTHIS-TYPE
+<ENTRY SPECIALIZE PASS1 PCOMP PMACRO PAPPLY-OBJECT PAPPLY-TYPE PTHIS-OBJECT PTHIS-TYPE
```

### `strgen.mud`

Two changes, against `7005458/xcompi/strgen.ucr031`.

**`LNTH-GEN`'s list-counting loop restored -- a RESTORATION, and the archive is
8 to 1.** `LNTH-GEN` compiles `<LENGTH .A>` on a LIST. Ours emitted a
rotated loop; every other MDL 55 compiler source emits an `AOBJN` counter, and
so does MDL 55 itself:

| | |
| --- | --- |
| majority | `muddle/<mdl.comp>/strgen.mud.33`, `2100099/…mud.33`, `7005401/…ucr026`, `100332` / `7445` / `mitdata7202` / `1100482` `…mud.2`, `100159/…mud.1` |
| the xcompi form | `7005458/xcompi/strgen.ucr031` -- **ours** |

(`9006234/mudrst/strgen.fix53` and `.sav53` are pure-code binaries, not source,
and the two `mim` copies are a different compiler lineage.)

The generated code is exactly MDL 55's, `MOVSI` / `JUMPE` / `HRRZ` / `AOBJN` /
`HRRZ` against our `HRR` / `TRNE` / `AOBJP` / `HLRZS`. Both are five words, so
NO WORD COUNT WOULD EVER HAVE CAUGHT THIS -- it took a word-for-word diff, and
it cost a runtime failure: `era_oracle.py` case QU2, `<DEFINE QU2 ("ARGS" A)
<LENGTH .A>>`, compiled to 35 words either way and then died `PDP-10 indirect
address chain` when called. Case ST9 has the same five words and happened to
answer correctly, which is how one bug wore two faces.

    ST9  21 = 21   was: same count, different words   now IDENTICAL
    QU2  35 = 35   was: RAISED when called            now IDENTICAL

```diff
--- 7005458/xcompi/strgen.ucr031
+++ compil/strgen.mud
@@ -123,7 +123,7 @@
-     <BRANCH:TAG <SET T1 <MAKE:TAG>>>
-     <LABEL:TAG <SET T2 <MAKE:TAG>>>
-     <EMIT <INSTRUCTION `HRR  <ACSYM .RAC> (<ADDRSYM .RAC>) -1>>
-     <LABEL:TAG .T1>
-     <EMIT <INSTRUCTION `TRNE  <ACSYM .RAC> -1>>
-     <EMIT <INSTRUCTION `AOBJP  <ACSYM .RAC> .T2>>
-     <EMIT <INSTRUCTION `HLRZS  <ADDRSYM .RAC>>>)
+     <EMIT '<`MOVSI 0 *400000*>>
+     <LABEL:TAG <SET T1 <MAKE:TAG>>>
+     <EMIT <INSTRUCTION `JUMPE <ACSYM .RAC> <SET T2 <MAKE:TAG>>>>
+     <EMIT <INSTRUCTION `HRRZ  <ACSYM .RAC> (<ADDRSYM .RAC>)>>
+     <EMIT <INSTRUCTION `AOBJN 0 .T1>>
+     <LABEL:TAG .T2>
+     <EMIT <INSTRUCTION `HRRZ <ACSYM .RAC> 0>>)
```

The replacement text is `2100099/mdl/comp/strgen.mud.33`'s, spliced verbatim.

**`RCHK` added to the ENTRY list (2026-09-08) -- NOT a restoration.** `comsub`
calls it from another package; see `comsub.mud` below. Same kind as pass1's
`SPECIALIZE`: an unexported internal the era's flattened build never noticed.

### `codgen.mud`

Three changes, against `7005458/xcompi/codgen.1`.

**`SETZ` restored on the OPTIONAL entry-vector words -- a RESTORATION, and the
only change here confirmed against a real era BINARY.**

`ARGS-TO-ACS` lays down a small dispatch table for a function with `"OPTIONAL"`
arguments: one word per arity, reached indirectly by `ADDI A,TG` /
`PUSHJ P,@RQRG(A)`. Our lineage emitted those words with a bare tag, so the
opcode field came out zero. Every archived revision but two writes `` `SETZ ``
there, which is `#OPCODE *400000000000*` (`mdllib/op.mud:198`) -- and
`0o400000000000` is *exactly* the bit by which our code vectors differed from
MDL 55's own, on every OPTIONAL shape ever measured.

The hardware ignores bits 0-12 of an indirect word, which is why the compiled
function ran correctly either way and why this survived so long: it is visible
only by diffing whole code vectors against an era binary.

The vote, over the 12 archived copies (7 distinct revisions):

| revision | `SETZ`? |
| --- | --- |
| `7005401/codgen.178`; `2100099/codgen.mud.8` (= `~/muddle`'s copy); `100332`, `7445`, `mitdata7202`, `1100482` `codgen.mud.2`; `9004499`, `9002216` `codgen.mud.6`; `9002206/codgen.mud.1` | **yes** -- 10 copies, 5 revisions |
| `9005201/compil/codgen.160` | no |
| `7005458/xcompi/codgen.1` -- **ours** | no |

The ITS version numbers date it: `codgen.**160**` lacks it, `codgen.**178**`
has it, so `SETZ` was added between the two and our `xcompi` copy (renumbered
`.1`) branched from before it. `2100099`'s revision, which is the *closest* to
ours in the whole archive -- 43 differing lines, this being one -- has it.

But the vote is not what settles it. The MDL 55 ECOMP binary itself emits the
bit, so restoring it is what makes us agree with the compiler that actually ran:

| shape (body `.A` unless shown) | MDL 55 | ours, before | ours, after |
| --- | --- | --- | --- |
| `ZN (A)` | 16 | 16 | 16 |
| `ZOT (A "TUPLE" TU)` | 13 | 13 | 13 |
| `ZO (A "OPTIONAL" (B <>))` | 29 | 29, words 10-11 off by the bit | **29, identical** |
| `ZO2 (A "OPTIONAL" (B 1))` | 29 | 29, same two words | **29, identical** |
| `ZV3` -- MAPF + free SET + `"OPTIONAL"` | 58 | 58, same two words | **58, identical** |

`ZN` and `ZOT` are the control: they have no entry vector at all, so a change
that merely sprayed the bit would show up there. The earlier six-shape
battery's remaining OPTIONAL rows -- `ZT` two exits 38, `ZV4` 61 -- differed in
the same two words with the same two values, so the same restoration covers
them; their source text was never written down, so they are not re-measured
here.

```diff
--- 7005458/xcompi/codgen.1
+++ compil/codgen.mud
@@ -969,1 +969,1 @@
 	    <COND (<G=? .RQRG 0>
 		   <REPEAT ()
 			   <AND <EMPTY? <REST .INAME>> <LABEL:TAG .TG>>
-			   <EMIT <INSTRUCTION <1 .INAME>>>
+			   <EMIT <INSTRUCTION `SETZ <1 .INAME>>>
 			   <AND <EMPTY? <SET INAME <REST .INAME>>>
 				<RETURN>>>)>)>)
```

Pinned by `tests/test_optional_entry_vector.py`.

**A SPECIAL argument is marked `FUDGE` when its binding is emitted -- NOT a
restoration; no archived text has it, and MDL 55's binary demonstrably does.**

`SET-GEN` decides whether the value it stores has a STATIC type. It takes the
DECL's type only for a symbol that is not SPECIAL -- or whose `SPEC-SYM` is
the atom `FUDGE`, `BIND-CODE`'s marker for "SPECIAL, but bound at entry with
the DECL in the binding, so the interpreter enforces it and the type can be
trusted". `BIND-CODE` has two binding loops. The general one marks every
symbol it binds before the prologue; the fast one, which binds a plain
function's arguments (`AC-HACK` is `(STACK)`), pushes the SPECBIND triplet and
marks nothing. So a SPECIAL argument reached `SET-GEN` as plain `T`, the DECL
was refused, and the value went into ACs as a DYNAMIC datum: the type word
loaded too, and for a datum already static, an `EXCH` to put it right.

That is the whole of `SP2`, the last case in `tools/era_oracle.py` that
differed from MDL 55 by words alone, and it was NOT about `(!.A)`: ten shapes,
every SET of a SPECIAL argument to a value of known type, differed the same way
-- `<SET A .A>`, `<SET A .B>` with B SPECIAL or not, `<SET A <REST .A>>`, a
SET as the last form, two SETs, a `<LIST FIX>` DECL -- while every SET whose
value comes back dynamic from a call (`(1 !.A)`, `(1 2)`), a FIX, an `ANY`
DECL, or an AUX (bound by the general loop, so marked) was already identical.

| case | shape | MDL 55 | before | after |
| --- | --- | --- | --- | --- |
| SP2 | `<SET A (!.A)> .A` | 25 | 27 | **25** |
| SP12 | `<SET A .A> .A` | 25 | 27 | **25** |
| SP13 | `<SET A .B> .A`, both `<SPECIAL LIST>` | 34 | 36 | **34** |
| SP15 | `<SET A <REST .A>> .A` | 28 | 29 | **28** |
| SP16 | `<SET A (!.A)>` last | 25 | 26 | **25** |
| SP5 | AUX `(A (1 2))` SPECIAL -- general loop, control | 31 | 31 | 31 |
| SP6 | `<SET A (1 !.A)>` -- dynamic from a call, control | 28 | 28 | 28 |

All eighteen SP cases and the loop controls (W5, ZV3, D0) are word-for-word
MDL 55's with it, and none moved that was not meant to.

The ROUTE was excluded first. `SET-ANA`'s other way to a static type,
`TYPE-INFO`, cannot supply one: `TYPESAME` answers `T`, never a type, in every
archived `chkdcl`, so `ISTYPE-GOOD?` rejects it for SPECIAL and non-SPECIAL
alike, and non-SPECIALs were only ever right through the same DECL fallback.
`BIND-CODE` and `SET-GEN` are the same text in all eleven archived `codgen`
revisions (`9005201/codgen.160` differs elsewhere), so this is a place where
the binary MIT shipped is not any source we hold -- the same situation as the
`SETZ` bit above, settled the same way, by the binary.

```diff
--- 7005458/xcompi/codgen.1
+++ compil/codgen.mud
@@ -244,3 +244,4 @@
 	    <SET SPECD T>
-	    <SET TOT-SPEC <+ .TOT-SPEC 6>>>
+	    <SET TOT-SPEC <+ .TOT-SPEC 6>>
+	    <PUT .SYM ,SPEC-SYM FUDGE>>
 	   <SET TRG <- .TRG 1>>)
```

`FUDGE` is truthy, so every other `<SPEC-SYM ...>` test still sees the symbol
as SPECIAL; only `SET-GEN`'s `==? FUDGE` reads the marker, and the general loop
already applied it to everything else bound at entry. Pinned by
`tests/test_special_set_static_type.py`.

**`BOOL-GEN`'s empty-argument value -- the codgen half of the `symana` era bug
above (2026-09-10).**

```diff
--- 7005458/xcompi/codgen.1
+++ compil/codgen.mud
@@ -1359,1 +1359,5 @@
-    (<EMPTY? .PREDS> <SET LOCN <MOVE:ARG <REFERENCE .RESULT> .WHERE>>)
+    (<EMPTY? .PREDS>
+     <SET LOCN <MOVE:ARG <REFERENCE <COND (.NOTF <COND (.DIR T) (ELSE <>)>)
+				      (.DIR <>)
+				      (ELSE T)>>
+			 .WHERE>>)
```

`RESULT` is the value a boolean delivers when a clause ENDS it early -- `<>`
for AND, `T` for OR (before `DIR` and `NOTF` turn it) -- and the era used it
for the empty case too, so a compiled `<AND>` answered `#FALSE`. An empty
boolean is the case where nothing ended it: `<AND>` is `T`, `<OR>` is
`#FALSE`, and under a `NOT` the other way round. Never reached on the era,
whose symana could not compile the form at all (above).

### `bitsgen.mud`

One change, against `7005458/xcompi/bitsge.ucr002`.

**`ZERQ` answers 0, not T, for a two-argument `PUTBITS` -- a RESTORATION of
behaviour no archived source has.** `ZERQ` looks at a `PUTBITS` node's kids
and says what constant is being deposited: 0 when there is no third argument,
the value when it is a quoted 0 or an all-ones mask, false otherwise. Its first
clause was `(<==? <LENGTH .L> 2>)` -- a predicate-only COND clause, whose value
is **T**. Every caller then treats that T as a number. With a constant bit
pointer the 18-bit and mask arms do `<L=? .NUM 0>` and `<0? .NUM>` on it and
the compiler dies (`comparison on non-number`, `ARG-WRONG-TYPE`); with a
variable bit pointer the ELSE arm does `<REFERENCE .NUM>` and the atom T goes
into the reference vector, so the generated `DPB` deposits **T's value word**
where a 0 belongs.

MDL 55 does neither. `tools/era_oracle.py` cases PB1-PB12 walk every arm:

    PB1-PB4  <PUTBITS .A <BITS 18 0>> and friends   ours: compiler RAISED     era: HLLZS / HRRZS / ANDCMI / TLZ
    PB5      <PUTBITS .A .B>                        ours: MOVE C,n(R) of T    era: MOVEI C,0
    GK137    the same shape, from the SUBR grid     ours: MOVE C,n(R) of T    era: MOVEI C,0
    PB8/11   <PUTBITS .A .B 7> / 5                  IDENTICAL either way

The archive holds two revisions of this file and they differ in exactly one
line, this ELSE arm: `bitsge.ucr001` referenced a literal 0 whenever `ZERQ`
was true (so a constant 7 would have been deposited as 0 -- PB8 rules it out,
MDL 55 emits `MOVEI C,7`), and `bitsge.ucr002` referenced `.NUM` (ours, which
is right for 7 and wrong for the missing argument). The binary MIT shipped
embodies a third text that got both right; the smallest source that does is
`ZERQ` returning 0 for two kids, and with it all fourteen cases are
word-for-word MDL 55's and the era's own compiled `<PB5 -1 <BITS 3 0>>`
answers -8, as ours now does.

```diff
--- 7005458/xcompi/bitsge.ucr002
+++ compil/bitsgen.mud
@@ -243,3 +243,3 @@
 <DEFINE ZERQ (L "AUX" NUM) 
 	#DECL ((L) <LIST [REST NODE]>)
-	<COND (<==? <LENGTH .L> 2>)
+	<COND (<==? <LENGTH .L> 2> 0)
```

### `newrep.mud`

Two changes against `7005458/xcompi/newrep.ucr056`, and they are of **different
standing** -- one restores archived text, the other does not exist anywhere.

#### STORE-SAVED-ACS records the store -- a RESTORATION

**Present in 10 of the 11 archived `newrep`s. Only our `7005458/xcompi`
lineage omits it.** Without it, a one-argument MAPF's AGAIN state is stored by
LOOP-RESTORE, republished onto RETURN-ST, and stored AGAIN by
MERGE-SINGLE-RETURN one instruction later -- after the AC has been reloaded
with the loop pointer -- so the variable's slot ends each iteration holding
that pointer and the function QUIETLY RETURNS THE WRONG LIST:

    <DEFINE W5 (FRM A) #DECL ((FRM A) LIST)
      <MAPF <> <FUNCTION (X) <SET A (.X !.A)>> .FRM> .A>

    <W5 (1 2 3) ()>    interpreted  (3 2 1)     MDL 55  (3 2 1), 42 words
                       before       (3),  43 words
                       after        (3 2 1), 42 words

#### MERGE-SINGLE-RETURN's ELSE arm -- an INVENTION, ours

**This clause is in NO archived revision.** All eleven archived
`MERGE-SINGLE-RETURN`s carry the identical three-form ELSE arm, ours included.
It is the fix for PRE-ALLOC-VAR, and it must be read as ours, not MIT's.

MERGE-SINGLE-RETURN walks `,ALLACS`, so it meets one SYMTAB once per AC it
occupies. Its ELSE arm calls `SMASH-ITEM-INTO-DATUM`, which ADDS the symbol to
the residues of the ACs its new datum names -- and nothing REMOVES it from the
ACs the new datum does NOT name. The new datum can name fewer, because a DECLed
variable's type half collapses from an AC to a static type. The stranded AC then
holds a symbol whose INACS is `<>`, and `SAVE-STATE`'s `<DATUM !<SINACS .X>>`
splices `#FALSE` and applies DATUM to nothing: TOO-FEW-ARGUMENTS-SUPPLIED, at a
site with no visible connection to the cause.

```diff
--- 7005458/xcompi/newrep.ucr056
+++ compil/newrep.mud
@@ -641,7 +641,8 @@
 					  <==? .AC <DATTYP .CINAC>>
 					  <TYPE? <DATVAL .CINAC> AC>>>>
-			   <SPEC-STOREV .SYMT .CINAC <CSTORED-SLOT .PTR>>)>
+			   <SPEC-STOREV .SYMT .CINAC <CSTORED-SLOT .PTR>>
+			   <PUT .PTR ,CSTORED-SLOT T>)>
 		    <SET PTR <REST .PTR ,LENGTH-CSTATE>>>>
@@ -869,7 +870,13 @@
 		       (ELSE
 			<PUT .SYMT ,STORED <CSTORED-SLOT .CP>>
 			<SMASH-INACS .SYMT <CINACS-SLOT .CP>>
-			<SMASH-ITEM-INTO-DATUM .SYMT <CINACS-SLOT .CP>>)>
+			<SMASH-ITEM-INTO-DATUM .SYMT <CINACS-SLOT .CP>>
+			<MAPF <>
+			      <FUNCTION (ACX)
+				 <COND (<AND <N==? .ACX <DATTYP <CINACS-SLOT .CP>>>
+					     <N==? .ACX <DATVAL <CINACS-SLOT .CP>>>>
+					<FLUSH-RESIDUE .ACX .SYMT>)>>
+			      ,ALLACS>)>
 		 <SET CP <REST .CP ,LENGTH-CSTATE>>>>
```

**The evidence, and its limit.** With the clause, five functions compile to
MDL 55's own word count exactly, each answering what the interpreter answers:

| function | MDL 55 | ours |
| --- | --- | --- |
| `<SET S (!.S)>` then `<COND (T <MAPF ...SETs S...> .S)>`, `#DECL LIST` | 43 | 43 |
| the same with `#DECL <LIST [REST FIX]>` | 36 | 36 |
| the same with `#DECL ANY` (never failed) | 62 | 62 |
| W5 | 42 | 42 |
| ZV3 | 58 | 58 |

and PRE-ALLOC-VAR itself compiles, 97 words. That is strong evidence the clause
produces era-correct OUTPUT. It is **not** evidence that MIT's compiler
contained this code.

**The live risk**, recorded so it is not forgotten: it may be masking a defect
upstream -- the symbol should perhaps never have been under two ACs there, or
our first encounter should have taken arm 1 where it takes ELSE. Either would
make this a correct-looking patch over a wrong state. Our
`MERGE-SINGLE-RETURN` is *not* an outlier against the archive, so the SOURCE is
demonstrably not where our build and the era's diverge. Anyone who finds a way
to instrument the era's own compiler should spend it here first.

Six conditions are each necessary to reach the fault, every one with a
compiling counterexample: a specific DECL on the variable, a self-splicing
`<SET S (!.S)>`, a COND (not PROG, not AND), a MAPF (not REPEAT), that MAPF
setting the same variable, and the COND arm continuing after the loop.

### `comsub.mud`

The 2100099 revision (`2100099/mdl/comp/comsub.mud.10`, = `~/muddle`'s), with
`GET-SUB-DATA` added to its ENTRY list -- one RESTORATION and one export.

**The restoration.** `SUBSTRUC-GEN` compiles `<SUBSTRUC s a n <REST s k>>`,
copying within one structure, as a `BLT`. Our `7005458/xcompi/comsub.ucr009`
set the copy up as if every element were ONE word; a VECTOR's are two, and
every other archived revision (`100159`, `2100099`/`~/muddle`,
`7005401/comsub.9`) doubles the count -- one `ASH` in ours against three in
each of them. mat.mud's `TABLE-INSERT` is that shape, and `era_oracle.py`
case TI1 (`<SUBSTRUC .V 0 .N <REST .V .F>>`, V a VECTOR) came out two words
short and ANSWERED WRONG, `[1 3 4]` for `[1 2 4]`; TI2, the UVECTOR twin, was
already right. `7005401/comsub.9` is the 55-era tape's own and was tried
first: its functions take different arguments from our callers
(`TOO-FEW-ARGUMENTS-SUPPLIED`). The 2100099 text drops in, and with it TI1 and
TI2 are word-for-word MDL 55's and answer correctly.

**The export -- NOT a restoration.** `backan.mud`'s `SUB-CASE-1` calls
`GET-SUB-DATA`, which only `comsub` defines and no archived `comsub` exports;
`comsub`'s own `SUB-CASE-1` in turn calls `strgen`'s internal `RCHK`. Both
`SUBSTRUC` shapes died `unassigned atom` on one or the other. The same latent
fault as pass1's `SPECIALIZE`: bare atoms in a flattened build, packages here.
`backan` gains `<USE "COMSUB">` for it.

### `backan.mud`

One change, against `7005458/xcompi/backan.ucr002`: `"COMSUB"` added to the
USE list, so its call to `GET-SUB-DATA` resolves. See `comsub.mud`.

```diff
--- 7005458/xcompi/backan.ucr002
+++ compil/backan.mud
@@ -5,1 +5,1 @@
-<USE "CHKDCL" "COMPDEC" "SYMANA">
+<USE "CHKDCL" "COMPDEC" "SYMANA" "COMSUB">
```

### `mapgen.mud`

One change, against `7005458/xcompi/mapgen.ucr068` -- a RESTORATION from the
55-era tape's `7005401/compil/mapgen.ucr083` (and `100159`'s `mapgen.mud.2`).

`varana` writes a function's `SSLOTS` as **-1** when there are none and the
prologue is already out, a sentinel. `HMAPFR`, generating a MAPF whose
FUNCTION has an "AUX" and an inner MAPF with MAPSTOP (mat.mud's
`GET-FILENAMES-FROM-FILE`; `era_oracle.py` MF4, MF5, MF8), takes that -1 as a
count, and `SALLOC:SLOTS -1` reaches `cup`'s `FIXAD` as `<ILIST -1 ...>`:
`NEGATIVE-ARGUMENT`. The 55-era tape's text guards it:

```diff
--- 7005458/xcompi/mapgen.ucr068
+++ compil/mapgen.mud
@@ -1091,3 +1091,4 @@
 	 <PROG ()
-	       <SALLOC:SLOTS .NSLOTS>
-	       <ADD:STACK .NSLOTS>
+	       <COND (<G? .NSLOTS 0>
+		      <SALLOC:SLOTS .NSLOTS>
+		      <ADD:STACK .NSLOTS>)>
 	       <EMIT-PRE <SET PRE T>>>>
```

**What is left, recorded.** With the guard all three compile, and every
INSTRUCTION word is MDL 55's; the literal pool is one word shorter. The era's
carries a `[3,,3]` no instruction references, interned between its `0` and
its `[4,,4]`, so its pre-peephole stream had one instruction ours never emits
and the peephole removed it. That is the rest of the 220 lines by which the
era's `mapgen` differs from ours, and it is not a drop-in: it reads codgen's
`NSLOTS` outside the extent our codgen binds it. MF4 230/229, MF5 116/115,
MF8 108/107 stay DIFFER by that dead literal alone.

## `spcgen.mud` -- era source plus a package wrapper

Closest original `7005401/compil/spcgen.7` (byte-identical text in
`100159/mdl/comp/spcgen.mud.1`). The MDL is identical; what was added is the
TOPS-20 package header, because the copy is a bare ITS body (on ITS every
module lived inside one `<PACKAGE "CC" "ICC">` opened by the load file, so the
individual files declare nothing).

**WHICH REVISION, and why it changed (2026-09-08).** The archive holds two
texts of `SPEC-GEN`, the generator for `<PUT s n <op <n s> ...>>` clobbered in
place:

| text | copies |
| --- | --- |
| the 1977 one, `spcgen.mud.2` | `100332`, `1100482`, `7445`, `9006010`, `9006018`, `mitdata7202` -- **what this file used to be** |
| the 55-era tape's, `spcgen.7` | `7005401/compil`, `100159/mdl/comp` -- **now** |

They differ in ONE decision, whether the AC holding the operand may be
clobbered so the store is `ADDB` (memory and AC) rather than `ADDM`:

```diff
-			   <EMPTY? <ACRESIDUE .AC>>
+			   <OR <EMPTY? <ACRESIDUE .AC>>
+			       <ALL-STORED? <ACRESIDUE .AC>>>
```

plus the operand generated `DONT-CARE` instead of into a `FIX` datum, and no
`MUNG-AC`. The 1977 text refuses whenever the AC still names a variable; the
later one also accepts an AC whose variables are all STORED -- which the
operand of a `+` always is. MDL 55's binary does the latter: `era_oracle.py`
case CU4 (mdllib's `CUP+` verbatim, with the editor's DECLed CURSOR NEWTYPE)
is 81 words either way and differed in exactly one, `ADDB D,3(E)` against our
`ADDM`; with this text it is word-for-word MDL 55's, and so are the eight
other CU shapes and eleven structure controls measured beside it. The
`mdllib` self-host run is where it surfaced: `CUP+` and `CUP^` would not
compile at all.

The harness route to it was longer than the fix. `PUT-GEN` binds
`PUT-COMMON-DAT` as an unassigned SPECIAL AUX and reads it after the putter;
on this shape the 1977 `SPEC-GEN` never SET it (`MUNG?` false), so ours died
`LVAL of unassigned atom` where MDL 55 -- measured on compiled one-liners --
also dies on an unassigned SPECIAL read (`NON-STRUCTURED-ARG-TO-INTERNAL...`
out of a compiled `<MEMQ 1 .X>`). The right text SETs it, so neither side
reads it there. A default for the unassigned read was tried and rejected: it
made the count right and one word wrong.

```diff
--- 7005401/compil/spcgen.7
+++ compil/spcgen.mud
@@ -1,3 +1,6 @@
+<PACKAGE "SPCGEN">
+<ENTRY SPEC-GEN SPEC-PUT-GEN>
+<USE "CODGEN" "CACS" "CHKDCL" "COMCOD" "COMPDEC" "STRGEN">
 
 <DEFINE SPEC-GEN (N D TPS OFFS
@@ -51,4 +54,5 @@
 <DEFINE SPEC-PUT-GEN (N W)
-	<PUT-GEN .N .W T>>
+	<PUT-GEN .N .W T>>
+<ENDPACKAGE>
```

Pinned by `tests/test_put_clobber_addb.py`.

## The five files with no era MDL original

Not modified era source -- the era had no MDL for these, so there is nothing to
diff against. Each says so in its own first line.

| file | what the era had | what this file is |
| --- | --- | --- |
| `atosq.mud` | `7005401/compil/atosq.ucr005`, 448 bytes of PDP-10 assembly -- vendored beside it, verbatim, since 2026-09-09 | the BOOTSTRAP for the source build; the era's assembly replaces it once the assembler is up (below) |
| `popwr2.mud` | only `popwr2.fbin`, whose body is `%<PCODE "WOFCH" 39>` | assembler source reconstructed from the pure-code block; assembles to its 16 words exactly (below) |
| `wofch.mud` | only `wofch.fbin`, `%<PCODE "WOFCH" 0>` | assembler source reconstructed from the same block; its 6 code words exactly, the record not (below) |
| `nt.mud` | `7005401/compil/nt.1`, assembler | one line: `<NEWTYPE OPCODE!-OP WORD>` |
| `mudref.mud` | `7005401/compil/mudref.18`, assembler | one line: `<NEWTYPE MUDREF!-OP WORD>` |

### The reconstructed assembly, measured (2026-09-09)

`popwr2.fbin` and `wofch.fbin` are 113 and 106 bytes: a `<PCODE "WOFCH">` and a
`SETG` of an RSUBR whose code slot points into the pure-code database. The
block they point into (`9006255/mudsav/sav.file`, "WOFCH") was disassembled
and holds three routines, each followed by its literals and the assembler's
global-symbol record: WOFCH at 0, an ITS routine SNAMES at 7 (a STRING-to-SIXBIT
loop and a `.CALL`, named by no fbin and no load file), POPWR2 at 39. JFFO,
IMUL by a replication constant and byte-pointer loops are not things the MDL
compiler emits, so the block was hand-written assembler whose source is lost;
MIM's later `cargen.mud` re-implemented POPWR2 in MDL (and until this date that
text, verbatim, was `popwr2.mud`).

`wofch.mud` and `popwr2.mud` are now that code read back into the assembler's
own language, in the style of `atosq.ucr005`, and the claim for them is a
measurement, not an argument. Assembled with CODING's `FILE-ASSEMBLE`:

| file | against | result |
| --- | --- | --- |
| `popwr2.mud` | block words 39-54 | 16/16 identical -- code, the literal -35, the record (squoze `POPWR2`, 0, 2) |
| `wofch.mud` | block words 0-6 | 6/6 code and literal identical; the block's entry then ends in ONE zero word where this assembler (every revision we hold) records the `<TITLE>` name, as it did for POPWR2 in the same block -- so the block's WOFCH came from an assembler we do not have, and the file reproduces its code, not its record |
| `atosq.ucr005` | `9006260/clr/atosq.nbin`, `natosq.nbin`, mdl55's `clr-60/natosq.nbin` and `atosqx.nbin` | 20/20 identical to all four (`100332/compil/atosq.nbin.2` is an older binary format the loader does not read) |

The calibration is the third row: the era's own assembly source through our
interpreted assembler reproduces the era's own binary word for word, which is
what lets the first two rows mean something. Pinned by
`tests/test_assembler_reconstructions.py`. SNAMES is not reconstructed --
nothing loads it and its `.CALL` block is ITS-only -- so the block as a whole
is not rebuilt, only the two entries the compiler uses.

The block records no local labels, so the reconstructions' are ours, and
one choice was measured wrong before it was right: `FOO`, the label
`atosq.ucr005` itself uses, is also an interpreter symbol in the compiler
image's table (4633 names), and this assembler resolves a FORWARD reference to
a not-yet-defined label against that table at once -- `<JFFO A* FOO>` ahead of
`FOO`'s definition assembled to the interpreter's FOO, and every compile that
reached POPWR2 died on a zero word there. `atosq`'s FOO is a backward
reference and never asks the table. POPWR2's forward label is `GOTBIT`.

How the source build uses them (`tools/era_compiler.py`, `EC_SOURCE`): the
two fbins are not staged; after CODING loads, the three files are
`FILE-ASSEMBLE`d on the default path. ATOSQ needs the extra step because
`coding.mud` line 96 FLOADs `CLR;ATOSQ NBIN` while the assembler is itself
loading and the assembler needs an ATOSQ to assemble anything: that FLOAD gets
the MDL bootstrap `atosq.mud`, and the assembled `atosq.ucr005` then replaces
it on every atom the bootstrap FUNCTION was on. Every other configuration
FLOADs the shipped binaries, whose words are these.

THIS MACHINE'S CODE FOR ALL OF IT. Every piece of machine code in this tree
has a Python peer, so the compiler builds and compiles with the PDP-10 emulator
switched off (`PYMDL_NO_PDP10`, which the build takes as `EC_SOURCE=all`):
`pymac/wofch.py` (WOFCH, POPWR2 -- held against the era block on all 128
characters and thirty inputs), `pymac/atosq.py` (ATOSQ, the composition of the
HACK-NAME, SUBR-LABEL and SQUOZE natives), `pymac/connect_dir.py`, and the
natives that `sbrnam` and `pureq` stand for. `era_compiler` registers them as
apply-boundary overrides on the RSUBR names, as PRIM-CODE already was, so the
era words stay in the image for the tests and are never entered. Pinned by
`tests/test_compiler_without_emulator.py`: 14/14 compile with the emulator off
(0/14 before the peers).

`primhk.mud`, `sbrnam.mud` and `connect-dir.mud` ARE the era's own files,
byte-identical to the archive -- but they are PDP-10 ASSEMBLER, not MDL, so
nothing FLOADs them. (`assem.mud` is also byte-identical to its original, but
it is not assembler source of anything: it is `<mdl.int>/assem.all`, the MIDAS
batch script that assembles the INTERPRETER's modules, staged under the name
`assem.fbin` in the source configuration, where nothing needs it.) They are here as the record of what those routines did;
the running code is a Python peer (`src/pymdl/pymac/primhk.py`) or a staged
binary.

## The 39 unmodified files

Each byte-identical to the named archived file. The tree is deliberately a mix
-- most of it the 1980-81 `7005458/xcompi` snapshot, with individual files from
`2100099`, `7005401` and `100332` where xcompi lacks them.

| file | archived original | file | archived original |
| --- | --- | --- | --- |
| `advmes` | 7005458/xcompi/advmes.ucr009 | `allr` | 7005458/xcompi/allr.ucr014 |
| `assem` | 2100099/mdl/int/assem.all.7 | | |
| `bitana` | 7005458/xcompi/bitana.ucr004 | | |
| `bittst` | 7005458/xcompi/bittst.ucr009 | `bophac` | 7005401/compil/bophac.2 |
| `buildl` | 7005458/xcompi/buildl.ucr019 | `carana` | 7005458/xcompi/carana.ucr337 |
| `cargen` | 7005458/xcompi/cargen.ucr030 | `case` | 7005458/xcompi/case.ucr056 |
| `cback` | 7005458/xcompi/cback.ucr017 | | |
| `chkdcl` | 7005458/xcompi/chkdcl.ucr044 | | |
| `comcod` | 2100099/mdl/comp/comcod.mud.45 | `compdec` | 7005458/xcompi/compde.ucr029 |
| | | `comtem` | 7005458/xcompi/comtem.ubtb53 |
| `confor` | 7005458/xcompi/confor.ucr007 | `connect-dir` | 100332/compil/connect-dir.mud.2 |
| `cprint` | 7005458/xcompi/cprint.ucr016 | `cup` | 7005458/xcompi/cup.ubtb55 |
| `eupdat` | 7005401/compil/eupdat.gen | `infcmp` | 7005458/xcompi/infcmp.ucr020 |
| `istruc` | 7005458/xcompi/istruc.ucr102 | `lnqgen` | 7005458/xcompi/lnqgen.ucr009 |
| `mapana` | 7005458/xcompi/mapana.ucr230 | | |
| `mapps1` | 7005458/xcompi/mapps1.ucr206 | `mmqgen` | 7005458/xcompi/mmqgen.ucr027 |
| `mudhak` | 9006260/clr/mudhak.3 | `ncomfi` | 7005458/xcompi/ncomfi.3 |
| `newop` | 7005401/compil/newop.ucr002 | `notana` | 7005458/xcompi/notana.ucr116 |
| `notgen` | 7005458/xcompi/notgen.ucr120 | `nprint` | 7005458/xcompi/nprint.ucr021 |
| | | `peeph` | 7005458/xcompi/peeph.ucr093 |
| `primhk` | 7005401/compil/primhk.1 | `prntyp` | 7005458/xcompi/prntyp.ucr005 |
| `sbrnam` | 7005458/xcompi/sbrnam.ucr001 | `strana` | 7005458/xcompi/strana.ucr362 |
| | | `subrty` | 7005458/xcompi/subrty.ucr060 |
| `varana` | 7005458/xcompi/varana.ucr040 |  |  |

## Verifying any of this

    # the manifest, regenerated and checked
    python tools/mdl_manifest.py            # rewrite
    python tools/mdl_manifest.py --check    # non-zero if stale

    # where our source is a minority against the archive
    python tools/era_source_outliers.py
    # our signatures against the #DECLs in MIT's own fbins
    python tools/era_source_audit.py

    # a staged tree is now a PLAIN COPY -- this should print nothing
    python -c "import sys; sys.path[:0]=['tools','src']; \
               import era_compiler as EC; EC.stage('/tmp/x')"
    diff -r src/pymdl/mdl/compil /tmp/x/compil

`tools/era_selfhost.py`'s docstring is the running record of how each change
was found, including the retractions along the way.
