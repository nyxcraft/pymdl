# 24. Storage management

*Source: The MDL Programming Language, chapter 22, reproduced;
`src/pymdl/subrs/storage.py` (`GC`, `BLOAT`, `BLOAT-STAT`, `GC-MON`,
`FREEZE`, `SUBSTITUTE`, `PURIFY`), `src/pymdl/purify.py` (the pure/page
space chapter 33 actually uses); `tests/test_storage.py`.*

The reason this chapter comes so late in this document is that, except for
special cases, MDL programs have their storage needs handled automatically.
There is usually no need even to consider storage management, except as it
affects efficiency (chapter 27).  This chapter gives some explanation of why this
is so, and covers those special means by which a program can assume control of
storage management.

> **pymdl's own.**  This is the chapter with the widest gap between what the
> manual describes and what actually happens here, and it is worth being
> exact about the gap rather than glossing it.  The era's five address
> spaces, the copying collector, the two stacks, the global vector and the
> `TYPE` vector are a description of a **PDP-10 program's memory**, and
> pymdl's memory is Python's.  There is no address space to divide and no
> collector of pymdl's own to tune.
>
> What pymdl keeps is every **observable** in the chapter: the `SUBR`s all
> exist, take the documented arguments, and answer objects of the documented
> shape -- `BLOAT-STAT` really does fill a 27-element `UVECTOR` of `FIX`es,
> `GC` really does answer a word count, `GC-MON` really does toggle and
> return the previous state.  The numbers describe pymdl's own storage rather
> than a PDP-10's, and a program that merely *reports* them works unchanged
> while a program that *tunes* against them is tuning something else.
>
> Two sections are exceptions, and they are the two that matter most for the
> rest of the book: `SUBSTITUTE` (22.9.1) and `PURIFY` (22.9.2) do exactly
> what they say, because chapter 33's `RSUBR`s and chapter 31's pure-mapping
> library are built on them.  Where the era's collector is genuinely
> reachable is chapter 36, which has a real address space because it is
> running a real machine.

The MDL address space is divided into five parts, which are usually called

1. movable garbage-collected space,
2. immovable space (both garbage-collected and not),
3. user pure/page space,
4. pure-`RSUBR` mapping space, and
5. internal storage.

Internal storage occupies both the highest and lowest addresses in the address
space, and its size never changes as MDL executes.  The other spaces can vary in
size according to the needs of the executing program.  Generally the interpreter
allocates a contiguous set of addresses for each space, and each space gradually
fills up as new objects are created and as disk files are mapped in.  The action
taken when space becomes full varies, as discussed below.

## 22.1. Movable Garbage-collected Storage

Most storage used explicitly by MDL programs is obtained from a pool of free
storage managed by a "garbage collector".  Storage is obtained from this pool by
the `SUBR`s which construct objects.  When a `SUBR` finds that the pool of
available storage is exhausted, it automatically calls the garbage collector.

The garbage collector has two algorithms available to it: the "copying"
algorithm, which is used by default, and the "mark-sweep" algorithm.  Actually,
one often speaks of two separate garbage collectors, the "copying" one and the
"mark-sweep" one, because each is an independent module that is mapped in to the
interpreter's internal storage from disk only during garbage collection.  For
simplicity, this document speaks of "the" garbage collector, which has two
algorithms.

The garbage collector examines the storage pool and **marks** all the objects
there, separating them into two classes: those which cannot possibly be
referenced by a program, and those which can.  The "copying" algorithm then
copies the latter into one compact section of the pool, and the remainder of the
pool is made available for newly constructed objects.  The "mark-sweep"
algorithm, instead, puts all objects in the former class (garbage) into "free
lists", where the object-construction `SUBR`s can find them and re-use their
storage.

If the request for more storage still cannot be satisfied from reclaimed
storage, the garbage collector will attempt to obtain more total storage from the
operating system under which MDL runs.  (Also, if there is a gross superfluity of
storage space, the garbage collector will politely return some storage to the
operating system.)  Only when the total system resources are exhausted will you
finally lose.

Thus, if you just "forget about" an object, that is, lose all possible means of
referencing it, its storage is automatically reclaimed.  "Object" in this context
includes that stack-structured storage space used in `PROCESS`es for functional
application.

