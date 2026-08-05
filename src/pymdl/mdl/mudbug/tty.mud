"Stand-in for the era TTY package (MPROG;TTY UDL027, MDL assembler over
 ITS .CALLs: IOT / TTYGET / TTYSET / CNSGET / CNSSET / RCPOS / SCML).
 The entries and signatures follow the original's DECLAREs; the bodies
 answer as a glass console with no ITS beneath: mode words read back as
 zeros, setters succeed, RCPOS reports the channel's own idea of its
 position, and SCML (set the scroll region bottom) records its argument
 on the channel and returns it.  pymdl's real console handling lives in
 the interpreter (TTYECHO, image mode); these exist so era packages that
 <USE \"TTY\"> -- MEND among them -- load and run."

<PACKAGE "TTY">

<ENTRY TTY-GET TTY-SET CNS-GET CNS-SET TTY-ON TTY-OFF IOT RCPOS SCML>

<DEFINE IOT ("OPTIONAL" (CH <>) "AUX" (INCHAN ,INCHAN))
	#DECL ((VALUE) CHARACTER (CH) <OR FALSE <PRIMTYPE WORD>>)
	<READCHR>>

<DEFINE TTY-SET (UV "OPTIONAL" (CH .OUTCHAN) (INCHAN ,INCHAN) (OUTCHAN ,OUTCHAN))
	#DECL ((UV) <PRIMTYPE UVECTOR> (CH) <OR CHANNEL FIX>)
	.UV>

<DEFINE TTY-GET ("OPTIONAL" (UV <>) (CH 0))
	#DECL ((UV) <OR FALSE <PRIMTYPE UVECTOR>> (CH) <OR CHANNEL FIX>)
	<COND (.UV .UV) (<IUVECTOR 3 0>)>>

<DEFINE CNS-GET ("OPTIONAL" (UV <>) (CH .OUTCHAN) (OUTCHAN ,OUTCHAN))
	#DECL ((UV) <OR FALSE <PRIMTYPE UVECTOR>> (CH) CHANNEL)
	<COND (.UV .UV) (<IUVECTOR 5 0>)>>

<DEFINE CNS-SET (UV "OPTIONAL" (CH .OUTCHAN) (OUTCHAN ,OUTCHAN))
	#DECL ((UV) <PRIMTYPE UVECTOR> (CH) CHANNEL)
	.UV>

<DEFINE TTY-OFF ("OPTIONAL" (CH .OUTCHAN) (OUTCHAN ,OUTCHAN))
	#DECL ((CH) CHANNEL)
	.CH>

<DEFINE TTY-ON ("OPTIONAL" (CH .OUTCHAN) (OUTCHAN ,OUTCHAN))
	#DECL ((CH) CHANNEL)
	.CH>

<DEFINE RCPOS ("OPTIONAL" (UV <>) (CH .OUTCHAN) (OUTCHAN ,OUTCHAN))
	#DECL ((UV) <OR FALSE <PRIMTYPE UVECTOR>> (CH) CHANNEL)
	<COND (<NOT .UV> <SET UV <IUVECTOR 4 0>>)>
	<PUT .UV 4 <14 .CH>>	;"main horizontal: the channel's column"
	<PUT .UV 2 <14 .CH>>	;"echo horizontal likewise"
	.UV>

<DEFINE SCML (N CH)
	#DECL ((VALUE N) FIX (CH) CHANNEL)
	.N>

<ENDPACKAGE>
