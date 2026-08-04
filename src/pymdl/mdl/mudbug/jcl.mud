"JCL stand-in: the era package (mbprog/jcl.nbin, compiled-only: ENTRY JCL?
 READJCL) reads the DDT job command line an ITS program was started with.
 pymdl sessions have no DDT jcl, so JCL? answers as the era one did for a
 plain interactive job: no command line."

<PACKAGE "JCL">
<ENTRY JCL? READJCL>

<DEFINE JCL? () <>>

<DEFINE READJCL () "">

<ENDPACKAGE>