That last paragraph is the one sentence of this chapter that is unconditionally
true here, and it is the only one a normal program needs.

### 22.1.1. Stacks and Other Internal Vectors

Control stacks are used in MDL to control the changes in environment caused by
calling and binding.  Each active `PROCESS` has its own control stack.  On this
stack are stored `LVAL`s for `ATOM`s; `PRIMTYPE` `TUPLE`s, which are otherwise
like `VECTOR`s; `PRIMTYPE` `FRAME`s, which are generated by calling Subroutines;
and `ACTIVATION`s, which are generated by calling `FUNCTION`s with named
`ACTIVATION`s, `PROG`, and `REPEAT`.  `TAG` and `LLOC` can make `TAG`s and
`LOCD`s (respectively) that refer to a specific place on a specific control
stack.  (`LEGAL?` returns `T` if and only if the portion of the control stack in
which its argument is found or to which its argument refers is still active, or if
its argument doesn't care about the control stack.  The garbage collector may
change a non-`LEGAL?` object to `TYPE` `ILLEGAL` before reclaiming it.)  As the
word "stack" implies, things can be put on it and removed from it at only one
end, called the top.  It has a maximum size (or depth), and attempting to put too
many things on it will cause overflow.  A stack is stored like a `VECTOR`, and it
must be `GROW`n if and when it overflows.

This paragraph is the one to read if chapters 12, 13, 15 and 22 left you wondering
why `TUPLE`s, `ACTIVATION`s, `TAG`s and `LOCD`s all die the same death.  They are
all the same kind of object -- entries on one stack -- and `LEGAL?` is one
question asked of all four.

A control stack is actually two stacks in one.  One section is used for
"top-level" `LVAL`s -- those `SET` while the `ATOM` is not bound by any active
Function's argument `LIST` or Subroutine's `SPECIAL` binding -- and the other
section is used for everything else.  Either section can overflow, of course.  The
top-level-`LVAL` section is below the other one, so that a top-level `LVAL` will
be found only if the `ATOM` is not currently bound elsewhere, namely in the other
section.

MDL also has an internal stack, used for calling and temporary storage within the
interpreter and compiled programs.  It too is stored like a `VECTOR` and can
overflow.  There are other internal vectors that can overflow: the "global
vector" holds pairs ("slots") of `ATOM`s and corresponding `GVAL`s ("globally
bound" or `GBOUND?` means that the `ATOM` in question is in this vector, whether
or not it currently has a global value), and the "`TYPE` vector" holds `TYPE`
names (predefined and `NEWTYPE`s) and how they are to be treated.

The "global vector" sentence is the definition chapter 17's `GBOUND?` was reaching
for: a slot, not a value, which is why `<GBOUND? X>` can be `T` while `<GASSIGNED?
X>` is `#FALSE ()`.

## 22.2. Immovable Storage

### 22.2.1. Garbage-collected: FREEZE

In very special circumstances, such as debugging `RSUBR`s, you may need to
prevent an object from being moved by the garbage collector.  `FREEZE` takes one
argument, of `PRIMTYPE` `VECTOR`, `UVECTOR`, `STRING`, `BYTES` or `TUPLE`.  It
copies its argument into non-moving garbage-collected space.  `FREEZE` returns the
copy `CHTYPE`d to its `PRIMTYPE`, except in the case of a `TUPLE`, which is
changed to a `VECTOR`.

```mdl
<FREEZE '[1 2 3]>          ⇒ [1 2 3]
<TYPE <FREEZE '[1 2 3]>>   ⇒ VECTOR
<DEFINE FT ("TUPLE" T) <FREEZE .T>>    ⇒ FT
<FT 1 2>                   ⇒ [1 2]
<TYPE <FT 1 2>>            ⇒ VECTOR
```

The `TUPLE` clause is the useful one, and section 9.2.1 is why: `FREEZE` is a
second way to get a `TUPLE` safely out of the Function that made it, alongside
segment-evaluating it into a `VECTOR`.  Here it is the only part of the section
with an effect, since nothing moves in the first place.

### 22.2.2. Non-garbage-collected: STORAGE (the PRIMTYPE)

