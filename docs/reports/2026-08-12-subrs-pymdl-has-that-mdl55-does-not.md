# Three oracle rows that are *not* pymdl defects: SUBRs the era image lacks

- **Date:** 2026-08-12
- **Reporter:** MDL 55 differential oracle, round six (`tools/oracle/corpus-round6.mdl`)
- **Component:** none — instrument/scope notes
- **Severity:** informational — recorded so these rows are not re-litigated,
  and so nobody "fixes" pymdl toward a limitation of the measuring image.

## `ASSOCIATED?` and `PURE?` do not exist in MDL 55

| expression | MDL 55 | pymdl |
|---|---|---|
| `<PROG () <PUTPROP A6B B6 1> <ASSOCIATED? A6B B6>>` | `*ERROR* UNBOUND-VARIABLE ASSOCIATED? VALUE` | `T` |
| `<ASSOCIATED? NEVER6 NEVER6B>` | `*ERROR* UNBOUND-VARIABLE ASSOCIATED? VALUE` | `#FALSE ()` |
| `<PURE? "AB">` | `*ERROR* UNBOUND-VARIABLE PURE? VALUE` | `#FALSE ()` |

The atoms are unbound in the era, i.e. no such SUBR — these are later-MDL or
pymdl-side additions. pymdl's answers look correct on their own terms and
nothing should change; the rows simply cannot be adjudicated by this oracle.
(The rest of the ch13 association block agreed in full, including repeated
`PUTPROP`, structures and non-atoms as items, and `<GET item ind>` reading an
association.)

## `SORT` is unusable in the era image

| expression | MDL 55 | pymdl |
|---|---|---|
| `<SORT <> [3 1 2] 1 0>` | `*ERROR* UNASSIGNED-VARIABLE SORTX GVAL` | `[1 2 3]` |
| `<SORT ,L? [3 1 2]>` | `*ERROR* UNASSIGNED-VARIABLE SORTX GVAL` | `[3 2 1]` |
| `<PROG ((V [3 1 2])) <SORT <> .V> .V>` | `*ERROR* UNASSIGNED-VARIABLE SORTX GVAL` | `[1 2 3]` |

`SORT` in MDL 55 is a thin SUBR over the **RSUBR** `SORTX` (7.6.3.2), and
`SORTX` is not loaded in the booted `MUDSAV` image the oracle runs — its
GVAL is unassigned. So the era cannot answer any `SORT` question here.

This is a real limit on what the oracle can cover: pymdl's `SORT` (and the
`sort.3`-derived error names in `spec_subrs.py`) are checked against the
manual and the era *source*, but cannot be checked against the era
*running*. Loading `SORTX` into the image — it is on the tape — would lift
the limit and is the only way these rows become testable.
