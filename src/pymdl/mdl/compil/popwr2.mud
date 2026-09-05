;"POPWR2 -- the base-2 logarithm of a power of two, FALSE for anything else.

Not a module and not a reconstruction: the era text below is imported
VERBATIM (byte for byte) from MIM's own compiler source, cargen.mud in
~/muddle mim/development/mim/mimc, which is the only file in any tree that
defines it.  The ncompi tree ships it as a purified RSUBR instead --

	<SETG POPWR2 %<RSUBR '[%<PCODE \"WOFCH\" 39> POPWR2
			       #DECL (\"VALUE\" <OR FIX FALSE> FIX)]>>

-- entry 39 of the same pure-code block whose entry 0 is WOFCH, which is why
popwr2.fbin and wofch.fbin were always listed together.  Every configuration
but the source-only one runs that machine code, not this text.

THE TWO DIVERGE ON ONE INPUT, measured over 30 (0-19, powers of two through
2^34, 255, 1023, -1, -2, -4): for X=0 the era pure code answers 35, where
this source answers #FALSE ().  They are not different algorithms.  The
block's own words at offset 39 are this function line for line -- 1(M) is
the argument's value word, and the relocated address fields are elided --

	39   MOVN  A,1(M)   ; A := -X               <-  <- .X>
	40   AND   A,1(M)   ; A := (-X) AND X       <-  <ANDB ...>
	41   CAME  A,1(M)   ; skip if equal         <-  <==? ... .X>
	42   JRST  ...      ; -> 48                 ->  the #FALSE exit
	43   JFFO  A,...    ; find first one
	...
	48   MOVEI B,0      ;                       \\  #FALSE ()
	49   MOVSI A,21     ;                       /   (21 octal: the type word)

-- so the shared test for `power of two' is the two's-complement identity
in both, and the difference is only what happens to the one value that
identity lets through.  (-0) AND 0 IS 0, so zero passes the test; JFFO's
architectural zero case sets the count to 0 without jumping; and the
routine's answer is 35 minus that count, which is 35.  The same reading
gives every other measured value: X=1 has 35 leading zeros and answers 0,
X=2 answers 1, X=2^34 answers 34.

So MIM's <==? .X 0> first clause is not a different approach, it is a
GUARD ADDED over the older code, excluding exactly the input the identity
admits and the older code answers nonsense for.  Kept as written: this file
is era source and the fbin is era code, five years apart, and neither is
ours to correct.  Nothing in the compiler asks POPWR2 about 0 (cargen
passes a QUOTE-CODE multiplier, bitsgen a mask + 1), so the divergence is
latent here."

<DEFINE POPWR2 (X) #DECL ((X) FIX)
	<COND (<==? .X 0> <>)
	      (<==? <CHTYPE <ANDB <- .X> .X> FIX> .X>
	       <REPEAT ((Y 0)) #DECL ((Y) FIX)
		       <COND (<==? .X 1> <RETURN .Y>)>
		       <SET X <CHTYPE <LSH .X -1> FIX>>
		       <SET Y <+ .Y 1>>>)>>
