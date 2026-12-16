# `"CALL"` function parameter binds the ACTIVATION instead of the invoking FORM

- **Date:** 2026-06-30
- **Reporter:** zsystem ZILCH bring-up (compiling real ZIL on pymdl)
- **Component:** `pymdl` function application -- `eval.py` arg-list marker handling (~line 312).
- **Severity:** medium-high -- a function that inspects/rewrites its own call form gets an
  ATOM (activation) instead of the FORM, so any such code misbehaves. Blocks ZILCH's
  `SYNONYM`/`SYNTAX` handling (the second file of a real game).

## Summary

In an MDL function's arg list, the `"CALL"` marker binds the following parameter to **the
FORM that invoked the function** (unevaluated) -- so the function can examine or modify how
it was called. This is distinct from `"BIND"`/`"NAME"`/`"ACT"`, which bind the *activation*.
pymdl treats `"CALL"` identically to `"BIND"`/`"NAME"` and binds the parameter to the
activation, so the function receives an ATOM (the activation) where it expects a FORM.

## Minimal reproduction

```python
import pymdl
i = pymdl.new_interpreter(); ev = lambda s: pymdl.evaluate_str(s, i)
ev('<DEFINE F ("CALL" C) <TYPE .C>>')
ev('<F A B>')          # => ATOM   -- pymdl binds C to the ACTIVATION
                       # want: FORM -- C should be the calling form  <F A B>
```

`<TYPE .C>` should be `FORM`, and `.C` should be the form `<F A B>` (so `<1 .C>` is the atom
`F`, `<PUT .C 1 G>` rewrites the head to `G`, etc.). Today `.C` is the activation.

## Where

`src/pymdl/eval.py` (~line 312), in the parameter binder:

```python
if m in ("CALL", "BIND", "NAME"):
    # next param names the activation
    if i < len(params) and isinstance(params[i], T.Atom):
        push(params[i].name, _act_obj(act)); i += 1
    mode = "required"
```

`"CALL"` must be split out: its parameter should be bound to the **invoking FORM** (the form
currently being applied -- the `apply`/`_apply_form` path already has it as `items`, i.e.
`<head arg...>`), not to `_act_obj(act)`. `"BIND"`/`"NAME"` keep the activation binding.

(Per the MDL manual's FUNCTION arg-list keywords: `"CALL"` = the calling FORM; `"BIND"` /
`"ACT"` / `"NAME"` = the activation.)

## How it was hit (context)

ZILCH defines `SYNONYM` (zilch.mud.188:316) to rewrite its own call into an `OSYNONYM` call
and stash it for later evaluation:

```
<GDECL (SYNLIST) <LIST [REST FORM]>>
<DEFINE SYNONYM ("CALL" FOO)
	<SETG SYNLIST (<PUT .FOO 1 OSYNONYM> !,SYNLIST)>>   ; rewrite <SYNONYM ...> -> <OSYNONYM ...>
```

`FOO` is meant to be the call FORM `<SYNONYM w1 w2 ...>`; `<PUT .FOO 1 OSYNONYM>` swaps the
head and returns the FORM, which is consed onto `SYNLIST` (declared `<LIST [REST FORM]>`) and
later `<EVAL>`ed. With `"CALL"` binding the activation instead, `FOO` is an ATOM, the consed
element isn't a FORM, and the `<SETG SYNLIST ...>` fails its decl:

```
DECL violation: SETG SYNLIST is a LIST
```

This is the wall right after the peephole fix: ZILCH now compiles GMACROS' routines and
reaches the `GSYNTAX` file, where the first `<SYNONYM ...>` trips this. Repro harness:
`zsystem/samples/compile_zork1.py`.

## Status

With the peephole `==?`/CHTYPE fix, branchy routines compile; this is the next blocker for a
real game. Fixing `"CALL"` to bind the invoking FORM should let SYNTAX/SYNONYM processing
proceed.
