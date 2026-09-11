;"Chapter 29's example group: two FUNCTIONs and a global, for GROUP-LOAD,
GROUP-DUMP, DFL, CRITIC and the editor to work on."

<SETG LIMIT 10>

<DEFINE FACT (N)
	#DECL ((N) FIX)
	<COND (<L? .N 2> 1)
	      (ELSE <* .N <FACT <- .N 1>>>)>>

<DEFINE FACTS ("OPTIONAL" (TOP ,LIMIT) "AUX" (L ()))
	#DECL ((TOP) FIX (L) LIST)
	<REPEAT ((I .TOP))
		<COND (<0? .I> <RETURN .L>)>
		<SET L (<FACT .I> !.L)>
		<SET I <- .I 1>>>>