An object of `PRIMTYPE` `STORAGE` is really a frozen `UVECTOR` whose `UTYPE` is of
`PRIMTYPE` `WORD`, but it is always pointed to by something internal to MDL and
thus is never garbage-collectible.  The use of `FREEZE` is always preferable,
except when for historical reasons a `STORAGE` is necessary.

```mdl
<TYPEPRIM STORAGE>         ⇒ STORAGE
```

`STORAGE` is its own `PRIMTYPE`, which is what chapter 10 meant when it called it
"an archaic kind of `UVECTOR` that is not garbage-collected".

## 22.3. Other Storage

User pure/page space serves two purposes.  First, when a user program maps a file
into memory, the pages occupied are taken from this space.  Second, objects that
have been `PURIFY`ed (section 22.9.2) live here, so that they can be shared
between operating-system processes and need never be examined by the garbage
collector.

Pure-`RSUBR` mapping space is used for compiled programs that live in files and
are mapped into memory when needed (chapter 33).

## 22.4. Garbage Collection: Details

The garbage collector is called when storage is exhausted, and it can also be
called explicitly.  Which algorithm it uses, and how it obtains more storage from
the operating system, are described in the sections above; the mechanism by which
the "copying" algorithm obtains a second copy of the address space -- an inferior
operating-system process whose memory is mapped into MDL's own, then destroyed --
is the kind of detail that makes this chapter a period document.

## 22.5. GC

    <GC min:fix exh?:false-or-any ms-freq:fix>

causes the garbage collector to run and returns the total number of words of
storage reclaimed.  All of its arguments are optional: if they are not supplied, a
call to `GC` simply causes a "copying" garbage collection.

If min is explicitly supplied as an argument, a garbage-collection parameter is
changed permanently before the garbage collector runs.  min is the smallest
number of words of "free" (unclaimed, available for use) movable
garbage-collected storage the garbage collector will be satisfied with having
after it is done.  Initially it is 8192 words.  If the total amount of reclaimed
storage is less than min, the garbage collector will ask the operating system for
enough storage (in 1024 word blocks) to make it up.  N.B.: the system may be
incivil enough not to grant the request; in that case, the garbage collector will
be content with what it has, **unless** that is not enough to satisfy a
**pending** request for storage.  Then it will inform you that it is losing.  A
large min will result in fewer total garbage collections, but they will take
longer since the total quantity of storage to be dealt with will generally be
larger.  Smaller mins result in shorter, more frequent garbage collections.

```mdl
<TYPE <GC>>                ⇒ FIX
```

The answer is a word count, as documented, but its value is not quoted here for
the reason the box at the top gives: it is pymdl's own accounting, and it differs
from run to run.  A program that prints it works; a program that compares it
against a number from 1979 does not.

## 22.6. BLOAT

`BLOAT` is used to cause a temporary expansion of the available storage space with
or without changing the garbage-collection parameters.  `BLOAT` is particularly
useful for avoiding unnecessary garbage collections when loading a large file.  It
will cause (at most) one garbage collection, at the end of which the available
storage will be at least the amount specified in the call to `BLOAT`.  (Unless, of
course, the operating system is cranky and will not provide the storage.  Then you
will get an error.  `<ERRET 1>` from this error will cause the `BLOAT` to return
`1`, which usually just causes you to lose at a later time -- unless the operating
system feels nicer when the storage is absolutely necessary.)

A call to `BLOAT` looks like this:

    <BLOAT fre stk lcl glb typ sto pstk
           min plcl pglb ptyp imp pur dpstk dstk>

where all arguments on the first line above are `FIX`, optional (`0` by default),
and indicate the following:

- fre: number of words of free movable storage desired (for `LIST`s, `VECTOR`s,
  `ATOM`s, etc.)
- stk: number of words of free control-stack space desired (for functional
  applications and binding of `ATOM`s)
- lcl: number of new top-level `LVAL`s for which to leave space (`SET`s of
  `ATOM`s which are not currently bound)
- glb: number of new `GVAL`s for which to leave space (in the global vector)
- typ: number of new `TYPE` definitions for which to leave space (in the `TYPE`
  vector)
