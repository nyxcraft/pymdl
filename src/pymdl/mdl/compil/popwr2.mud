<DEFINE POPWR2 (X) #DECL ((X) FIX)
	<COND (<==? .X 0> <>)
	      (<==? <CHTYPE <ANDB <- .X> .X> FIX> .X>
	       <REPEAT ((Y 0)) #DECL ((Y) FIX)
		       <COND (<==? .X 1> <RETURN .Y>)>
		       <SET X <CHTYPE <LSH .X -1> FIX>>
		       <SET Y <+ .Y 1>>>)>>
