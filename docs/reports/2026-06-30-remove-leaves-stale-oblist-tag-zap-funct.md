# `<REMOVE>` leaves the atom's OBLIST tag stale (atom not in any table but `OBLIST?` still true) — ZAP can't assemble a routine whose name == a local

- **Date:** 2026-06-30
- **Reporter:** zsystem ZAP bring-up (assembling real Zork I)
- **Component:** `pymdl` — `subrs/oblist.py` `REMOVE` (and `OBLIST?`/the atom oblist tag).
- **Severity:** medium-high — `REMOVE` doesn't make the atom oblist-less, so a later
  `REMOVE`/`OBLIST?` on it is wrong. Blocks ZAP's `P*FUNCT` on any routine whose name
  collides with one of its locals (Zork I's `gclock` `INT` routine), aborting the assemble.

## The pymdl bug

Per MDL ch15, `<REMOVE atom oblist>` removes the atom from the oblist *and* the atom becomes
oblist-less — `<OBLIST? atom>` is then `#FALSE`. pymdl pops the atom from the oblist's table
but leaves the atom's `.oblist` attribute pointing at the (now-not-containing) oblist:

```python
import pymdl
i = pymdl.new_interpreter(); ev = lambda s: pymdl.evaluate_str(s, i)
ev('<SETG U <MOBLIST UF 1>>')
ev('<SETG A <INSERT "X" ,U>>')
ev('<OBLIST? ,A>')        # #OBLIST  (in UF -- correct)
ev('<REMOVE ,A>')         # returns A
ev('<OBLIST? ,A>')        # #OBLIST  -- WRONG, should be #FALSE (A is no longer in UF)
ev('<LOOKUP "X" ,U>')     # #FALSE   (correctly gone from UF's table)
ev('<REMOVE ,A>')         # #FALSE   -- looks in the stale oblist tag, finds nothing
```

So the atom and its oblist disagree: the table no longer has it, but the atom still claims
membership. `REMOVE` should clear the atom's oblist (and `OBLIST?` should read the real
state).

## How it blocks ZAP

ZAP's `P*FUNCT` (zap.mud.171:250) sets up a function's locals. For each local it does:

```
<OR <GASSIGNED? .ATM> <REMOVE .ATM>>                 ; if the local name isn't a global, un-intern it
<SET ATM <OR <LOOKUP <SPNAME .ATM> ,LOCALS> <INSERT <SPNAME .ATM> ,LOCALS>>>
```

Zork I's clock routine is declared with a local **whose name is the routine's own name**
(gclock.zil:31):

```
<ROUTINE INT (RTN "OPTIONAL" (DEMON <>) E C INT) ...>   ; routine INT, local INT
;  -> .FUNCT INT,RTN,DEMON=0,E,C,INT
```

The routine name and the local read to the **same** `INT` atom (same oblist path), sitting
in the `UNDEFINED` oblist from a forward `<CALL INT>`. Processing the *local* `INT` runs
`<REMOVE INT>`, popping it from `UNDEFINED`. Then the routine *label* `INT` is promoted to
`GLOBALS` with the standard idiom `<INSERT <REMOVE .LBL> .OB>` (DEFINE-LABEL,
zap.mud.171:610) — but `<REMOVE INT>` now returns `#FALSE` (the atom still *claims* it's in
`UNDEFINED`, but the table doesn't have it), so `<INSERT #FALSE …>` raises:

```
LOOKUP/INSERT need a STRING or ATOM
```

— in ZAP pass #1, the first time it reaches the `INT` routine.

## Reproduction

Minimal pymdl snippet above. Full path: assemble Zork I (`gclock`'s `INT` routine) — the
complete game now compiles through ZILCH to `.zap` (440/440 routines), and
`zsystem.zap.assemble(i, 'ZORK1')` aborts in pass #1 at `<INSERT #FALSE>` on `INT`. A ZAP-only
repro is a `.FUNCT INT,X,INT` whose `INT` was forward-referenced.

## Status

This is the first wall assembling a real game with ZAP (after the full ZILCH compile). Making
`REMOVE` leave the atom genuinely oblist-less should fix `OBLIST?`/`REMOVE` consistency; please
also confirm it carries ZAP past the `INT` name collision (the routine-name/local-name case),
since the underlying issue is the same atom being un-interned once as a local and then expected
in `UNDEFINED` as the routine label.

## RESOLVED (2026-06-30, commit pending)

The engine bug — the one in the minimal repro — is fixed. `<REMOVE atom [oblist]>` now leaves
the removed `ATOM` genuinely oblist-less, and `<OBLIST? atom>` reflects it.

- `subrs/oblist.py` `s_remove`: after popping the atom from the table, flag it `_homeless`
  (the atom keeps its `.oblist` tag so its value cell stays reachable, but it is no longer
  *on* an OBLIST). Per §15.7.5 a second `<REMOVE>` then returns `#FALSE`.
- `OBLIST?`: a `_homeless` atom returns `#FALSE`. A pure table-membership check was rejected
  because built-in atoms (e.g. `+`) aren't physically in `INITIAL`'s bucket, so they would
  have regressed to `#FALSE`.
- `INSERT` (re-home branch): clears `_homeless` when the atom is re-INSERTed, so the move
  idiom `<INSERT <REMOVE a> ob>` re-homes it (same object, value cell migrated). Identity is
  preserved (no `uninterned` toggle, so `==`/hash are untouched).

The exact repro now reads:

```
<OBLIST? ,A>   ; #OBLIST   (in UF)
<REMOVE ,A>    ; X!-UF
<OBLIST? ,A>   ; #FALSE ()  <- was #OBLIST
<REMOVE ,A>    ; #FALSE ()
<INSERT ,A ,G> ; X!-GF      (re-homed; OBLIST? ,A -> #OBLIST again)
```

Full pymdl suite green (367 passed). Builtins (`<OBLIST? +>`) and default atoms
(`<OBLIST? FOO>`) are unaffected.

**ZAP confirmation left to the zsystem agent.** Running `zap.assemble(interp, 'gclock')` now
gets *past* the originally-reported point into pass #1 but still ends in
`LOOKUP/INSERT need a STRING or ATOM`. That end-to-end flow is zsystem's to drive — the
engine-side `REMOVE`/`OBLIST?` contract from the repro is now faithful; any residual is in
the ZAP `P*FUNCT`/`DEFINE-LABEL` logic (e.g. a double-`REMOVE` of the same label, which
faithfully returns `#FALSE` the second time, per §15.7.5).