- sto: number of words of immovable garbage-collected storage desired
- pstk: number of words of free internal-stack space desired (for `READ`ing large
  `STRING`s, and calling routines within the interpreter and compiled programs)

Arguments on the second line are also `FIX` and optional, but they set
garbage-collection parameters permanently, as follows:

- min: as for `GC`
- plcl: number of slots for `LVAL`s added when the space for top-level `LVAL`s is
  expanded (initially 64)
- pglb: number of slots for `GVAL`s added when the global vector is grown
  (initially 64)
- ptyp: number of slots for `TYPE`s added when the `TYPE` vector is grown
  (initially 32)
- imp: number of words of immovable garbage-collected storage added when it is
  expanded (initially 1024)
- pur: number of words reserved for pure compiled programs, if possible
  (initially 0)
- dpstk: most desirable size for the internal stack, to prevent repeated
  shrinking and `GROW`ing (initially 512)
- dstk: most desirable size for the control stack (initially 4096)

`BLOAT` returns the actual number of words of free movable garbage-collected
storage available when it is done.

```mdl
<BLOAT>                    ⇒ 8192
<BLOAT 10000>              ⇒ 10000
```

`8192` with no arguments is the initial min of section 22.5, answered back; asking
for more gets it.  Fifteen optional arguments in one `SUBR` is a record even for
this manual, and the honest summary is that `BLOAT` here accepts them all and acts
on the first.

## 22.7. BLOAT-STAT

`BLOAT-STAT` can be used with `BLOAT` to "tune" the garbage collector to
particular program requirements.

    <BLOAT-STAT length-27:uvector>

fills the uvector with information about the state of storage of MDL.  The
argument should be a `UVECTOR` of length 27 and `UTYPE` `FIX`.  If `BLOAT-STAT`
does not get an argument, it will provide its own `UVECTOR`.  The information
returned is as follows: the first 8 elements indicate the number of garbage
collections that are attributable to certain causes, and the other 19 give
information about certain areas of storage.  In detail:

1. number of garbage collections caused by exhaustion of movable
   garbage-collected storage
2. ditto by overflow of control stack(s)
3. ditto by overflow of top-level-`LVAL` section of control stack(s)
4. ditto by overflow of global vector
5. ditto by overflow of `TYPE` vector
6. ditto by exhaustion of immovable garbage-collected storage
7. ditto by overflow of internal stack
8. ditto by overflow of both stacks at the same time (rare)
9. number of words of movable storage
10. number of words of movable storage used since last `BLOAT-STAT`
11. maximum number of words of movable storage ever existing
12. number of words of movable storage used since MDL began running
13. maximum size of control stack
14. number of words on control stack in use
15. maximum size of control stack(s) ever reached
16. number of slots for top-level `LVAL`s
17. number of top-level `LVAL`s existing
18. number of slots for `GVAL`s in global vector
19. number of `GVAL`s existing
20. number of slots for `TYPE`s in `TYPE` vector
21. number of `TYPE`s existing
22. number of words of immovable garbage-collected storage
23. number of words of immovable storage unused
24. size of largest unused contiguous immovable-storage block
25. number of words on internal stack
26. number of words on internal stack in use
27. maximum size of internal stack ever reached

```mdl
<TYPE <BLOAT-STAT>>        ⇒ UVECTOR
<LENGTH <BLOAT-STAT>>      ⇒ 27
<UTYPE <BLOAT-STAT>>       ⇒ FIX
<SET V <IUVECTOR 27 0>>
<==? <BLOAT-STAT .V> .V>   ⇒ T
```

The shape is exact, including the "if it does not get an argument it provides its
own" clause and the fact that with an argument it fills **that** `UVECTOR` and
returns it -- not a copy, which the `==?` proves.  Entries 19 and 21, the counts
of existing `GVAL`s and `TYPE`s, are the ones most likely to be useful here; the
garbage-collection tallies in 1-8 are about a collector that is not running.

## 22.8. GC-MON

    <GC-MON pred>

("garbage-collector monitor") determines whether or not the interpreter will
hereafter print information on the terminal when a garbage collection starts and
finishes, according to whether or not its argument is true.  It returns the
previous state.  Calling it with no argument returns the current state.  The
initial state is false.

```mdl
<GC-MON>                   ⇒ #FALSE ()
<GC-MON T>                 ⇒ #FALSE ()
<GC-MON>                   ⇒ T
<GC-MON <>>                ⇒ T
<GC-MON>                   ⇒ #FALSE ()
```

(The manual spells the `SUBR` `GC-MOND` in its call line; it is `GC-MON`, as its
own heading says.)  Each answer is the **previous** state, the same convention as
`DECL-CHECK` and `OVERFLOW`.

When typing is enabled, the "copying" garbage collector prints, when it starts:

    GIN reason subr-that-caused:atom

and, when it finishes:

    GOUT seconds-needed

The "mark-sweep" garbage collector prints `MSGIN` and `MSGOUT` instead of `GIN`
and `GOUT`.

## 22.9. Related Subroutines

Two `SUBR`s, described next, use only part of the garbage-collector algorithm, in
order to find all pointers to an object.  `GC-DUMP` and `GC-READ`, as their names
imply, also use part in order to translate between MDL objects and binary
representation thereof.

### 22.9.1. SUBSTITUTE

    <SUBSTITUTE new:any old:any>

returns old, after causing a miniature garbage collection to occur, during which
**all** references to old are changed so as to refer to new.  Neither argument can
be of `PRIMTYPE` `STRING` or `BYTES` or `LOCD` or live on the control stack,
unless both are of the same `PRIMTYPE`.  One `TYPE` name cannot be substituted for
another.  One of the few legitimate uses for it is to substitute the "right"
`ATOM` for the "wrong" one, after `OBLIST`s have been in the wrong state.  This is
more or less the way `ATOM`s are impurified.  It is also useful for unlinking
`RSUBR`s.  `SUBSTITUTE` returns old as a favor: unless you hang onto old at that
point, it will be garbage-collected.

```mdl
<SET OLD '(1 2)>           ⇒ (1 2)
<SET NEW '(9 9)>           ⇒ (9 9)
<SET HOLDER (.OLD)>        ⇒ ((1 2))
<SUBSTITUTE .NEW .OLD>     ⇒ (1 2)
.HOLDER                    ⇒ ((9 9))
<==? <1 .HOLDER> .NEW>     ⇒ T
```

"**All** references" means all of them: `HOLDER` never mentioned `NEW` and was
never written to, and it now holds `NEW` itself -- `==?`, not merely equal.  This
is the most violent `SUBR` in MDL and the only one that reaches inside objects a
program never named.

> **pymdl's own.**  `SUBSTITUTE` is reproduced fully, and it has to be,
> because "useful for unlinking `RSUBR`s" is chapter 33's routine business: a
> linked compiled routine has cached the object it calls, and `SUBSTITUTE` is
> how the cache is undone.  Chapter 7's box noted that a linked call is the
> one place `SETG`ing over a built-in does not reach; this is the tool that
> reaches it.

### 22.9.2. PURIFY

    <PURIFY any-1 ... any-N>

returns its last argument, after causing a miniature garbage collection that
results in all the arguments becoming pure and sharable, and ignored afterward by
the garbage collector.  No argument can live on the control stack or be of
`PRIMTYPE` `PROCESS` or `LOCD` or `ASOC`.  Sharing between operating-system
processes actually occurs after a `SAVE`, if and when the `SAVE` file is
`RESTORE`d.

```mdl
<SET P '(1 2)>             ⇒ (1 2)
<PURE? .P>                 ⇒ #FALSE ()
<PURIFY .P>                ⇒ (1 2)
<PURE? .P>                 ⇒ T
```

`PURE?` is not in this chapter but belongs beside `PURIFY`: it answers whether an
object has been purified, and the pair is how a program can tell.

> **pymdl's own.**  `PURIFY` is the other section that is fully real here,
> and it is the foundation of chapter 31's pure-mapping library: purified
> objects go into a page space that a `SAVE` can write and a later session can
> map back, which is what makes an era `.SAV` file meaningful at all.
> Chapter 5's warning against modifying a `QUOTE`d object is this section
> arriving -- "the compiler will one day put it in read-only (pure) storage"
> -- and chapter 33 is the day.
