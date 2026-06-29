# The MDL Programming Environment

P. David Lebling — MIT Laboratory for Computer Science — May 1980

> OCR text layer (tesseract 5.3.4) of `MDL_Programming_Environment.pdf` (142 pp,
> scanned). Machine-transcribed — expect OCR artifacts; the PDF is authoritative.
> Page markers below correspond to the scanned page images.


---

<!-- page 1 -->

The MDL Programming Environment
P. David Lebling
May, 1980
Laboratory for Computer Science
Massachusetts Institute of Technology
Cambridge, Massachusetts 02139
sis aaa aaa cama amma amma

---

<!-- page 2 -->

i . The MIDI. Programming Environment
Table of Contents

1. Overview of the MDL Programming Environment 7
2. The Package System 9
2.1. ‘The Theory of Lexical Blocking in MDL 9
2.2. Package System Overview 10
2.2.1. Sample PACKAGE Il

2.3. PACKAGE ll
2.3.1. ENTRY 12
2.3.2. USE 13
2.3.3. USE-DATUM 13
2.3.4, DROP and L.-UNUSE 13
2.3.5. ENDPACKAGE 13
2.3.6. PACKAGE Restrictions 14
23.7. ENTRY Name Conflicts 14

3. Program Writing and Debugging Aids 15
3.1, Pretty-Printing 15
3.1.1, PPRINT Control Switches 16
3.1.2. lower-level Pretty Printing 17
3.1.3. Ampersand Printing 18
3.1.4. Examining the Stack 18

3.2. The MIDI. Editor 19
3.2.1. ‘The Edit “LISTEN Loop" 20
3.2.1.1. ‘The Reader 20

4.2.1.2. ‘The Ampersand Printer 21

3.2.2. Edit Commands 21
3.2.2.1. General 71

3.2.2.2. General Commands 22

3.2.2.3. Movement Commands 23

3.2.2.4, Printing Commands 24

3.2.2.5. Editing Commands 25

5.2.2.6. Macro Facility 27

3.2.2.7. Cursors 28

3.2.2.8. Breakpoints 29

3.2.2.9. Edit Monitors 30

3.2.2.10. User-defined lidit Commands 31

3.2.3. Examples 31
3.2.3.1. Simple Editing 3]

3.2.3.2. X and G Commands 32

3.2.3.3. Unconditional breakpoints 33

3.2.3.4. Conditional Breakpoints 34

3.2.4. Lidit Command Summary 36

3.3. Debugging and the Interpreter 3]

Table of Contents

---

<!-- page 3 -->

ii The MDL Programming Environment
3.4. Loading and Dumping 39
3.5. ‘The One-step Debugger 4]

3.5.1. MDI. Debugger Command Summary 43
3.5.2. MDI. Debugger Special Features 43
3.6, Execution Tracing a4
3.6.1. Using TRACE 44
3.6.2. Understanding TRACE 45
3.7. Monitors 46
3.7.1. Monitor Internals 46
3.7.2. Creating MONITORs 4]
3.7.3. Monitor Events 43
4.7.4, Killing Monitors 49
3.7.5. Other Monitor Routines 49
3.7.6. What You Can't Ido with Monitors 49
3.8. FINDATOM 50
3.9. “PINFO" 52
3.10. Debugging in a Run-time Environment 52
3.10.1. IFILL 52
3.10.2. RDFL 53
3.10.3. UN-DEL 53
3.10.4. UNLINK 54
3.11. CRITIC 35
3.11.1. Global problems with the Group 56
3.11.2. Paramever list problems 57
3.11.3, Unused ATOMs 58
3.11.4. Function calling errors 59
3.11.5. SPECIAL/UNSPECIAL problems 39
3.11.6. IECLing problems 59
3.11.7. Miscellaneous 61
3.12. Program Environments 61
4. The Library System 63
4.1. Program Libraries 63
4.1.1, Library Searching 64
4.1.2. Dynamic Loading 65
4.1.3. USE-DEFER 66
4.1.4. USE-TOTAL 66
4.1.5. Translations 66
4.1.6. The Library Data File 67
4.1.7. Run-time Switches 68
4.1.8. Library Utility Functions 69
4.1.9, Internal Library Functions 70
4.1.10. Library Maintenance TL
4.2. ‘The Pure-mapping Library 72
42.1. The Demon 73
Table of Contents

---

<!-- page 4 -->

lil ‘The MIDL Programming Environment
4.2.2. User Programs 74
47.2.1. Listing Functions 74
4.2.2.2. Find Functions 75
4.2.2.3. Other Functions 75
43.3. Using DBMAIN 76
4.2.4. Garbage Collection 16
4.7.5. Internal Structure TT
5. The Compiler 79
5.1. Interfacing to the Compiler 79
§.1.1. Compiler Functions 79
5.1.2. Compiler Switches 80
5.2. COMBAT 83
5.2.1. User interface 83
5.2.1.1. Symbolic input 84 |
§.2.1.2. File names 84
5.2.1.3. Text 85
5.2.2. Combat Questions 85
§.2.3. Requesting Compilations 87
5.2.4. ‘How to Run’ Options 90
5.2.5. User lailoring 90
5.2.5.1. Tailor files 91
5.2.5.2. Create type 91
5.2.5.3. Print type 92
§.2.5.4. Delete type 92
5.2.5.5. Alter type 972
5.2.5.6. Load tailor, Replace tailor 92
5.2.5.7. Xerox tailor 92
5.3. The Compiler (Internals) 92
§.3.1. How it Works 93
§.3.1.1. COMPILE and COMPILE-GROUP 930
§.3.2. Modeling Pass 94
5.3.3. Analysis Pass 95
5.3.4. ‘The Type Analysis Model 96
§.3.5. Life-and-Death Analysis 97
5.3.6. The Variable Allocation Pass 97
5.3.7. The Code Generation Pass 98
6. Making It Run Faster 103
6.1. GLUE 103
6.1.1. How to Glue 103
6.1.2. GI.UE as a Program 104
6.2. Glue Bits 105
6.3. POUMP 105
6.4. SUBRFY 106
Table of Contents
| CCCCCsiéé......#se._.dwrersssSsSsSsSsSsSsSSSsSy"yyyy___rQQQcqqcqqqga

---

<!-- page 5 -->

IV | The MDL Programming Environment
6.5. Purification 107
6.5.1. Purifying RSUBRs 108
6.5.2. Purifying an Environment 109
6.3.3. Purification Summary 110
6.6. TEMPLATEs 110
6.6.1. Use of TEMPLATES lll
6.6.2. Assembly of TEMPLATES 113
7. The Assembler 115
7.1. The Assembler 115
‘LA. General Organization 115
7.1.2. The Assembler as a Program 116
7.1.3. Format of Assembler’s Source 116
7.4. Instriction Assembly 116
TLS. Initial Symbols 117
7.1.6. Macro Writing I?
FLT. Pseudo Operations 118
7.1.8. The Type RSUBR 120
7.1.9. Writing Gluable RSUBRs 121
7,2, Debugging Binary Code 121
7.3. Unassembling Binary Code 122
8. Informational Aids 125
8.1. File Comparison and Checking with MUDCOM 125
8.2. The MIDI. Listing Program MAT 126
8.2.1. MAT Switches 127
$.2.2. Subtitles 128
8.2.3. MAT Definition 128
8.24. MAT Record Files 131
8.3. The MDL-IPC Device Interface MUDINO 131
index 135
Table of Contents

---

<!-- page 6 -->

The MIDI. Programming Environment * l

The MDI. language is described in “The Mpt. Programming |_anguage’ [3], but in addition w the language
itself, there is a rich and varied collection of software written in the language which facilitates the writing of
programs and systems of programs in Mp1. ‘The information describing this programming environment has
been contained in various documents, some out of print or out of date, and in supplemental disk files
describing changes and additions. Some of the packages of functions used to deal with MDI. code have never
been formally documented. This manual brings together some of that scattered documentation.

The document's purpose is to flesh out the description of the language contained in “Ihe MDL
Programming language.” giving a fuller description of the program writing and debugging aids available to
MDL. users, to describe the methods for producing code usable by others, to describe the Mi. compiler and
the many other techniques for producing and speeding up MDI. object code,

‘The imagined reader of this document is someone who has read “Nhe MDI. Programming |.anguage,” and
now propuses to write programs in MDL, possibly even very large programs. MD packages that he would
find useful in the process of doing so are documented here: editors, debuggers, etc. Packages that he might
wish to use within his program are not included: data-management systems, command interpreters, etc.

This document is of necessity highly self-referent, as many of the components of the MDI. programming
environment refer to cach other and adhere to the same conventions. Additionally, this document assumes
that the reader is familiar with the language itself (at least to some degree).and with the I'S, TENEX, or
‘TOPS-20 operating systems.

|
INTRODUCTION

---

<!-- page 7 -->

The MID! Programming Environment
2
|
j
|
i
ACK NOWLEDGMENTS

---

<!-- page 8 -->

The MDI. Programming Environment 3

‘The programs described in this document are the products of many man-years of effort by many people.
Must have been “touched” by several programmers, added to and improved over the years.

Some of the peuple responsible for the programs mentioned in this document are: Chris Reeve (Mp1, the
compiler, GLUE): Brian Berkowitz (MDL, the compiler, TEMPLATE, SUBRFY): Bruce Danicls (Mii, the
compiler. PACKAGE. PPRINT. DEBUGR. ASSEM): ‘Tim Anderson (PACKAGE, the Library. FINDATOM, DF L.
COMBAT, MUDINO): Neal Ryan (EDIT, POUMP, the IPC interface); Mare Flank (MAT. MUDCOM, MONTTR,
ComBAT. EDIT. CURSOR): David L.cbling (CRITIC. EDIT): Michael Broos (the Library); Roger Banks
(TRACE): Greg Pfister (PPRINT); Jocl Beres (EDIT).

(Must of the documentation subsumed in this manual is from published and unpublished memos of the
Programming Vechnology Division of the M.LT. Laboratory for Computer Science, As a general rule,
updates and revisions to this and other 1D documents concerning MDL. are available online in the directory
"MUDMAN” at MI'I-19MS).

ACKNOWLEDGMENTS

---

<!-- page 9 -->

The M191. Programming Environment 4
NOTATION

---

<!-- page 10 -->

‘The MIDI. Programming Environment 3

Anything which is written in the MDI language or which is typed on a computer console appears herein in
a typewriter font, as in PPRINT. A metasyntactic variuble -- something to be replaced in actwal use by
something else -+ appears as c/iannel. in an italic font. Where a meta-syntactic variable is being used to denote
a required argument to some function, it uppears as before, but underlined, as channel.

In the argument templates of Mil. functions, the individual arguments are often given in the form
argument: type, where argument is a descriptive name for the argument, and spe is its MDL type (or range of
types). In-such cases, the ‘type’ deaalean indicates an arguinent that ts only cxamined for truth or falsity, and
not for any of its other qualities. Such arguments in Mbl_are often declared *<OR ATOM FALSE>’.

Finally, file names are given as though for the I'S operating system:

device: sname:fiml fama
‘The analogous specification for TENEX or TOPS-20 would be
device: <sname> frmil ,fnm2 /
Note that in the TENEX/TOPS-20 version of M1, the faum2 (which may include the generation number,
protection and acec-an fields) is by default "MUD" as opposed to ">" for the [1S version.
NOTATION

---

<!-- page 11 -->

a the M1. Programming Environment
}
L.0

---

<!-- page 12 -->

The MDL. Programming Environment ~ q
1. Overview of the MDL Programming
Environment
‘The parts of the MDI. programming environment described in this document are primarily those dealing
with the writing, debugging, sharing, and maintenance of code and programs written in Mil. Most of the
packages described herein are written in MDI themselves: some are assembly language programs uscful to
MDI. programmers,
The document is divided into chapters dealing with the major issues facing the novice (or even the
experienced) MDI. programmer.
— “he Package System’ introduces the standard mechanism for lexical blocking and therefore,
sharing of Mit. code. Understanding its use is fundamental to writing MDI. programs.
— "Program Writing and Debugging Aids’ is the largest chapter. It covers mechanisms for loading,
dumping, editing. and debugging Mit. code, whether interpreted or compiled. in a development
ora production environment
= “The Library System’ discusses the usage of librarics of MDI. programs.
— “The Compiler’ includes the specifics of interaction with the MDL compiler, as well as an overview
of the theory behind its operation,
— ‘Making It Run Faster’ covers the various methods for speeding up ‘production’ MDL code by
removing mediated calls and compacting data structures.
— ‘The Assembler’ documents the MDL assembler and some methods of debugging binary code.
— ‘Informational Aids’ discusses a few programs, most written in assembly language rather than
Mb, which are useful tu the MDI. programmer.
1.0

---

<!-- page 13 -->

3 The MID. Programming Environment
20

---

<!-- page 14 -->

‘The MID. Programming Environment 9
2. The Package System

The portion of the MDL. environment which-provides a uniform facility for lexical blocking is known as the
Package System. In one sense it is the most basic part of the environment, since it enables many programmers
lo use cach other's code without identifier conflicts.

In addition, the Package System is interfaced to a library facility (sce section 4) by which MDI. code may
be stored and later loaded as needed.

The Package System is so basic to use of the MDI. environment that (with a few cxceptions) every
subsystem or family of M11. functions described in this document is a ‘package .

2.1. The Theory of Lexical Blocking in MDL

Lexical blocking is implemented in MDL by means of OBLISTs and LISTs of OBLISTs. Changes of
lexical context are performed using the SUBRs BLOCK and ENDBLOCK. The Package System provides a
high-level interface to these low-level constructs.

The primary gual of a lexical blocking scheme is the prevention of identifier conflicts. Specifically, when
your program references the variable X, it should be your X% und not that of some other program. Atthe same
lime, it should not be necessary for a programmer to search every program previously written to verify that an
identifier he wishes to use is not already ‘taken’.

It should be clear that the simplest sulution, a single OBLIST, will not satisfy cither of these goals. With
only one OBLIST there would necessarily be identifier conflicts. necessitating exhaustive searching for unique
identifiers.

Obviously, programmers could put their program’s identifiers on an OBLIST unique to that program.
Unfortunately, such a solution addresses only half the problem. What happens when some other programmer
wishes to use some of this code? He could insert the unique OBLIST for that program int the OBLIST path
for his program: but the moment that is done he gets all the identifiers for that program, including local
variables, internal data structures, and so on.

Consequently, we move to a situation where cach program uses two OBLISTs: onc for the identifiers that
are local to the program, and one for the identifiers that are to be used by other programs. In the Package
System, these are known as the ‘internal’ OBLIST and the ‘entry’ OBLIST.

Most of the identifiers in a program are local to it, and want w be placed on the internal OBLIST. !'

2.0

---

<!-- page 15 -->

10 ‘The MOO. Programming environment
Therefore, in terms of an argument to the BLOCK SUBR, when a program is being luaded into MDI, the
OBLIST path wants to be:
( internal-oblist
emny-oblist
<ROOT> )

With this OBLIST path, most ATOMs (identifiers) will be on the internal OBLIST (as READ puts unknown
identifiers on ¢1 .OBLIST>), but the ATOMs for the entrics and the ATOMs for the usual SUBRs will be
available,

The only issue yet to be addressed is that of using an entry of a different program in your program, This is
accomplished by adding the entry OBLISTs of any such programs to the path afler ROOT:

( fternal-oblist
entn-oblist
<ROOT>
ather-programrentry-oblist
yet-another progranr-cniry-oblist
1. )

As only the entry OBLIST, and not the internal OBLIST, of the program being used is added to the path,
the chance of identifier conflict is lessened.

All that remuins ts to introduce the functions by which these various operations are performed.

2.2. Package System Overview

The functions which make up the Package System are:

— PACKAGE. This indicates the start of a package of functions.

— ENDPACKAGE. This indicates the end of the package of functions.

— ENTRY. This indicates an ATOM which is to be made available outside the definition of this

package of functions. All other ATOMs will not be directly available outside the package.

— USE. This indicates a reference by name to another package of functions,

— USE-DATUM. This indicates a reference by name to a data set

— DROP and L-UNUSE. ‘These undo the effects of USE and USE-DATUM,

These functions are themselves part of a package named "PKG". which is preloaded into MDL.

The Theory of Lexical Blocking in MDL at

---

<!-- page 16 -->

(he MDL. Programming Environment 1]
2.2.1. Sample PACKAGE
A sumple Mi. PACKAGE is given with comments in order to demonstrate the usage of these functions.
<PACKAGE "HOUR-STRING">
"PACKAGE begins the package called HOUR-STRING."
CENTRY TIME-STRING?
;"The atom TIME-STRING is an entry to this package;
it may be referenced by other packages by
USEing HOUR-STRING.*
<USE "DATIME”>
"Indicate that the package DATIME is
used within the current package.”
<DEFINE TIME-STRING ()
<STRING <UNPARSE <HOURS>> " o'clock">>
;"Define this little function which returns a string
telling the last hour in a strange format."
CDEFINE HOURS () <1 <RTIME>>>
:"Define an internal function which is available
only within the HOUR-STRING package, since its
name 1s not in any ENTRY statement.
Note that this function refers to RTIME,
which is an ENTRY in the DATIME package."
<ENDPACKAGE> |
i"The end of this little demonstration package."
2.3. PACKAGE

This function delimits the beginning of a package of functions. It takes one required argument, a STRING,
which is the name of the package. This STRING uniquely identifies the package within a library of packages
(sce section 4).

In a PACKAGE those ATOMs which are specified as entries live in a separate OBLIST of their own, called
the entry OBLIST. The ATOM naming this OBLIST is on the PACKAGE OBLIST and has the sume name as
the PACKAGE itself. Thus. an cntry.*X’ of a PACKAGE ‘Y° would have as its ‘full-trailer’ name:
X!-Y¥!-PACKAGE!- .

PACKAGE blocks (sets up) the current OBLIST path so that the ATOMs which are internal to the PACKAGE

22 Package System Overview

---

<!-- page 17 -->

iP lhe MDL. Progranuning [nvironment |
|
fall into an OBLIST which is not otherwise used. The ATOM naming this OBLIST is on the entry OBLIST of
the PACKAGE, and is by default given a name created by putting the character ‘I’ at the beginning of the
PACKAGE’s name. An internal ATOM °Z’ in the PACKAGE ‘Y’ previously mentioned would have as its
‘full-trailer’ name: Z!-TY¥!-Y1-PACKAGE!- .
PACKAGE also keeps track of the fact that the particular PACKAGE named hus been defined in this MDL |
process, by putting its name on the PACKAGE OBLIST.
“PACKAGE wame:string
manne: String |
Sizecfix  .
isizesfix> |
PACKAGE tikes three optional irguments in addition to the required one (the optional ureuments are
ignored if wane is already a PACKAGE):
mame ts the name of the internal OBLIST of the PACKAGE; by default it is the name of the PACKAGE with |
the letter I’ prefixed.
sizé is the number of buckets in the entry ublist: by default 19,
isize is the number uf buckets in the internal oblist; by default 23.
In addition to PACKAGE, there exists the obsolete function RPACKAGE, documented here only because
soine pragrams still use it. "The difference between them is that the entry OBLIST four an RPACKAGE is the
ROOT OBLIST. The implication of Inserting an entry into the ROOT is that this requires that the name of the
entry be unique over all PACKAGES. because the entry is, in effect, being promoted to the status of a SUBR. It
is (in rare cases) useful to do this, but the correct way is with the function RENTRY (see section 2.3.1).
2.3.1. ENTRY
The ENTRY function applied to one or more ATOMs declares that these ATOMs are w be put into the
OBLIST reserved for entries in this particular PACKAGE. Only ATOMs declared in this way will be accessible
(in the normal course of events) to functions ouside this PACKAGE.
It is possible to place some entries uf a PACKAGE on the ROOT OBLIST using the function RENTRY. It is
recommended that instead of using RPACKAGE in those rare cases where entries must go on the ROOT,
RENTRY be used instead.
All ENTRY statements should appear immediately after the PACKAGE or RPACKAGE statement. Note:
never pul a USE statement before the ENTRY statements; if you do, you may get the ERROR message
PACKAGE 23

---

<!-- page 18 -->

The MIDI. Programming Environment 3
ALREADY-USED-ELSEWHERE, meaning that the name of an entry is conflicting with an ENTRY in one of the
PACKAGES you USEd, ENTRY will also give an ERROR if it is used outside the body uf a PACKAGE.

2.3.2. USE

‘This function takes as arguments one or more STRINGS which are the names (as given to PACKAGE) of
other PACKAGEs, EXTERNAL is asynonym of USE. USE causes the entry OBLISTs of the PACKAGEs named
to be spliced into the current OBLIST path. ‘Thus, references w entries of those PACKAGEs may be made
afier the USE, until the next ENDPACKAGE (or the next DROP or L-UNUSE if USE is being invoked outside a
PACKAGE to load a file),

USE is consequently the mechanism for sharing code. If the PACKAGE being used is already loaded, its
entries are made available; if not. the PACKAGE is loaded first (sce section 4.1 for details on how this is
accomplished).

2.3.3. USE-DATUM

USE-DATUM requires onc STRING argument, the name of a data set. If the data set ts not loaded,
USE-DATUM loads it and creates an ATOM of the same name, on the USE-DATUM OBLIST, whose GVAL is the
data set. USE-DATUM always EVALS to the data set named, regardiess of whether it had to be loaded or not.
2.3.4. DROP and L-UNUSE

‘These functions take the same arguments as USE and USE-DATUM and undo their effects.

DROP simply splices the named PACKAGEs out of the current OBLIST path. A USE of a DROPped
PACKAGE will not reload the PACKAGE but simply splice it back into the OBLIST path.

L-UNUSE splices the PACKAGE out and removes its name from the PACKAGE OBLIST, which will cause
the entire PACKAGE to be reloaded if it is USEd again. L-UNUSE of a data set will remove its ATOM from the
USE-DATUM OBLIST.

2.3.5. ENDPACKAGE

‘he ENDPACKAGE function of no arguments terminates the definition of the current PACKAGE and
undoes the lexical blocking done by the PACKAGE function, ‘he ENDPACKAGE statement should be the last
one in the file.

2 PACKAGE

---

<!-- page 19 -->

l4 The MDL. Programming Environment
2.3.6. PACKAGE Restrictions
There are some restrictions on what the user may do inside a PACKAGE. ‘These are enforced by the Library
System when the user attempts to submit a PACKAGE toa library.
\ PACKAGE should not FLOAD or LOAD any file to obtain parts of itself. All such environment setup
should be done with USE and USE-DATUM.
A PACKAGE may not reference any ATOM whose OBLIST path goes through the INITIAL OBLIST. All
ofa PACKAGE’s non-entry ATOMS should fall naturally into the PACKAGE’s internal OBLIST.
As mentioned before, the RENTRYs of a PACKAGE have the sanie OBLIST status as SUBRs. ic.. they must
be unique among both all SUBRs and all PACKAGE entries,
2.3.7. ENTRY Name Conflicts
It is possible to have two or more PACKAGEs (not RPACKAGEs) which have entries (not RENTRYs) with the
sme PNAME, Ifthe user needs boli PACKAGEs at the same time, he may USE them both and refer to the
ambiguous entries by their ‘full trailer’ names, All of the non-ambiguous entries in both PACKAGES may still
be referenced by PNAMF only.
PACKAGE 2.3

---

<!-- page 20 -->

lhe MIL. Programming Environment 15
3. Program Writing and Debugging Aids

This chapter concentrates on editing and dchugging aids for MD1. programming. The basis for editing and
debugging in MDL. is twofold: First, MDL is an interpreter, which permits interactive testing and debugging
wf sofiware, Secondly, MDI programs (even compiled MDI. programs) are structures and therefore may be
manipulated by other MDI. programs.

Packages useful in editing and debugging range from EDIT and PPRINT, which are preloaded, and which
form the core of most editing or debugging systems, to more sophisticated aids such as DEBUGR and TRACE,
which are more powerful, and useful for more complicated debugging.

It should be noted that, in addition to the editors discussed below, RMODE [5] and E:MAcs [2], TECO based
text editors, understand much of the syntax and many of the conventions of MDL. programs.

3.1. Pretty-Printing

The purpose of pretty printing is to clarify the structure of MD. objects by printing them in a more
human-readuble format than that provided by the SUBRs PRINT, PRIN1, ctc. Objects are pretty-printed
through the judicious insertion of spaces, tabs, and new-lines between tokens. Pretty-printed objects are
reidable by the MDI. Reader. Pretty printing is an aid to understanding and debugging Mp. FUNCT IONs or
other objects. You will probably find pretty printing to be extremely helpful, especially if you are working
without a listing or with an old listing. In fact, pretty-printing is one way to make a new pretty listing after
editing. PPRINT is pre-loaded in most initial MDs. The name of the package containing PPRINT is "PP".

<PPRINT any channel>
pretty-prints any on channel. The second argument is optional, by default .OUTCHAN . If ay is an ATOM,
PPRINT will cnclose it in an application of DEFINE, DEFMAC, SETG, or SET, as seems appropriate.
COMMENTs found inside any are right-justified. PPRINT cannot outpul an RSUBR without F IXUPs (that is,
ane that was READ in while KEEP-FIXUPS (see section 3.4) had nou LVAL or had w FALSE LVAL); it will
give the ERROR message CAN-NOT-BE-DUMPED. PPRINT returns ,NULL, which is an ATOM whose PNAME
isa single rubout, invisible on normal consoles,

<PPRINF ju:string-or-aiomr-or-list outfilerstring

widthzfix eval?:boolean>

pretty-prints all the contents of in into owifile. '

If in is an ATOM or a LIST of ATOMs, its VALUE(s) are the abiects to be PPRINTed. In this case, ouifile is
by default a file whose first name is produced by taking the PNAME of in (or in’s first clement, if in is aL IST).

3.0

---

<!-- page 21 -->

L6 . lhe M11. Programming Environment
If in is a STRING, if specifics a file containing objects to PPRINT. In this case, ou/file is by default
"TPL: ",
width is the maximum width of output lines (although output lines are prevented from being extremely
long); 1tis optional, by default ¢13  , OUTCHAND>.
eval? tells PPRINF whether or not to EVAL everything in the file: it is optional, by default a FALSE (don’t
EVAL). eval? is meaningless if in is nota STRING,
PPRINF returns cither "DONE" vr a FALSE if it couldn't open fujile or wuitfile. PPRINF inserts page
boundaries in ewtfile, between objects, every 60 lines or fewer: you may want to move these afterward to more
logical places. PPRINF binds KEEP-FIXUPS and REDEFINE to T, and QUICKPRINT (sce below) to a
FALSE,
3.1.1. PPRINT Control Switches
PPRINT’s output is affected by the local values of several ATOMs. Each value is examined only for truth,
.QUICKPRINT
If this ATOM’s LVAL is a FALSE, you are in slow mode: otherwise (including the cuse of no LVAL), you are in
fast made. ‘The behavioral difference is this: in fast mode, there may be COMMENTS in the pretty-printed |
objeet(s) which PPRINT misses. Also, fast mode is indeed Fister than slow mode. Fast mode is the default,
that is, QUICKPRINT is initially true. The modes are really distinguished by the depth of recursion to which
PPRINT resorts. In slow mode, it recurses all the way down to every munad in the thing pretty-printed; in
fast made, it goes down only far cnough to find something that will fit on a line,
. LOOKAHEAD
PPRINT uses full recursive lookahead to avoid packing things against the right margin and, as a result, not
being able to fit things within the right margin. The lookahead results in very good formatting of
deeply-nested MAPFed and FUNCT IONs: all but the most bizarre cases should be very legible. However, it
can result in noticeable ‘pauses’ in the printing operation and, in some cases, a net speed slightly less than with
limited lovkahead. Since this can be a disadvantage when using PPRINT interactively on a heavily-loaded
system, the lookahead can be disabled: if the LVAL of LOOKAHEAD is a FALSE, no lookahead will be
performed; otherwise ithappens. LOOKAHEAD is initially true, that is, lookahead happens by default.
- VERTICAL
If LOOKAHEAD is a FALSE, the formatting can cause too many objects to be squeezed against the right
margin. So that particular cases can be made legible, the format when lookahead is not in use can be |
manually set: ifthe LVAL of VERTICAL is non-FALSE, PPRINT will indent very little whenever indenting is |
Pretty-Printing 31
i

---

<!-- page 22 -->

The M11. Programming Environment 7
called for. (VERTICAL being true means a ‘more vertical’ formal.) VERTICAL is initially FALSE. The value
of VERTICAL is ignored when LOOKAHEAD is truc; the lookahead effectively chooses different values for
VERTICAL for different parts of the object pretty-printed.
3.1.2. Lower-level Pretty Printing
It is sometimes desirable to use some of the fiinctions that PPRINT uses. but in a different way. For
cxample, a specialized pretty-printer for Program Abstracts would want to insert indented ficld names into
the output and pretty-print field values with the same indentation. ‘The names of lower-level pretty-print
functions are included inthe ROOT OBLIST for such purposes.
<EPRINT any Jeff-inarginzfix>
pretty-prints anyon .OUTCHAN to the right of Jeffemurgin. The second argument is optional, by default
“VALUE LEFT-MARGIN> (sec below).
“EPRINI any Jefi-mmarginzfix>
EPRIN1 isto EPRINT as PRING isto PRINT,
.LEFT-MARGIN
‘This is the ATOM that EPRINT binds to its second argument. You can SET it outside calls to EPRINT in order
to make a permanent left margin, Its initial LVAL is 0.
<INDENT-TO colwnnzfix channel>
outputs tubs and/or spaces to advance the output column (<14) channel>) to column, if it is not already past.
<COLPP any
channel
lefi-marginz fix
right-marginifix> =~ ;
pretty-prints any on channel (by default .OUTCHAN) between the margins /efi-margin (by default
€14 channel>, the current column) and right-margin (by default <13 > channel>, the rightmost column). All
atguments but the first are optional. COLPP returns ,NULL. For ckxample,
<COLPP any .OUTCHAN 10 70> would Ieave a J0-character margin at left and right on an 80-column
OUTCHAN. Also,
<PROG () <PRINT AAAAAAAAAAAAAAA> <COLPP ,FOO>>
would result in output like
AAAAAAAAAAAAAAA #FUNCTION ((X GGGGGGGGGGGGGGGGGGGEGG)
<+ X 1d)
EPRINT, EPRINI, and COLPP are affected by the truth of .QUICKPRINT, .LOOKAHEAD, and
VERTICAL.
i] Pretty-Printing

---

<!-- page 23 -->

1g [he MIDI. Programming Environment |
3.1.3. Ampersand Printing
“Ampersand printing’ consists of printing any object on a single line by using the character & (ampersand)
to mean “Uhere’s more stuff here. (This technique Is borrowed from the InterL.isp editor.) ]
l
There are two ways in which & is used by this printer as an abbreviation: |
l. An & appearing between some variety of brackets indicates “that there is a big object of the
indicated TYPE there.
2. The characters ..&or &.. on the left or right of a structure mean that there are more objects to
the left or right which have not been printed,
Fxumples:
#FUNCTION ((A BC D) <&>)
This is a FUNCTION with four arguments in its argument LIST, and the FUNCTION body contains one FORM
which was too big to print in the remainder of the line.
<PROG () <KRK <+ .A 5>> <PRINC .Q> <SET BAR <ORG>> <&> &..>
‘This is a large FORM, namely, a PROG. In addition to the clement printed, there are more clements to the
right, and there is onc FORM which was too big to fit
Ampersand printing is effected by two pure RSUBRs: & analogous to PRINT, and &1, analogous to
PRINI. A related RSUBR, &LIS, can be applied to nou arguments t put you into an endless READ-EVAL-&
luap, instead of the normal READ-EVAL-PRINT loop.
3.1.4. Examining the Stack
FRM fix>
returns the fixth FRAME down from the top application of ERROR or LISTEN,
SFRAMES Aow-manycfix starizfix>
pretty-prints Aow-many FRAMEs (by printing the FRAME number (suitable as an argument to FRM), FUNCT,
und ARGS of the FRAME), starting with <FRM starf>. Both arguments are optional: start defaults to 0, and
how-many defaults to a large integer. A FRAME whose FUNCT is an ATOM Whose VALUE is an FSUBR is not
printed, if the same information is found in the next lower FRAME.
CFR& how-manyzfix start:fix>
is like FRAMES but uses ampersand printing instead of pretty printing. It is handy for summarizing FUNCTs
and ARGS that are large or unprintable (like RSUBRs with no fixups).
Pretty-Printing 31

---

<!-- page 24 -->

The MIDI. Programming Environment ~ 19
¢FRATM fiow-manyzfix startzfix>
is like FRAMES but gives an abbreviated view of the stack. It prints FUNCTs only, and only for FRAMEs
connected with named FUNCTIONs, RSUBRs, and RSUBR-ENTRYs. It is handy when a FRAME contains a
nan-LEGAL? object.
CFRLVAL galom
how-many fix
Startzfix?
prints out the stacked bindings of atom, going through how-many FRAMES, starting with <FRM start>, ‘The
two numeric arguments are optional: howmany defaults to a large integer, and start defaults to 0. The
format of the printing is two columns: the first column is the number of the FRAME in which «atom has a
binding: the second colunin is the value bound, or a message proclaiming the lack of a value.
<FREVAL alam
how many: fix
slart:fix>
is precisely the same as FRLVAL, except that the values are ampersand printed instead of PRINTed.

Finally, the "FRMSP* PACKAGE contains analogues of many of the preceding functions, but cach takes as
its first argument a PROCESS, by default <ME>. ‘These are all named by adding a *P’ to the end of the usual
name. Forcxample,

<FR&P <MAIND?
docs a <FR&> in the PROCESS MAIN.
There is one additional function of interest in "FRMSP”.
CFRTIYPE fow-manyzfix startzfix>
is like FRAMES, but gives only the TYPEs of the arguments to cach. ‘This is useful in those situations when the
stack shows illegal FRAMEs or other unprintable objects.
3.2. The MDL Editor

EDIT allows a MIDI. user to make incremental changes in MDI. structured objects, without Icaving MDL
and with the ability to save the results in a file, and to sct or clear conditional breakpoints of various sorts in
objects that will be evaluated, such as FUNCT IONs.

EDIT is an cditor/debugger written in, written for, and running under MDL. It comprises the package
"EDIT" and several smaller packages which will be mentioned later in this section. EDIT is preloaded in
most initial MIDLs.

‘To start editing, apply EDIT to no arguments or to the name of the object you wish to edit: <EDIT>

3.1 Pretty-Printing

---

<!-- page 25 -->

|
20 ‘The MIDL Programming Environment
causes entry into EDIT and opens the last object edited; CEDIT objecr> causes entry into EDIT and opens
object for editing. Permissible objecss include:
— ATOMs. ‘The GVAL (preferably) or the LVAL of the ATOM is opened. If it has no value, EDIT
returns a FALSE,
— APRIMTYPE LIST. The PRIMTYPE LIST is opened.
— AFIX. The stack frame with that number is opened (i.c., <ARGS <FRM fix>>). |
Part of EDIT's efficiency comes from forbidding it to delve into objects that are not of PRIMTYPE LIST. |
that is, not LTSTs. FORMs. FUNCTIONs, ctc. Attempts to edit objects of uther PRIMTYPEs will result in error
messages. ‘These objects can, however, be treated as units when inserting, searching, ctc.; or they can be
changed into LISTs, edited, and then changed back to their original types.
3.2.1. The Edit "LISTEN Loop’
3.2.1.1. The Reader
When in EDIT, you are typing ata special, non-standard, input function: The EDIT Reader.
The Reader allows you to type EDIT commands and have them exccuted, and also to evaluate MDL
expressions normally. [ts characteristics are as follows:
— Asin the normal MDL Reader, nothing is done until you type ESC. DEL, tL, tD, +G, and tS also
work nurmally.
— All EDIT commands are terminated when an ESC is encountered in the input stream. I[n
addition, most commands will terminate whenever the maximum aumber of arguments required
his been input or whenever an argument of the wrong type is encountered. In the former case the
next object is taken as a new command: in the latter case the object of the wrong type is taken asa
new command. EDIT cummands may be typed in cither upper or lower case.
— IF you type something that EDIT does not recognize as a command, normal MDI. evaluation and
printing are performed on that something. ‘This evaluation will have no effect on your position in
the object you are editing. 2
— While editing a function which is part of a PACKAGE (determined from an examination of the
OBLTST containing the ATOM whuse value is the function), EDIT causes the OBLIST path to be
set up to what it was in the environment of that PACKAGE. ‘This has the advantage of reducing the
number of trailers printed, and causes newly entered ATOMs to full on the correct OBLIST (the
internal OBLIST of the PACKAGE). It has the slight disadvantage that it disables the dynamic
loader (which depends on unbound variables falling on the INITIAL OBLIST). Ifthe GVAL of
E-PKG is a FALSE, this feature is disabled, and the normal OBLIST path is in effect during
The MDL Editor 3.2

---

<!-- page 26 -->

lhe MDL. Programming Environment zi
editing.
Fxamples: :
R 5$
Causes exccution of EDIT command R, with argument 5.
«cR §>$
Causes application of the function R to 5.
3.2.1.2. The Ampersand Printer

Your current position is displayed by ‘ampersand printing’ (see section 3.1.3). ‘This consists of printing any
object on a single line by using the character & (ampersand) fo mean "There's more stuff here.”

‘The ampersand printer used in EDIT is much like the standard one, with the addition that your current
position (see beluw) is displayed by the glyph 6.

When you initially enter EDIT, you are in a mode called “non-verbuse,” in which ampersand printing is not
automatically done following execution of EDIT commands. The V command is used to toggle you in and out
af verbuse mode (sce below).

Examples: |

#FUNCTION ( 8 (ABC OD) <&>>
Indicates that your position is just to the left of a FUNCTION's argument list, and the FUNCTION body
contains one FORM which was too big to print.
<..& <KRK <+ .A 5>> & <SET BAR <ORG>> <&> &. .>
Indicates that you are in the middle of a large FORM (c.g., a REPEAT or a PROG), positioned just to the left of
the <SET BAR <ORG>>. In addition to the objects printed, there are more objects to both the left and the
right, and there is onc FORM which was too large to fit on the line.
3.2.2. Edit Commands
3.2.2.1. General
A sequence of EDIT commands is executed as soon as you type ESC. [fone commiutd Fails, subsequent
commands up to the ESC are ignored, and EDIT types out an appropriate crror message. A failing EDIT
command generally has no effect whatsoever; but see individual descriptions.
Note that al/ arguments to EDIT functions must be legal MDI. objects. In particular, you can't search for
3.2 ‘The MDL Editor

---

<!-- page 27 -->

22 ; ‘The MDL. Programming Environment
¢SET . since the ¢>’s aren’t balanced. Nor can you insert it. (But you can, for instance, search for and insert
<SET THING 1>.,)

[Fa command expects an argument and doesn’t gct one, an error message will be printed.

Many EDIT commands take FI Xes as arguments. ‘Those that do interpret the ATOM * as an argument to
mcan ‘as many as pussible’,

Whenever you are in EDIT, you have a well-defined ‘position’. A position is a ‘place’ juside a MDI.
structure; this place’ is cither benveen two elements of the structure, or between an clement and cither end of
the structure, or inside an empty structure. All editing, movement and printing commands operate relative to
your current position, ‘The term ‘cursor’ is used in the following descriptions to refer to an embodiment of a
position.

‘The format used in each of the following command descriptions is: |
Command as Typed English Name |
Deseriplion
3.2.2.2. General Commands

|
? duh?

Causes a short summary of all EDIT commands to be typed out. The same summary appears later in this
chapter,

2? huh?

Similar to the above, but the summary is even shorter, and should fit entircly on the screcn of an Imlac
terminal.

Q Quit
|

Leave EDIT and return to Mil. (Causes EDLT to return the ATOM T.)

QR fix Quit and Retry |

Quit from EDIT and then retry the frame specified, or by default, the one originally given to an open
command or, if none was given, the frame beneath the last ERROR or LISTEN frame.
tF Control-F |

This is not really an EDIT command; rather, it is 4 character, obtained from the input stream at interrupt |
The MDL Editor 3.2

---

<!-- page 28 -->

lhe MDI. Programming Environment 23
level. which is used to return you to the EDIT Reader from some higher level of application, ¢.g.. an ERROR's
LISTEN. Itis the EDIT equivalent of ERRET with no arguments.
+F (or tS) typed during execution of an EDIT command is similar to normal MDL +S but returns to the
EDIT Reader instead of the M1. LISTEN loop.
0) abject : Open
Equivalent to Q followed by <EDIT object>. Positions the cursor just to the left of the first clement of the
entire object specified.
O1 Open This
If the object to the right of the cursor is an ATOM, or a FORM whose first clement is an ATOM, and the
A1OM's value is openable. then it is opened. ‘This command is useful when tracing a calling sequence through
severl functions.
3.2.2.3. Movement Commands
UT Up to the Top
Places the curso: at the position it had following an 0.
R fix Right
Moves the cursor fix objects to the right, by default one. If fix is too large, ic., there are not that many
positions to the right of the current position, EDIT prints an error comment and the cursor stays where It is.
8 Back
Muves the cursor as far to the right as possible.
L fix Left
Moves the cursor fix positions tw the left, by default one. If fix is too large, EDIT prints an error message.
F Front
Moves the cursor as far to the Iefi as possible.
DL Down Left
Pusitions the cursor just to the right of the rightmost clement within the object to the left of the cursor, if
that object isof PRIMTYPE LIST. Visually, the cursor moves left over one ‘close bracket’.
3.2 The MDL Editor

---

<!-- page 29 -->

24 The M101. Programming lnvironment
DR Down Right |
Positions the cursor just to the left of the leftmost element within the object to the right of the cursor, if
that object is of PRIMTYPE LIST. Visually, the cursor moves right over one ‘open bracket’. If the cursor is |
to the left of an clement that is notof PRIMTYPE LIST, EDIT prints an crror message.
. Down
Equivalent to DR.
UR fix Up Right
Positions the cursor just to the right of the object the cursor is currently within, Dues so fix times, by
default once.
UL fix Up Left
Positions the cursor just to the left of the object the cursor is currently within, [Joes su_fix times. by default
once.
U fix Up
Identical to UL.
S object Search
Does a depth-first, left-first tree-walk, (i.c., left-to-right) starting with the object to the right of the cursor,
until the cursor is just to the right of an object structurally equal (i.c., =?) to its argument. An occurrence of
the object will not be found if it is inside anything not of PRIMTYPE LIST. On failure. the cursor docs not
move. Ifthe argument is omitted, the last object searched for is used.
SR object Search Right
. Same as §,
SL ubject Search Left
Same as S, but the tree-walk is depth-first, right-first (i.c., right-to-left) and you end up to the left of the
vbject for which you were searching.
3.2.2.4. Printing Commands
The Empty Command
The MDL Editor 3.2

---

<!-- page 30 -->

Ihe MID. Programming Environment 25
Causes the normal ‘ampersand print’ ty be done. This is principally useful when you are in ‘silent’ mode:
see the V command.
By the way, an ‘empty’ command is typed by typing ESC without having typed any visible characters
before it.
p Print
PPRINTs (not ‘ampersand prints’) the object to the right of the cursor.
PU Print Up
PPRINTs the object the cursor is in. ‘This is similar to doing a U and then a P, ulthough the cursor is not
moved,
PT Print Top
PPRINTs the whole object you have open.
V Verbosity
Toggles the verbosity mode between ‘verhuse’ (most commands cause ainmpersand printing) and ‘silent’
(printing of any sort is done only when some explicit print command is used, or when an error occurs). The
current state of verbosity is the GVAL of E-VERBOSE.
In silent mode, absolutely nothing is printed after cach command. not even new-lines or prompts.
However, normal MDI. evaluation still causes normal MDL printing.
3.2.2.5. Editing Commands
I] gny ... Insert
Inserts all its arguments immediately to the right of the cursor. None of its arguments are evaluated: you
can insert unevaluated FORMs without using QUOTE. ‘The cursor ends up to the right of the last object
msered,
G gny ... Get
Same as I, but its arguments are evaluated. ‘his is useful in conjunction with the X command (see below),
I: iypecatom fix Insert Type
Grabs fix objects to the right of the cursor, inserts them into a newly created object of TYPE type, deletes
them from the original structure, and inserts the newly created object in their place. In other words, it ‘inserts’
3.2 ‘The MDL. Editor

---

<!-- page 31 -->

26 The MDI. Programming Environment
une appropriate open and close brackets for dpe at the cursor and fix objects to the right.
By default fix is one, ype is LIST. An error message is printed if fix is larger than the number of objects
to the right of the cursor.
There is no way to directly insert or delete single parentheses, brackets, etc., using EDIT. Instead, use K:
(see below) to remove pairs of brackets, and [: to insert them. |
i
I* indicator:atom new structure Imbed |
Imbed Jooks for all gecurrences of indivator in new-siructure and replaces these occurrences with objects |
taken and deleted from the right of the cursor, It then inserts the result.
IFonly sen-structure is given. the indicator is the ATOM *. If there aren't enough objects to the right of the
cursor to replace each indicator, remaining indicators are left untouched and a warning incssage is printed, If
no indicators are found, the new structure is inserted, but a warning message is printed.
[* is generally used to insert one or more structures into another complex structure in one operation,
instead of several. For example:
“SEF X & 12 .¥>>
I* <COND (<NOT “LENGTH? .Y 11>> *)>$
<SET X <COND (<NOT <LENGTH? .Y 11>> <12 .Y>)> BD
places a protective conditional around an NTH to prevent an out-of-bounds error.
IG any. Insert into Group
Inserts into a group. IG is similar to 1, but assumes that the object you are in is a group (as produced by
GROUP-LOAD). Arguments to [G which are not ATOMs are inserted as in I. Objects which are ATOMs and
which have a value insert a FORM which DEF INEs, SETGs, or SETs the ATOM as appropriate. ‘hus, to add a
new function F to a group G, one could type
O GSIG FSQS
K fix Kill
Deletes fix objects to the right of the cursor. Defaults to one. Negative fix causes deletion to the left of the
cursor.
C any Change
Changes the one object to the right of the cursor to its single argument, Does not move the cursor. Does
not evaluate its argument. C is more efficient than K plus I,
The MDL Editor 3.2

---

<!-- page 32 -->

Ihe M11. Programming Environment 27
Changes the type of object to the right of-the cursor to ape. Attempts to do something reasonable for

every Lype change. If you tell it to change a STRING to a LIST, you get a LIST of CHARACTERs. If you

utlempt to change a structure whose elements are other than CIIARACTERs and STRINGs to a STRING, you

will get a MID. error,

K: Kill Type
Deletes the brackets around the object to the right of the cursor. Le. kills the object and inserts its

elements into the structure of which it was a part.

SU) new old Substitute
The Substitute command takes two arguments. All occurrences of wld from the current location to the end

wf the open object (actually a search-right is done) are replaced by new. Once the search for old fails, the

command terminates, and the number of substitutions performed is printed, ‘The cursor is left afler the last

object replaced.

x atom Transfer
SETs the afom to the object to the right of the cursor. X can be used with K and G to meve things around

within the object being edited.

SW Swap
Swilps the two objects to right of the cursor, leaving the cursor pointing at the same object. The effect is to :

muwve the cursor and the object it points at one object to the right. Repeated SWs move cursor and object

further and further to the right.

3.2.2.6. Macro Facility

M macro Macro
‘Takes cither a STRING or something which EVALs to a STRING and performs all of the commands in the

STRING. For complete assurance that your commands will be done properly, pul an ESC between

commands.

I! fix macro Iterate
This command (also called DO) takes a fix and macro as if an argument to M. This command will loop

through the macro fix times or until an error is generated. When the iteration ends, the user is told how many

3.2 The MDL. Editor

---

<!-- page 33 -->

28 The MIL. Programming l:nvironment
complete passes have been made of the macro,

In both of the above commands, if an EDIT error is generated, the macro will be terminated, and the
macro itself will be printed, with an arrow pointing to the offending command. The cursor will remain at the
place where the last legal command left it.

The SU command is, internally:

DO * "S of/$LSC news"
3.2.2.7. Cursors.

Cursors are locations in objects being EDI Ted, In addition to the main cursor, which is where editing
occurs, other locations (also called cursors) may be remembered. ‘The main cursor may be moved to another
cursor in a single operation, potentially saving many motion commands. In large FUNCTIONS cursors may
also reduce confusion by distinguishing among several similar areas of code,

UC Use Cursors

The PACKAGE for dealing with cursors is not normally loaded in an initial Mbt. so the UC command loads
it and makes the cursor commands available. ‘he PACKAGE loaded is "CURSOR".

CU afar . Cursor

CU lakes an ATOM argument and SETs the ATOM to an object of type CURSOR, which tries to be clever in
the event you change the object. Also, if you use the X command tu name a substructure and then move copy
it with G or [, the cursors in the substructure will follow to the new location.

There are some restrictions, Cursors in empty LISTs are okay but they will not follow the object to new
locations. Also this ‘following’ feature is effective only at the first G or I after the X. To move the substructure
again you have to X again,

I* is somewhat incompatible with CURSORs, Cursors in lmbedded structures will sometimes disappear.

GO cursor Go

GO takes a cursor (normally the LVAL of an ATOM previously given as an argument tw CU) and GOecs to that
position. [fF the cursor is illegal (not in the current top-level structure), an error message will be printed and
you will remain in your previous position.

KC afom Kill Cursor
. |
The MDL Editor 3.2

---

<!-- page 34 -->

‘The MDI. Programming Environment 29
Kill the cursor assigned to atom.
PC . Print Cursors
Prints all cursors in the structure to the right of the main cursor,
PA Print All Cursors
Prints all cursors in the currently open structure.
3.2.2.8. Breakpoints
BK predicate any ... Breakpoint
Inserts a breakpoint ‘around’ the object to the right of the cursor, ‘Takes any number of arguments.
Subsequently, whenever dit object would have been evaluated, you instead hit a breakpoint function which:
1. Evaluates predicate. Ifthe value is FALSE, evaluation continues as if there were no breakpoint. If
the value is non-FALSE, or if BK was given no arguments:
2. Types **BREAK*®.
3. For cach argument after the first that you gave BK, types
are = EVAL ofarg
4. Enters LISTEN.
You continue by applying ERRET to one argument, just as from an ERROR; the argument’s value is ignored.
Breakpoints are implemented by inserting a BREAKR (a PRIMTYPE LIST with APPLYTYPE FORM)
which consists wf the function BREAKR and arguments, including the object breakpointed. A breakpoint
prints as a glyph similar to the cursor:
Bobject
Ifthe ATOM SHORT-PRINT is assigned and FALSE, the actual BREAKR LIST is printed.
The breakpoint function returns EVAL of the thing it is put “around, and there are cases where this does
not work, There are always equivalent places that do work.
|. Breakpoint on the first element of a FORM does not work. Put it on the whole FORM,
2. Breakpoint on a LIST which is an argument to a COND does not work. Put it on the first FORM in
the LIST.
GA predicate any .., Break After
32 The MIL. Editor

---

<!-- page 35 -->

JQ The MIL. Programming Environment
Similar to BK, but puts the break point afer the object at the cursor. Its action is like that of BK except that
the break occurs after the object it is un is EVALed,
‘This sort of breakpoint prints like the ‘before’ sort, But with the glyph after the object broken:
vdjeci®

The predicate for a BA breakpoint may check the value returned by AVAL for the object the breakpoint is on.

This value is assigned by BREAKR to the ATOM VALUE,

KT Kill This

Kemoves the breakpoint (if any) from the object to the right of the cursor.

KB Kill Breakpoints

Removes all breakpoints in the currently open abject.
3.2.2.9. Edit Monitors

Uhere are several commands in EDIT which provide a simple interface tu the "MONITOR" PACKAGE.
These allow placing of monitors on references to or modifications of LVALs in interpreted MDI. code.

Fora more complete discussion of the use of monitors, sec section 3.7.
UM Use Monitors

The PACKAGEs for dealing with monitors are nut normally loaded in an initial MDL, so the UM command
loads them and makes the three commands for creating monitors available. ‘Ihe PACKAGEs loaded are
“MONTTR", which is the gencral monitor PACKAGE, and "EMONIT", which is the interface between EDIT
and "MONITR",
RW alom predicate any ... Read-write Monitor |

The most general type of monitor that can be set is a read-write monitor. [t will catch any reference to or
attempt to modify the LVAL of the arom specified. The restrictions on placement of breakpoints also apply to
monitors, with the addition that a monitor on an LVAL must be placed after that LVAL has become
ASSIGNED?,

‘The second, third (and so on) arguments to RW are the same as those for BK. The predicate may be
dependent on either the new or old value of the variable: ‘These are available as the LVALs of NEWVAL and
OLDVAL, respectively.

The MDL Editor 3.2

---

<!-- page 36 -->

‘The MDI. Programming Environment * i
When a monitor is triggered, it prints the type of monitor, the variable being monitored, and any other
information requested by the user, and then calls LISTEN.
A monitor prints as yet another glyph:
M[ atom] object
where atom is the ATOM being monitored, and object is the object on which the call to MONITOR is placed,

Edit monitors are objects of type BREAKR, and thus they arc killed by the same commands that kill normal
breakpoints: KB, KT, and so on.

RM afon predicate ‘any sti Read Monitor

RM is analogous to RW, but is only triggered by reading the variable,

WM afom predicate any ... ‘Write Monitor

WM is analogous to RW, but is only triggcred by writing the variable.
3.2.2.10. User-defined Edit Commands

lt is possible to add user-defined commands to EDIT. ‘The value of EDIT-TABLE should be a VECTOR of
STRINGs (commands) and APPLICABLE objects. EDIT will search EDIT-TABLE before its own command
lable. Ifa match is found, the APPLICABLE will be applied to three arguments: the command string, the
LOCATIVE containing the item currently being edited (the immediately surrounding object) and the position
in that item.

Note that user-defined commands should not be added except by constructing a new value of
LDIT-TABLE from the commands to be added and the old value. Otherwise, any existing user-defined
commands may be lost when new ones are added.

The Monitor commands described in section 3.2.2.9 are effectively ‘installed’ user-defined commands.
Hhey add elements to EDIT-TABLE when loaded by the UM command.

3.2.3. Examples
3.2.3.1. Simple Editina
Suppuse you have the FUNCTION
a The MDL Editor

---

<!-- page 37 -->

}2 The MUL. Programming Environment
#FUNCTION (('A) <EVAL .A>)
48 the global value of the ATOM SIMP. and you wish to change it to
#FUNCTION (("BIND" 8 ‘A) (<EVAL .A .B> .A))
using EDIT. The tollawing example does just that: it includes doing the editing and applying of SIMP to an
igument. Console input and output are shown below oxactly as they would be in non-silent mode. (Console
input consists of those characters to the left of every $). Note that there is nothing in SIMP which is big
enough to warrant use ofan &.
CEDIT SIMP>$
V§
#FUNCTION ( @ ('A) <EVAL .A>)
DS
( § 'A)
[ "BIND" BS
("BIND" BB 'A)
3 .AS$
SEVAL .A BF >
I .BS
“EVAL .A .8 B >
URS
#FUNCTION (("BIND" B 'A) CEVAL .A .B> 8 )
I .AS
AFUNCTION (({"BIND" B 'A) <EVAL .A .8> .A @f )
L 2§
#FUNCTION (("BIND" B 'A) § <EVAL .A .B> .A)
I: LIST 2§
#FUNCTION (("BIND" B 'A) @ (<EVAL .A .8> .A))
CSIMP <+ 1 2>>§
(3 <+ 12>)
#FUNCTION (("BIND” B 'A) B (<EVAL .A .B> .A))
OST
3.2.3.2. X and G Commands
In this exaniple we have the FUNCTION
CDEFINE F (X)
<G .X% 10>
CH 23 <= .K 1>d>§
4y applying the X and G commands to the appropriate FORMs, we are able to swap the FORMs within the
FUNCTION.
The MDL Editor 3.2

---

<!-- page 38 -->

lhe M11. Programming Environment 43
<DEFINE F (X)
<G .X 102
€H 23 “<- .X 13334
F
<EDIT FO$
4
HFUNCTION ( B (X) <G .X 10> CH 23 <- .X 15>)
RS
#FUNCTION ((X) B <G .X 10> <H 23 <- .X 14>}
X MOVERS
#FUNCTION ((X) EB <G .X 10> <H 23 <- .X 13>)
KE
#FUNCTION ((X) B <H 23 <- .X 13>)
R43
WFUNCTION ((X%) <H 23 «<- .X 15> EH )
G .MOVERSS
#EFUNCTION ((X) <H 23 <- .K 13> <G .X 10> &
QF]
. MOVERS
<G .x 10>
3.2.3.3. Unconditional Breakpoints

liinsert unconditional breakpoints into the FUNCTION in the next example, do the following:

|. Define F 1B and test the FUNCTION a few times.

2. hnter EDIT and position the cursor appropriately,

4. Insert the breakpoint.

4_|.cave EDIT and mum the FUNCTION again for the value 3. The breakpoint is exercised 5 times
during this run.

kB The MDL Edito:
ee eT

---

<!-- page 39 -->

js the MDL. Programming linvironment
‘OEFINE FIB (x)
<COND (<L=? .xX L> A)
(ELSE <+ CFIB ¢- .X 259 <FIB <= .K 131§
FI8
<FIB §>§
5
<FIB 6>§
8
<FIB 10>§
95
EDIT FIBD§
RSS
#FUNCTION ((X) & <&>)
BK T .XSQST |
<FIB 3>§
**BREAK®®
k= j
LISTENING-AT-LEVEL 2 PROCESS 1
<ERRET T>$
**BREAK**
A = 1
LISTENING=-AT-LEVEL 2 PROCESS 1
<ERRET T>§
**BREAK**
A= 2
LISTENING-AT-LEVEL 2 PROCESS 1
CERRET Ta$
**BREAK®®
kA = 0
LISTENING-AT-LEVEL 2 PROCESS 1
SERRET T>§
-“. BREAK® =
A= 1
LISTENING-AT-LEVEL 2 PROCESS 1
SERRET T>§
2
3.2.3.4. Conditional Breakpoints
We continue from the previous example and demonstrate conditional breakpoints with the following:
I. Enter EDIT and kill the breakpoint from the previous example,
2. Position the curser and insert a conditional breakpoint with a predicate of <0? .X>.
3. Leave EDIT and nun the FUNCTION again for the value 10.
4. Enter EDIT and remove the breakpoint.
The MDL Editor 32

---

<!-- page 40 -->

nt lhe MDI. Programming Environment 35
CEDIT>S$
$
#FUNCTION ((X) B 8<&>)
KBSS
MFUNCTION ((X) B <&>)
BK <0? .X> <TIME>$Q$T
<FIB 10>§
**BREAK*®*
<TIME> = 14.794536
LISTENING-AT-LEVEL 2 PROCESS 1
AS
0
CERRET T>$
**BREAK**
<TIME> = 15,252382
LISTENING-AT-LEVEL 2 PROCESS 1
KS
0
“ERRET T3$
**#BREAK**®
<TIME> = 15.716037
LISTENING-AT-LEVEL 2 PROCESS 1
and soon. Eventually we reach the last breakpoint, and re-enter EDIT
CEDIT>$
$s
#FUNCTION ((X) B §<&)
KBSOST
CERRET TO$
55.
3.2 The MID. Editor

---

<!-- page 41 -->

36 the MIDI. Programming [nvironment
3.2.4. Edit Command Summary
NAME ARGS VIEANING |
? none type out short summary ,
?? none type out this summary
0 any Open object or the value of an atom
oT none Open object at the cursor |
0 none Quit und return to MDL
QR fix Quit and Retry frame
V none toggle Verbosity
Movement commands
L fix move Deft fix objects |
R fix move Right fix objects
u Six move Up fix levels
D none move Down one level
B none move to Back of object '
F none move to Front of object
UR fix move Up fix objects and to the Right |
OL fix move Down fix objects and to the Left .
UT none Up Top -- go to the place you were after you did 0 |
I any... Insert arguments to the right of cursor !
I: iype fix make next # objects into a fype ;
[* afom,object imbed command: replace all occurrences of atom (default *)
in edject with objects to right of cursor
IG any... Insert into group )
SU new.old $Ubstitute new for old ,
x alom sct the atom to the object to right of cursor
G any... Get EVAL of arguments, insert to right of cursor
Sw none $Wap the two objects to the right of cursor
C any Change the next object to arg
t* fpe Change the type of the next object to (ype
K fix Sill (delete) the next fix objects
K: none Kill (remove) the ‘brackets’ around the next object
Search Commands ;
3/S5R ay Search (Right) until match (=?) is found for any
SL any Search Left as above \
Macro Commands
[
The MDL Editor 3.2

---

<!-- page 42 -->

ment ei ee
[he MIL. Programming Environment ° ay)
M siring execute the string as if typed to EDIT
1T/D0 fix.siring ITerate the execute string fix times
Printing commands
P none PPRINT the next object
PU none PPRINT the next Upper level
PT none PPRINT the whole object open
Cursor commands
uc none Use Cursors
Cu atom set afom to CUrrent cursor position
G0 cursor GO to the specified cursor position
PC none Print Cursor positions in the current object
PA none Print All cursor positions in the top-level object
KC atom Kill the Cursor assigned to the atom -
Debugeing commands
BK pred,any... set Break point at next object; if pred evaluates to FALSE,
don't break; rest of arguments are printed out at break

BA pred.any... set Breakpoint After next object
KB none Kill all Breakpoints in open object
KT none Kill ‘This breakpoint in the object to the right of cursor
Monitor commands
UM none Use Monitors
RW gtom,pred.any... sct Read-Write monitor on atom
RM alo, pred.any... set Read Monitor on atom
wi aiom,pred.any... set Write Monitor on afom

tF and tS return you to EDIT from a higher level.

The ATOM * may be used as a fix argument whose value is the largest legal value for that command.
3.3. Debugging and the Interpreter

Before continuing the discussion of the various packages that are used in the debugging of MDI. code, we
will expand on the discussion of ERROR, FRAME, (and so on) in Chapter 16 of [3]. ‘To summarize that chapter,
whenever an ATOM is bound or a FUNCTION or RSUBR is MCALLed in ML, information is added to the
contol stack. ‘This information, normally ‘invisible’, may be cxamined using the functions described in a
previous section (FRAMES, FR&, FRLVAL, ctc.). “An invocation of ERROR puts MDL. into a LISTEN-like loop.

3.2 The MDL Editor
| iio

---

<!-- page 43 -->

M8 The MDL. Programming Favironment |
Successive ERRORS stack up and arc reflected in the LISTENING-AT-LEVEL message printed whenever
ERROR or LISTEN is called. .

In addition to being examined, the stack may be modified as part of the debugging procedure. For
example, the SUBRs SET and LVAL take an optional second argument which may be (among several pussible
TYPEs) a FRAME. EVALing

<SET X 10 “FRM n>
would change the LVAL of X in the nearest binding lower in the stack than the FRAME  FRAMEs lower than
the most recent call to ERROR or LISTEN. Similarly

<LVAL & “FRM n>
examines the LVAL ina particular FRAME.

The most common use of the Mbt. interpreter in debugging is to invoke the SUBR ERRET. With no
arguments, it drops all the way to the bottom of the stack and then calls LISTEN: Itsays ‘I give up (although
side effects are not undone). More commonly, ERRET is given a single argument, which causes the last
invocation of ERROR or LISTEN to return that argument. For example, suppose 2 program contains , FOO
but FOO has no GVAL. Mit. would respond

*ERROR*
UNASS IGNED-VARIABLE
FOO
GVAL
LISTENING-AT-LEVEL 2 PROCESS 1
You could give up, saying <ERRET>, but it is often more reasonable to say “Oh, yes, FOO was supposed to be
1000°, and then ;
<ERRET 10005
Still better is
CERRET <SETG FOO 1000>>
which will prevent future ERRORs from the same cause,

Finally, ERRET may be given a second argument of a FRAME, which means to return the first argument as
the value of the invocation of that FRAME. In the previous cxample, the programmer might look at the stack
(with FR& or FRAMES) and see
Debugging and the Interpreter i)

---

<!-- page 44 -->

: Ihe MIL. Programming Environment 39
i GVAL [FOO]
2 EVAL [ , FOO}
3 EVAL [<+ .X .¥ ,FOO>]
4 EVAL [<LOSER .A .B>]
. 5 EVAL [</ ,GOOD-GVAL <LOSER .A .B>>]
6 EVAL [<WINNER 1.0 2.03]
7 LISTEN []

After some thought, he may just say “Well, LOSER apparently needs some debugging, but for now I'm

interested in WINNER’, in which case he can ‘fuke’ a reasonable return from LOSER by typing
CERRET 342.0 <FRM 4>>
which returns 342.0 exactly as though LOSER had returned it.

More complex errors are sometimes more difficult to fix, requiring the use of EDIT (at least). In the above
caumple, the programmer might decide to debug LOSER after all. ‘There are two ways to go about this: First
the problem ts localized, the FRAME itself may be edited (which is to say, the contents of the FRAME may be
edited). Changes will show up in the FUNCTION from which the FRAME’s contents were derived. ‘The newly
corrected FRAME may then be RETRYcd. lor cxample,

«EDIT 3>§
.. various editing commands
ORS

second. the function itself may be edited. In the process, it may be so changed that the FORM which
caused the ERROR no longer even exists. Often, the easiest solution is to retry the invocation of the EDI Ted
FUNCTION from scratch: in this case

CRETRY <FRM 4>>§
\s always, the major restriction to remember is that side-cffects are not undone by RETRY.
3.4, Loading and Dumping

GROUP-LOAD and GROUP-DUMP are used tu load and dump files of MDI. programs in such a way that the
vantents of the file are made available in a MIL. structure called a group. Many other PACKAGEs in the MDL
environment operate on or change groups: Among them are "EDIT", "GLUE", "PDUMP", and the MDL
compiler,

GROUP-LOAD and GROUP-DUMP are aimust as widely used as FLOAD as a way of dealing with groups of
MDL functions. Consequently, they are already loaded in most initial Mins, as part of the package
"GRLOAD"

3d Debugging and the Interpreter

---

<!-- page 45 -->

if} : ihe MIOL. Programming knvirgunent
“GROUP-LOAD fie-name-siring :
eroup mane; aint? :
Tle-nante:strine is the file to load,
sroup-neresdion: is lhe name ty give the group, It is optional and by default the ATOM formed by PARSE of
the first name of the file to load. The group will be stored as the LVAL of group-name.
aROUP-ODUMP is the opposite oF GROUP-LOAD. It outputs the group from the Mp. to the file given as its
first argument Functions unchanged since the last GROUP-LOAD are copied from the original input file.
Functions that have been edited are output using the routine given as the third argument to GROUP -DUMP.
“<GROUP-DUMP filr-name-siring
Crap ties aloe
prini-routine
Ail break points?>
He-namecsiring is the only required argument. [t isthe file w whieh to output the group.
group-namesaton is optional, and defaults as it docs for GROUP-LOAD, but of course gives an ERROR if the
zroup doesn't already exist.
orth routine is optional, and defaults ta ,PPRINT unless the group contained NBIN formut RSUBRs, in which
case , PRINC is used.
vill-break points? is optional, by defaule T, in which case GROUP-DUMP kills all EDIT breakpoints and
monitors in objects being dumped. Giving a fourth argument of a FALSE to GROUP-DUMP prevents this.

On the surface, it appears that little happens in the process of loading a file and makiny it into a group.

Hlawever, a great deal of information about the group has been stored away in associations for later use.
Some of this information is of use to the MDL programmer:

|. On an association between group-mame and the ATOM CHANNEL is stored a LIST giving the name
uf the file that was GROUP-LOADed to form the group. Removing this association before
GROUP-DUMPing has the effect of making the entire group be output from cuore rather than
copied from the original source,

*. On an association between group-name and the ATOM MAGIC-RSUBR the ATOM T is stored if the
group contained any RSUBRs in fast (NBIN) format. It is this association which is used to
Uetermine the default print-rautine in GROUP-DUMP.

3.The OBLIST path in effect at any time during the load is available. The original path is sured on
an association between growp-nwre and the ATOM BLOCK. Within the group, the path changes are
stored in an association between the group RESTed to the point of change and the ATOM BLOCK.

4. [Ff the second element of a FUNCTION definition is not an ATOM, the actual FUNCTION name
gutten by EVAL of that clement is stored as an assuciation between the original clement and the

_oading and Dumping 34

---

<!-- page 46 -->

nent lhe MID). Programming Environment 4]
ATOM VALUE.
5, The location of a function within the input file is stored as a LIST of the starting and ending
offsets (in characters) of the function, under an association between a locative to the GVAL of the
: of FUNCTION name and the indicator DEFINE. ‘This association is removed by EDIT (and other
editors) to indicate drat the FUNCTION has been changed,
He There are additionally several switches that affect the operation of GROUP-LOAD:
‘le. .KEEP-FIXUPS
If the LVAL of KEEP-FIXUPS ‘Js truc (and GROUP-LOAD binds it that wav during loading), the fixups of
WSUBRs GROUP-LOADed will be kept.
.EXPFLOAD
lt the LVAL of EXPFLOAD its truce. FLOADs will be expanded. ‘That is. the objects in the file FLOADed will be
uwlded to die group in place of the FLOAD, ‘he initial setting of EXPFLOAD is a FALSE.
-EXPSPLICE
1€ ithe LVAL of EXPSPLICE ts truc, any objects returned within SPLICEs will be inserted directly into the
vioup as described above. ‘The initial sctting of EXPSPLICE isa FALSE. :
‘h
3.5. The One-step Debugger
d lhe Min. One-step debugger allows the user to step through the evaluation of any MDL expression one
operation’ ata time. Between steps, variables may be cxamined or changed, functions edited, and so on.
luis is possible because the debugger runs in a different Mil. PROCESS than the expression being stepped,
vida MOL PROCESS may ISTEP another [3]. Vo load the Debugger. <USE "“DEBUGR">.
lhe Mii. Debugger can be in any of three states. In the initial state, OF F, no one-stepping occurs and the
lichugger does not listen for any special interrupt characters. The Debugger is, therefore. completely inactive.
hy ivping <DEBUG> to MDL, vou leave the OFF state and center the READY state. In the READY state no
one-siepping occurs, however the Debugger does listen for interrupt characters. By typing the interrupt
haracter +B, you enter the ON state and one-stepping begins. In addition. if you were stopped at an EDIT
ieakpoint when the tB was typed, the breakpoint will automatically be exited and evaluation continued in
lim one-Si¢pping State.
While in the ON state, the Debugger will proceed through the execution of any MDI. objects one step até
ine In-essenee, the Debugeer stops ust before and just-after every call to EVAL, At cach step the Dchugee:
i indicaie its current condition as foliows. If EVAL ts recursively entered at level, m, with input, edjecs. the
iesplaey WHT be:
14 Loading and Dumping

---

<!-- page 47 -->

42 The MIDI. Programming Environment |
=> © object i
(where object is ampersand printed). IF EVAL is returning fromm level, 1, with result, object. the display will be:
ac= object
(where abject is ampersand printed).

The Debugger will stop at cach such step and wait for directions. , here are four interrupt characters that
may be typed to proceed further in the program: tN, 10, tR and tA. They cach take an optional prefix
argument thal serves as a repeat count

tH
causes the Hebugger to perform the next step of the current evaluation.

al)
causes the current object to be completely evaluated without any one-stepping and then stops with the result
of that evaluation. tO is useful for stepping uver COND predicates that you know will not succeed, of more
generally, uninteresting parts of a program,

tA
is similar to tO, but specific to the evaluation of the argument list ofa FUNCTION, PROG, or REPEAT. Typing
‘A during such evaluation allows the rest of the argument list to be evaluated without one-stepping and then
stops befure evaluating the body of a FUNCTION, PROG, or REPEAT or retuming ofa result.

TR
is most effectively used in a REPEAT or PROG loup. ‘Typing tR causes evaluation to proceed until control
returns to the point in the body of the REPEAT/PROG at which tR was typed. It thus allows you to go once
around a loop. =

It should be noticed that, when stopped at one of these steps, you can examine and modify program
variables, do a FRAMES or FR&, EDIT FUNCTIONs and sct breakpoints, and in general perform any valid
MDL operations. Also, when you stop, the LVAL of the ATOM LAST-OUT will be sct to the object the
Debugger last typed out. This is useful if the & performed by the Debugger did not show a particular detail
that you ure interested in.

Use the interrupt character tE to leave the ON state and return to the READY state. Use the interrupt
character tQ to leave cither the ON state or the READY state and return to the OFF state. When leaving the ON
state as described, the execution currently being ane-stepped will be finished in the usual manner.

The function REPAIR attempts to fix any errors in the Debugger that you might happen to invoke. These
errors are easily distinguished since they never occur in MDL's MAIN PROCESS, Therefore, you will see:

The One-step Debugger 3.5

---

<!-- page 48 -->

Ls;
The MIDI. Programming Environment ° 43
LISTENING-AT-LEVEL mr PROCESS «i
(where nis not 1), REPAIR turns off the Debugger and returns you to running in the MAIN PROCESS (no
longer one-stepping). Because REPAIR turns off the Debugger, you must do <DEBUG> again if you wish to
ry any further one-stepping.
3.5.1. MDL Debugger Command Summary
<USE "DEBUGR"> loads the Debugger.
<DEBUG> makes the Dcbugger ready.
tB begins one-stepping.
tN performs the nex! step of the computation,
tO steps completely over the next computation, then stops and continues one-stepping.
tA evaluates the arewnents of the current object then stops and continues one-stepping through the body.
tR continues evaluation until you return to this point.
TE ends one-stepping.
+Q quits one-stepping and makes the Debugger wiready (turned off).
CHELP> prints a command summary.
<REPAIR> attempts to repair any Debugger errors you might invoke.
3.5.2. MDL Debugger Special Features
The following flags have special importanec to the Debugger:
» INDENT-INC
is the amount by which to indent for cach level (by default 2 spaces).
, INDENT-MOD
The indentution-level is the real level taken modulo this number. ‘The default is 10. Indentation ‘restarts’
when level gets here. If you don’t like this feature, make the number large.
, INDENT-OIF
is the minimum amount of free space to reserve on euch line that indentation must not touch (by default 20).
Therefore at level L the indentation is exactly:
45 The One-step Debugger

---

<!-- page 49 -->

t
44 The MOI. Programming Environment
}
“MIN ¢* ,INDENT-INC <MOD .L , INDENT-MOD>>
<- €13 ,OUTCHAN> , [INDENT-DIF>>
.OUT-FAST |
iFtrue the Debugger will not stop when leaving a level with arcsult. The default is T.
, OUT-UNIQUE
if both this and previous flag are truc successive ‘outs’ of the same item will not be displayed (defaults to T).
, 5ELF-FAST
if true the Debugger will not stop when entering a level with an object which EVALs to itself (e.g. ATOMs,
Fikes, STRINGS). The default is T. ‘The display will be:
n> object
.FORM-FAST
if true the Lebugger will not stop when entering a level with any of the ‘short’ FORMs (e.g. <>, . FOO, , BAR,
"ANY THING). Whe default is T. The display will be:
a: FOO = /val
Any of these flags can be SETGed by you to tailor the Debugger to your own tastes.
3.6. Execution Tracing
The "TRACE" PACKAGE provides a facility for observing the arguments and returned values of selected
FUNCTIONS and RSUBRs. It is possible to print the arguments on entry to the function, print the value
returned, and to break on entry to and exit from the function. All actions may be performed cunditionally.
Tu load TRACE, type
<USE "TRACE™> .
3.6.1. Using TRACE
TRACE is invoked by
<TRACE what options>
what is cither an ATOM or a LIST of ATOMs, naming the things to be traced. These may include SUBRs,
FUNCTIONs, and RSUBRs: however, anything which is traced must EVAL all of its arguments. options
specifies the behavior of TRACE with respect to the specified function. There are five switches, as follows:
IN-BREAK
means break (cause a Mint. ERROR) before culling the function. Normally off.
Ihe One-step Debugger 35

---

<!-- page 50 -->

=
The MID. Programming Environment 4§
IN-PRINT
means & function arguments on entry. Normally on.
OUT-PRINT .
means & function value on exit. Nunnally on.
OUT-BREAK
break after executing the function call. Normally off,
VERBOSE
means & the arguments to the function onc per line. ‘This is useful if the arguments are long. Normally off.
‘To cause a given option to be unconditionally on, include its name (an ATOM) in the wprions TUPLE. To
cause an option to be unconditionally off, include a two-clement LTST, composed of the option name and a
FALSE. If the second clement of the LIST is neither FALSE nor an ATOM, it will be EVALed cach time
TRACE examines the setting of the given option for the function. ‘This allows conditional breakpoints, for
cxample,
Thus:
<TRACE FOO (OUT-PRINT <>)>
will cause FOO's arguments to be printed on entry, but the value will not be printed.
<TRACE FOO (OUT-PRINT '<G? <TIME> 4.0>)>
will cause printing of the value after four seconds of cpu time have been used. Printing of the arguments will
uccur each time FOO is called.
UNTRACE turns off tracing of the specified functions:
SUNTRACE what:atom-or-list>
What defaults toa LIST of all functions which have been traced.
3.6.2. Understanding TRACE
TRACE works by CHTYPEing the specified functions to new types which have an APPLYTYPE associated
with them. This means that one cannot trace calls to RSUBRs or RSUBR-ENTRYs which are already linked.
In addition, it means that UNTRACE must be used to get the old value back. ‘To determine the status of a
function with respect to tracing, say
<GET applicable TRACE: .
this returns FALSE if applicable is not traced; otherwise, it returns an object which describes the scitings of
the various options. The object hasa PRINTTYPE which associates the name of each option with its setting:
3.6 Execution ‘Tracing

---

<!-- page 51 -->

46 The MIDE. Programming Fnvironment
<GET ,FOO TRACE>$
FOO
IN-BREAK: #FALSE ()
IN-PRINT: T
QUT-PRINT: <G? <TIME> 4,0>
OUT-BREAK: #FALSE ()
VERBOSE: #FALSE ()
Individual settings for a particular function may be changed by PUTting into this structure:
<PUT <GET ,FOO TRACE> , IN-BREAK T> |
causes a break whenever FOO is called.
3.7. Monitors

A common problem in debugging is the mysterious ‘clobbering’ of same value or element of a data
“nicture. Mb! has imbedded in it 4 mechanism for triggering interrupts on references, cither for reading or
writing, lo values of variables and clements of structures.

‘The "MONITOR" PACKAGE is designed to be a readily aceessible user interface to these "READ" and
"WRITE" interrupts in the MbI. interpreter.

To obtain "MONITOR",

<USE "MONITOR">

There are three basic kinds of ‘things’ which can be monitored: values of ATOMs, clements of
STRUCTUREDs (the TYPE of the element is not important), and ASSOCIATIONs.

For ATOMs, the LVAL or the GVAL may be monitored, If the LVAL is to be monitored, tne ATOM must be
ASSIGNED?. lor the GVAL, the ATOM must be GBOUND?. If these conditions cannot be met, a monitor
cannot be generated.

For STRUCTUREDs. the monitor is on the nth clement, where n is specified when the monitor is created.
Remember, the monitor is on a slot of the STRUCTURED, not on the contents of that slot!

For ASSOC LATIONS. the monitor is on the association itself.

3.7.1. Monitor Internals

This section expands on the discussion of monitors in the MDL. document itself [3].

Mini. defines two types of monitors: Read and Write. These are implemented in the language by two
Execution Tracing 3.6

---

<!-- page 52 -->

_—

he MDI. Programming Environment 4]
intermupis, READ!-INTERRUPTS and WRITE! -INTERRUPTS, respectively. In addition, the "MONITOR"
PACKAGE can allow read-writc monitors. The "MONITOR" PACKAGE is at base a set of functions to create
and handle these interrupts. A monitor is triggered in the following cases:
Read monitor:

For LVALs -- via LVAL

For GVALS == via GVAL

For STRUCTUREDs -- via NTH

For ASSOCIATIONs -- viaGET and GETPROP
Write monitor:

For LVALs -- via SET or "AUX" bindings

For GVALSs -- via SETG

l-or STRUCTUREDs -- via PUT, SUBSTRUC

For ASSOCIATIONs -- viu PUT and PUTPROP

Nate that PUTRESTs of LISTs which may alter the wth clement of a LIST, do not access the old ath
clement of the LIST and therefore do not cause a write monitor to trigger.

Internally, MDI. performs monitoring on LOCATIVEs to STRUCTUREDs. In fact, LVAL and GVAL are
really pointers to an internal structure. ‘This need not concern the user except in the case of LVALs of ATOMs.
In this case. MDI. will monitor a LOCATIVE to shat (exactly that unique) binding of the ATOM. When that
binding becomes invalid, or more precisely,

CNOT <LEGAL? Jocative>>

a function in the "MONITOR" PACKAGE will make the monitor vanish. [llegal monitors print as
#MONITOR [ILLEGAL ] (if you ever get a pointer to one}. Remember that if you want to monitor the LVAL
of an ATOM bound in a FUNCTION (or PROG, ctc.), you must create a new monitor cach time, as a new
binding is created cach time. One way to do this is to edit into the FUNCTION acall to MONITOR (sce below)
after the ATOM becomes ASSIGNED?. Fortunately, EDIT (see section 3.2.2.9) has commands to do exactly
that.

3.7.2. Creating MONITORS

Creation of all monitors is done through a call to MONITOR (which returns an object of TYPE MONITOR),
as follows:

37 Monitors
i ae

---

<!-- page 53 -->

43 the MII. Programming Environment
<MONITOR sype;siring
object
where ;
predicate
lodo:tuple >
where:
nipe isane of "READ", "WRITE", or "RW". |
1
object is either an ATOM or a STRUCTURED, or an ASSOCIATION item.
where ig cither LVAL or GVAL (if object is an ATOM) or a FIX, (if object is a STRUCTURED), or an
ASSOCIATION INDICATOR.
predicate is something which is EVALed to determine whether the monitor 1s to be triggered: this defaults to
rT The "MONITOR" PACKAGE defines three variables which can be referenced in the test:
OLOVAL is the old value of the object monitored.
NEWVAL is the new value of the object monitored, |
MONOBJ is the object monitored (ATOM or STRUCTURED).
Here valwe means LVAL, GVAL, or clement. Obviously, NEWVAL is not set for "READ" monitors.
‘odo is any number of things to be EVALed and PRINTed when the monitor is triggered.
Note that predicate and fodo are identical to the analogous arguments of the ED IT 8K command.
3.7.3. Monitor Events
When a monitor is triggered, the following is printed (remember the predicate \s evaluated before this),
and then LISTEN iscalled. To continue, <ERRET T>.
Read:
**READ of where of objeci**
Value: oldval
todol = resultl
todo? = result2
Write:
Monitors i]

---

<!-- page 54 -->

———
‘The MID. Programming Environment 49
**WRITE of where of object**
Old value: oldval
New value: newval :
todo! = result]
lodo2 = resuli2
A slightly different first line format is used for associations.
3.7.4. Killing Monitors
Killing a MONITOR is accomplished by calling KILL-MONTTOR as follows:
<KILL-MONITOR mignitor?
or
<KILL-MONITOR pipe object where>
In the latter case, type, object, and where arc as given in the original call to MONITOR.
To kill all MONITORS, use
<KILL-ALL-MONITORS>.
3.7.5. Other Monitor Routines
<MONOB) smonitor>
returns the objec! monitored.
<MONSPEC smronitor>
returns the where of the MONITOR,
<CLEAN-MONITORS>
flushes invalid MONITORs from the MONITOR LIST. ‘This is done internally and need not be called
routinely,
»>MONITORS
isa LIST of all current MONTTORs.
3.7.6. What You Can’t Do with Monitors
You can't monitor the LVAL of something BOUND? but not ASSIGNED?. F.g.,
37 Monitors

---

<!-- page 55 -->

50 lhe MDL. Programming Environment
<DEFINE WRONG ("AUX" BAR)
MONITOR "READ" BAR LVAL>
cote 2
You can't expect compiled cade tu cause monitors to be triggered. Naturally, you can’t place monitors in
compiled code; however, a compiled reference to a monitored ATOM will not usually cause the monitor to
trigger cither.
3.8. FINDATOM |
‘The "FINDATOM" PACKAGE is intended to reduce the problems caused by multiple OBLISTs and
lenethy ATOM names in MDL. [it allows one to find all ATOMs whose PNAMEs match some specification, which |
need not be exact: in addition, one may place constraints on the values of the ATOMs found. |
F INDATOM is invoked as:
<FINDATOM speesir:siring
searchilist
constraints .
oulobl:list>
specsir is a STRING describing the PNAMEs of the ATOMs one wishes w find. ‘Three special characters are
recognized in this S1RING:
*: matches anything, including an empty string
=: matches any single character
tQ: quotes the following character
Search strings may be an arbitrary concatenation of normal and special characters, For example:
"*SOM*": matches any ATOM containing "SDM" anywhere in its PNAME.
"6=SOM*"-: matches any ATOM containing "SOM" in its PNAME, provided that at least one character
precedes the "SOM".
"+Q*": matches any ATOM with PNAME "*",
"e": matches any ATOM.
If tQ is the only special character in the string, it need not be quoted: “tQ" searches for ATOMs with
PNAME "tQ",
searchlist specifies the OBLISTs to scarch. Possible values are:
#FALSE (): search all OBLISTsin .OBLIST
Monitors |

---

<!-- page 56 -->

The MIDI. Programming Environment 5
< WFALSE (oblists-ur-forms): scarch all but the OBLISTs specified, ;
ablist. search only this OBLIST,
list-of-oblists: search only the OBLISTs in this list,
else. scarch all OBLISTs. This is the default.
consiramts is a TUPLE describing the value of each ATOM found. It may consist of any number of valid TYPE
names, along with arbitrary structures and the following special objects:
T: if present, overrides any other constraints: if no other constraints are specificd, this is assumed, Any
ATOM matching specsir will be accepted.
ANY: overrides any constraint other than T. Any ATOM matching specsir which has a value (cither GVAL
or LVAL) will be accepted,
<>: any ATOM which has no value will be aceepted. Note that giving both ANY and <> is equivalent to
giving T.
LINK: any LINK will be accepted.
If other constraints are provided, they work as follows: all valid TYPE names given (ones for whom
f VALID-TYPE? returns T) are stored in a structure: when a value is encountered. its TYPE is MEMOQed
on this structure. If the ATOM does not succeed here. it is next checked against the ‘arbitrary
. structures.”
Anything in constraints which is neither one of the above ‘special objects’ nor a valid type is treated as a
DECL specification. All such objects are put in a FORM starting with OR, which has the effect of
gencrating a single DECL specification. When a value is found, DECI? is called with the value as its
first argument and the generated FORM as its second. If DECL? returms T, meaning that the FORM is
valid as a DECL for the VALUE, the ATOM is accepted.
Examples:
ATOM FALSE '<LIST [REST FIX]>
specifics that any ATOM accepted must have cither a GVAL or an LVAL which is of type ATOM or
FALSE, or which isa LIST of FIXes.
'<OR ATOM FALSE> '<LIST [REST OBLIST]>
specifics that any ATOM accepted must match the DECL
SOR <OR ATOM FALSE> <LIST [REST OBLIST]>>
outobl, if present, is a LIST of OBLISTs which is the LVAL of OBLIST when FINDATOM prints things. ‘hus,
one may force all ATOMs to be printed with full trailers by providing an empty LIST here. ‘The fast
argument given to FINDATOM, provided itis a LIST, is assumed to be ourobl,
FINDATOM prints the name of cach ATOM it accepts, followed by the STRING "Gassigned" and the
type of GVAL if the ATOM has one; this will be followed by the STRING "Assigned" and the type of the
3.8 FINDATOM

---

<!-- page 57 -->

52 . The MIDI. Programming Environment
LVAL if the ATOM has one. [t prints the number of ATOMs found when it finishes,
3.9. "PINFO"
"PINFO" ts an informational PACKAGE. It is used to examine the OBLISTs of the PACKAGES loaded into |
an MDI. There are two major entries in PINFO. |
<PCK-INFO package:siring |
internal?:boolean>
Both arguments to PCK-INFO are optional. If neither argument is given, the names of the PACKAGES loaded |
into the Midt. are listed. Ifa package is given, the contents of the package's ENTRY OBLIST are listed, as weil
as information about the VALUE of cach ENTRY. If jnernal?is provided and non-FALSE the contents of the
internal OBLIST are also listed. PCK- INFO prints an error message if package is not loaded. |
SPCK-USES package:string> i
lists the names of PACKAGEs USEd by package or returns a FALSE if package is not loaded.
3.10. Debugging in a Run-time Environment
A fairly common occurrence when running ‘debugged’ code is to find that if was not after all completely
debugged. It is useful to be able tw load interpreted versions of some FUNCTIONs in a PACKAGE into the
compiled environment for debugging. "DFL*. "ROFL", and "UNLINK" are PACKAGES written to simplify
this procedure,
3.10.4. DFL
The "DFL" (‘Debugging Fload’) PACKAGE is a set of routines for loading and dumping of small numbers
of FUNCT IONs from a larger file. It is useful in debugging already running systems, or ones which have not
been GROUP-LOADed. To get "DFL"
“USE "“DFL">
‘The main entry of the "DFL" PACKAGE is DFL:
SDFL fiene-names file-name:siring unlink?:boolean>
where all arguments are optional and
fune-names is the name(s) of the DEF INEd FUNCT TON(s) to be obtained from this file. It may be an ATOM, a
STRING, of a structure of ATOMs or STRINGs: if ATOMs are given, their SPNAMEs are used. ‘Ihe default is
the argument last given to DFL or RDFL.
file-name is the file to obtain the FUNCT ION(s) from. ‘The default is the last file DF Led or RDFLed. An ATOM
may be given, in which case its SPNAME is uscd for the first file name.
unlink? \f this is true, and if one or more of the values replaced by the DFLed FUNCTIONs were RSUBRs or
FINDATOM 38

---

<!-- page 58 -->

The MIL. Programming Environment 53
=
oe
= RSUBR-ENTRYs, the reference VECTORs of all RSUBRs, including pure ones, will be scarched for
rs occurrences of the old value; such occurrences will be replaced by the ATOM. ‘This is the inverse of
ma RSUBR-LINKing. Pure structures will be unpurified: this docs not change their address in core, but
= simply makes the page they live in read/write.

In the normal case, if an RSUBR or RSUBR-ENTRY is being replaced, unlinking will occur automatically in
garbage-callector space only if RSUBR-LINK is T. Also, remember that unlinking is not the same as
substituting: only RSUBRs stored at top level in reference VECTORs are found: if the old value itself was ina

; structure (such as a dispatch table), it will not be replaced.
3.10.2. RDFL
1 ROFL ts similir to DFL but is for reloading RSUBRs rather than FUNCTIONs. RDFL is contained in the
PACKAGE "ROFL".
CRDFL func-names file-name unlink? ghie?>
= ‘The first three arguments are us for DFL. The only difference between RDFL and DFL (barring the effect of
the fourth argument) is that ROFL searches in the file for"<SETG ‘rather than *¢DEFINE °.
4 glue? If non-FALSE, RDFL will READ and EVAL the next object in the file following cach RSUBR read. This
: will in the normal case obtain the “glue bits’ for the RSUBR (see section 6.1), ‘The default for glue? is
4 <AND <ASSIGNED? GLUE!- > .GLUE!- >
: This is the FORM uscd in NBIN files to determine whether glue bits should be kept,
a Note that RDFL will work to reload any SETGed object, not just RSUBRs.
J RDFLing an RSUBR-ENTRY docs not work and may well be fatal: you must RDFL the RSUBR in which
sl the RSUBR-ENTRY is an entry, as well.
3.10.3. UN-DFL
UN-DFL is for writing out DF Led FUNCT IONs after EDITing.
<UN-DFL atoms filnam force?>
atoms 1s an ATOM or a list of ATOMs, which will be UN-DF Led. ‘he FUNCT IONs defined must all be from the
same file, or UN-DFL will not work. UN-DFL can only UN-DFL things which were previously loaded by
DFL.
filnam The default is the file the ATOMs originally came from.
force? Normally, UN-DFL will object if there is a versiun between the file the FUNCTIONS came from and the
file which UN-DFL will create: it thinks it will likely destroy useful information. Providing an ATOM here
causes this scruple to be ignored. It is almost always unwise to do so, For cxample:
3.10 Debugging in a Run-time Environment

---

<!-- page 59 -->

4 the MIDI. Programming Environment
DFL (FOO BAR)> <UN-DFL FOO> <UN-DFL BAR?
will cause UN-DFL to fail. Moral: DFL and UN-DFL your FUNCT IONs together.
|
|
3.10.4. UNLINK
The "UNLINK" PACKAGE contains three entrics: UNLINK, PURE?, and UNPURIFY. UNLINK is
sometimes called by DFL; PURE? and UNPURTFY are good ways to I*kuratively defeat the sufety ‘interlock’ of
MDI.
UNLINK is used to unlink RSUBRs after they have been linked. (Sec the discussion of RSUBR-LINK in
[3)).
SUNLINK atoms pure?>
atoms is alist of the ATOMs to be unlinked, or a FALSE, meaning unlink every RSUBR in the Mp1, of a
gruup-name, meaning unlink calls to all FUNCT TONs and RSUBRs in the group.
pure? is optional and defaults to FALSE, but if true, even pure RSUBRs will be searched. UNLINK
examines all the OBLISTs in the MDI, looking for RSUBRs; if an RSUBR exists only in a structure, and not at j
top level in any RSUBR's reference VECTOR, it will not be found.
CUNPURIFY pure-ubjectsany>
PURE? takes an object and determines if the right half of the value word is greater than the number :
contained in the MDL location PURBOT, which is the lowest pure location in MDL. Ergo, ‘Is the object I gave
you pure?’ Itis only meaningful for structures.
<UNPURIFY pure-object:any>
UNPURIFY takes a single argument, which must be of PRIMTYPE VECTOR or UVECTOR (i.c., it must have
an AOBJN pointer for its value word). It causes the pages in which that object lives to became impure, and
returns [.
lccause there is no way on I'l'S to make a read-only page an impure page directly, the following algorithm
is used by UNPURIFY:
|. Is the object pure, according to PURE? If not, leave.
2, ls UNPURIFY-PAGE! -IUNLINK GASSIGNED? If not, get a page from the interpreter, and SETG
the aforementioned ATOM to its number. [.c., the page is more or less permanently taken for use
uf UNPURIFY.
}. For each page occupied by the object: a) If the page is already impure, do nothing: b) otherwise,
Debugging ina Run-time Environment 3.10

---

<!-- page 60 -->

¥ The MIDI. Programming Environment ° 33
: map the page on top of UNPURIFY-PAGE: c) create a new, impure page where the old page was.
‘ d) copy the contents of UNPURIFY-PAGE back to the old, now impure page.
= ‘Thus, no pointers are changed: as far as M11. is concerned, in fact, nothing has changed. ‘The unpurified
= pages are still pure, according to Its page map. However, you may freely change the unpurified object.

If your change to the newly unpurified object consists of PUTing a pointer into garbage-collected space
into the object, you may lose completely unless the pointer points to a frozen object. The MDI. garbage
collector docs nuf examine unpurified objects. UNLINK can only use UNPURIFY because all ATOMs
referenced by pure RSUBRs are indeed frozen.

For the above reason, use of UNPURIFY is not recommended for the general user,

3.11. CRITIC

"CRITIC" is a PACKAGE designed to aid the user in debugging (and perhaps increasing the efficiency of)
his programs. It accumulates and prints ina readable format information about the interactions of the various
FUNCT IONs (and LVALs and GVALS) in a group. Jt also warns the user about various conditions it considers
to be cither non-optimal or erroneous, such as incorrect use of SPECIAL, forgetting to QUOTE some structure,

and so on. Like most critics, it is sometimes wrong, but it tries to perform a useful service. Tu load
"CRITIC" say
SUSE "CRITIC™>
There are two major entries, one of which prints more information than the other.
CRITIC group-name
vutput-file>
where grouwp-name is the ATOM returned by a GROUP-LOAD, and the optional ow/pui-file is a STRING giving
the name of the file to output to (by default with second file name "CRITIC*). This can also be a CHANNEL
if you are planning to do several CRITICS into one file. CRITIC prints information about intcractions
among the FUNCT IONs in a group (as described below).
<CRITIC-NOTES group-name
oulput-file>
is similar but only prints ‘errors’ and ‘warnings’ -- things that might be problems with the FUNCTIONs in the
group.
The output format (for cach FUNCT IOW and for the group as a whole) is as follows:
Junction (object number of function in group)
Called-by: a list of all the functions which call function
3.10 Debugging ina Run-time Environment
' Ln =

---

<!-- page 61 -->

36 (he MIDI. Programming Environment |
Calls:a list of all the functions called by function |
SETG: external glubals SETGed by function |
GVAL: external globals referenced by function
SET: external variables SET by function
LVAL: external variables referenced by fiunetion
SPECIAL: variables declared’ SPECIAL by function
USE-DATUM: DATUMs used by function

The above table is printed by CRITIC but not by CRITIC-NOTES. ‘Extemal’ as used above means
"External to fanetion’.
CRITIC-NOTES and CRITIC both print information about possible defects or errors in cach FUNCTION.
‘These can be any or all of the following (explanations follow where needed).
3.11.1. Global problems with the Group
FLOAD in file.
‘This is pretty minor: FLOADs at top level are discouraged if you can avoid them. )
BLOCK or ENDBLOCK at top level in PACKAGE.
PACKAGEs should not have to resort to this.
agiom-nane: MANIFESTed structure.
The ATOM given is a structure but was MANIFESTed. Since a MANIFEST is copied within the reference
VECTOR of any RSUBR that uses it, it is usually nota good idea..
ENTRYS not bound, assumed locals: atomr-list
The ATOMs given were made ENTRYs in the PACKAGE, but were not bound, so CRITIC has assumed they
are locals, for lack of something better to do.
Packages USEd but never referenced: package-names
These PACKAGES were in USE statements but no ATOM was ever found which fell on their OBLISTs.
‘There will sometimes be incorrect entries in this list if you USE a PACKAGE which sets up a funny ENTRY
OBLIST (RPACKAGES included) or no OBLISTs atall.
Internal functions unused: alonriist
‘These are FUNCT LONs DEFINEd but apparently never referenced and not entries. There will sometimes
be incorrect entries in this list if you have FUNCTIONs invoked only by funny dispatching mcthods, such as
CRITIC 311

---

<!-- page 62 -->

‘The MID. Programming Environment 57
: APPLYing or EVALing an clement of a structure.
Internal globals unused: avonrlist .
ATOMs SETGed at top level but never referenced.
Internal manifests unused: alom-lisi
ATOMs SETGed and MANIFESTcd at top level but never referenced.
3.11.2. Parameter list problems
ATOM afonr-name used twice in parameter list.
‘The ATOM named was bound twice in the same parameter LIST within the FUNCTION. Mbt doesn't
worry about this, but you might.
Untasteful re-use of ATOM afonr-name in ROOT.
An ATOM was bound which happened to be in the ROOT OBLIST and happened to have a GVAL that is 4
SUBR or FSUBR. This is repurted because the ATOM will have to be unpurified, which is expensive,
"BIND" illegally located.
| A “BIND” was found other than at the beginning of a parameter LIST.
"CALL"/"ARGS" illegally located.
A "CALL" or "ARGS" was found after the "AUX" in a parameter LIST. |
"OPTIONAL" illegally located.
"OPTIONAL" was found after "AUX" in a parameter LIST.
"TUPLE" illegally located.
"TUPLE" was found after "AUX" in a parameter LIST,
aiom "AUX" illegally QUOTEd.
The ATOM named was given as a quoted argument in the "AUX" part of the parameter LIST.
External locals set but unbound and unDECLed: atonrlisi
External locals set but unbound: atonn-lisi
Two different classes of hacking an external local. In both cases it means that the ATOMs did not appear to
3.1] CRITIC

---

<!-- page 63 -->

I
38 The MO 1. Programming Environment
be improperly SPEC TALed, since no one bound them higher in the call tree (or at top level). ‘These are most |
ulten indications of misspelling or forgetti ng tO put a temporary in the parameter LIST,
External locals used but unbound and unDECLad: arom-lisy
External locals used but unbound: atom-list
A reference to an external local which was not bound anywhere is probably a misspelling of a SPECIAL
bound elsewhere or the result of forgetting to put the ATOMs in the FUNCTION's parameter LIST.
External locals set but unDECLed: atomn-list
External locals used but UNDECLed: atom-list
An external used but not DECLed usually means that the cumpiler will produce poorer code,
3.11.3. Unused ATOMs
Argument unused: atont-lisi
The arguments listed were never referenced.
Unused: atom-lisi ;
The ATOMs listed were bound at top level of the FUNCT ION and never referenced.
Unused in PROG: atom-lisy
Similar to the above, but the ATOMs were bound within a PROG.
Unused in REPEAT: avonrlist
Similar to the above, but the ATOMs were bound within a REPEAT.
Unused in FUNCTION: atom-jisy
Similar to the above, but the ATOMs were bound within a nameless FUNCTION, such as the second
argumcnt to a MAPF /MAPR,
Unused SPECIALS: atonrlisy
‘The same as above (including ... im FUNCTION’. cle.), except that the ATOM was SPECTAL. This
message results from really looking down the call tree, so it is more accurate about this problem than the ;
compiler, which only looks at the FUNCTION in which the ATOM is bound.
CRITIC 3.11
&

---

<!-- page 64 -->

= ‘The MIDI. Programming Environment 59
= 3.11.4. Function calling errors
: Calls undefined function atom. :
: The FUNCTION calls an undefined FUNCTION (undefined at the time CRIT IC ran).
Calls fuiction with too few arguments.
Calls function with too many arguments.
External FUNCTION function
The FUNCTION named is called but duesn't seem to fall on any Of the OBLISTs associated with the group.
3.11.5. SPECIAL/UNSPECIAL problems
| SPECIALS never used as SPECIALS: «atomelisi
The ATOMs were made SPECTAL but never used outside the FUNCTION in which they were bound.
aionr-name is unused or should be SPECIAL.
a A very specific error which means that the ATOM given (always one of INCHAN. OUTCHAN, or OBLIST)
br was bound but never referenced within the FUNCTION, and was not SPECIAL: [ither you bound it for
Et effect and forgot to SPECIAL it, or you didn’t need to bind it.
Ue aieom unbound in paths:  path-list
[f the FUNCTION is called by one of the paths given, the atom will be unbound. A path is just a list of calls
CRITIC has found are pussible, such as (FOO BAR BLECH), meaning “FOO is called by BAR which is called
| by BLECH’.
The ATOM afom used in jen! should be special in fen?2.
This note will appear with both FUNCTIONs mentioned. It means that afum is referenced in Jen/ and the
nearest FUNCTION that binds it and calls down to fen/ is fen2.
3.11.6. DECLing problems
RSUBR has no DECL.
FUNCTION has no DECL.
Parameters not DECLed: aiwm-iisy
The ATOMs given were bound but not DECLed in the parameter list of a FUNCT ION, PROG, or REPEAT.
kay CRITIC
ee '

---

<!-- page 65 -->

60 lhe MID. Programming Environment |
i
No DECL in DECL for: atom-list |
‘The ATOMs in the afom-/ist given had no associated declarations,
NEWTYPE not DECLed: fype-name
A NEWTYPE of a structured type was made but no DECL argument was included. In a structured
NEWTYPE. including a DECL of the interior can greatly increase the efficiency of compiled code.
Illegal DECL: afonrlist decl reason
The DECL pair given had illegal syntax for the reason given. ‘These can include:
"Not a legal type": Anobject appeared ina DECL that was notan ATOM, FORM, or SEGMENT.
"Type-name not a type: afta": Something other than atype-name or special symbol (such as ANY)
appeared where a type was expected. This is sometimes caused by not having your environment
completely set up when CRITIC is run.
"FORM/SEGMENT too short": A FORM/SEGMENT construction of only one clement was found.
"SPECIAL/UNSPECIAL with three or more elements”
"Bad PRIMTYPE type": The type given in a PRIMTYPE was .:ot a type-name.
"PRIMTYPE with three or more elements”
"Bad type of structured type”: The type-name given as the type of a structured type was not a
type. For cxampic, <FOO FIX> where FOO is not atype.
"Bad BYTES specification”: A BYTES spccification was not of the form <BYTES jix fix>, or the
byte sinc was greater than 4.
"BYTES DECL too short”: A BYTES construction of only one clement was encountered.
"BYTES DECL too long": A BYTES construction of more than three clements was encountered.
"VECTOR in OR specification”: An NTH/REST/OPT construction was found at top level of an OR.
"Nth/REST/OPT too short": A onc-cicment NTH/REST/OPT.
"Only REST or OPT may follow OPT": Something other than a REST or OPT was found after an
OPT. ;
"REST must terminate DECL": Something was found — REST in the DECL.
CRITIC 311

---

<!-- page 66 -->

The MDL. Programming Environment ~ 61
3.11.7. Miscellaneous
Possibly should be QUOTEd: sfruciure.

‘The structure given will be =? to itself iF EVALed. CRITIC lists these under the assumption that you
might have forgotten to QUOTE a structure that should have been. It says “possibly” because you obviously
want to build new structure sometimes. One way to do this without offending CRITIC is to build new
structure with explicit calls to LIST, VECTOR, etc.

3.12. Program Environments
‘The ENV PACKAGE makes it easier to load programms inte different environments. Itallows certain actions
tw be taken during loading only if'a given ‘feature’ is present. E NV has three ENTRYs, and is preloaded,
<FEATURES features: tuple>
If given no arguments, FEATURES returns the current feature LIST. If its first argument is nota FALSE, the
arguments are added to the feature LIST. if the first argument is FALSE, the remaining arguments are
removed from the feature LIST. ‘Thus,
<FEATURES “COMPILER">
says that we are currently in a compiler. All of the ‘feature’ arguments may be cither STRINGs or ATOMs,
internally features are stored as STRINGs to avoid OBLIST problems.
CFEATURE? features: tuple>
returns T if any of its arguments is on the feature LIST.
CEVAL-WHEN Jeatures
consequences: tuple>
uses the first argument w decide whether to evaluate the remaining arguments.
features specifies which feature(s) to look for. Tt may be a single feature or a LIST of features. In the latter
case, if the first clement is a FALSE, what is checked for is the absence of the features listed. Note that this
argument is often a LIST created out of arguments to F EATURE?.
consequences are things to be evaluated only if the features ure present (or absent, in the FALSE case).
For example,
<EVAL-WHEN GLUE <SETG FOO 12)

would perform the SETG only if it's evaluated in a GLUE (or some other environment defining that feature).

<EVAL-WHEN (<> COMPILER) <SETG BAR 2>>

would not perform the SETG in the compiler environment

Unfortunately, the ENV PACKAGE is a relatively recent innovation, and so many programs do not set up
appropriate environments.
3.1] CRITIC

---

<!-- page 67 -->

ll
62 ‘The MIL. Programming environment |
4.0

---

<!-- page 68 -->

wr
The MID. Programming Environment 63
4. The Library System
A coherent unified library system serves to: facilitate the sharing of algorithms and data by imposing a
discipline appropriate for the particular environment. The MDL [ibrary System provides:
— A uniform access method for referring to functions and data outside of the current lngical group;
— Lexical blocking, climinating difficulties arising from overlap of names between different logical
groups;
— Automatic loading of functions for the user who knows only the name of the function which ts
wanted:
— A facility wherehy functions which may be necessary only in unusual situations are loaded only in
the event that they are needed.

‘The Mp. Library System may be divided into distinct parts. ‘These are:

— ‘The Package System, the collection of routines used to provide lexical blocking for a logical group
(see section 2);

— The ‘explicit’ loading facility, the routines used to explicitly indicate that references are being

made to a particular logical group;

— The ‘implicit’ (or “dynamic’) loading facility, the machinery for automatically loading functions

when they are needed during console interaction.
4.1. Program Libraries

In the previous discussion of the Package System and USE (see section 2.3.2), we glossed over the
mechanism by which a PACKAGE is loaded when another PACKAGE (or the user at his terminal) refers to it.
We will now give the details.

There are two types of loading common in MDI. programming: ‘explicit’ loading, such as USE may
initiate, and ‘implicit’ or ‘dynamic’ loading, initiated by attempting to call or examine a function that is not
currently loaded.

In the case of ‘explicit’ loading, it is necessary somehow to map the name of a PACKAGE into a file name
which contains the body of that PACKAGE. ‘Ihe mechanism for doing so must be flexible enough to allow
both ‘installed’ programs (those that have been debugged and submitted to the library) and developmental
programs to be loaded, It must also be tailorable for special needs, such as libraries for specific systems and
personal librarics for individual users.

4.0

---

<!-- page 69 -->

64 ‘The MI. Programming Environment
In the case of ‘implicit’ loading, the further mapping from the specific ENTRY of a PACKAGE referenced to |
the PACKAGE itself must be performed. It must deal with the case of two or more PACKAGEs cach containing
an ENTRY with the same PNAME. |
For programs that are ‘public’ or ‘installed’, both of these mappings are perfurmed by a library, A library
is a file which contains pointers between the names of ENTRYs of PACKAGEs and the PACKAGEs containing
them, and from PACKAGE and DATUM names to the files containing them,
The standard library is named LIBMUD and lives on a directory named LIBMUD (on ITS) or MDLLIB (on
Tenex/Tops-20), but other libraries, personal or special purpose, may also exist; the mechanisms for creating
and maintaining them are the same in both cases,
4.1.1. Library Searching
When a PACKAGE is USEd, Mnt. first checks to see if the PACKAGE ts already loaded, by looking up the
PACKAGE name on the PACKAGE OBLIST. If the PACKAGE is not yet loaded, MDI. must search for the file |
containing the body of the PACKAGE.
When MDL searches, it does so under the direction of a search path stored as the LVAL of the ATOM
L-SEARCH-PATH. This LVAL is a LIST, cach clement of which specifics ‘a place to look’ for the PACKAGE.
These clements may be:
* file- name”
A STRING refers to a library file; "LIBMUD;LIBSMUD” for cxample.
CJ
An empty VECTOR refers to the <SNAME> directory. ‘Ihe directory will be searched for files whose names are
the name of the PACKAGE being loaded (truncated to six characters on ITS) and second names from the
LVAL of the ATOM L-SECOND-NAMES, which is a VECTOR of STRINGs which are possible second names for
the file.
[ dir:string-or-false]
A non-empty VECTOR specifics a directory. The first clement of the VECTOR gives the directory as a STRING
or a FALSE, the latter case meaning <SNAME>. If that is the only clement, L-SECOND-NAMES specifics the
file names to look for. If there are other clements, they should be STRINGs to use in place of
L-SECOND- MAME S.
A search path may consist of any number of such elements. The loader will cxamine them sequentially,
attempting to find the PACKAGE being loaded.
Program Libraries 41

---

<!-- page 70 -->

¥ ‘The MDI. Programming Environment 65
BF
£ ‘The initial LVAL of L-SEARCH-PATH (on ITS) is
3 ("LIBMUD" "“LIBMUD;LIBMUD" [] ["MBPROG"] ["MPROG" ">"])
t and on Tenex/TOPS-20, it is
2 ("LIBMUD" "<MOLLIB>LIBMUD” [ ] ["MDLLIB"])
| This instructs the loader to first search the user's personal library (if it exists), then the ‘public’ library. Next,
search the user's directory for a file whose first name is the PACKAGE name, and whose second name is
specified by L-SECOND-NAMES. If that fails, perform the same search on the library directory, and finally
(on ITS), look for a source version of the PACKAGE on the source directory.
The initial LVAL of L-SECOND-NAMES (on ITS) is
["FBIN" "GBIN" "NBIN" ">"]
and on Tenex/ TOPS-20, it is
[°FBIN” "GBIN" "NBIN" "MUD" |
‘Yo give a simple example of how this mechanism may be tailored for individual needs, consider a
programmer debugging a subsystem. If he wants his debugging versions of various PACKAGEs to be loaded
befure the installed versions, he CONSes a new clement onto L-SEARCH-PATH so that it contains
rf ({] “LIBMUD" "LIBMUD;LIBMUD" [] ["MBPROG"] ["MPROG" ">"])
V0) (assuming the files with his debugging versions are on the <SNAME> directory).
7
4.1.2. Dynamic Loading
To ease the use of “top level’ routines from the console, a feature is provided whereby the Library System
can loud a PACKAGE of functions automatically when one of the functions which is an ENTRY in that
PACKAGE is invoked by name. This facility is not available for use by other PACKAGEs of functions, which
must refer explicitly, via USE, to PACKAGEs which they require: while a human can resolve the difficulty of
possible multiple PACKAGEs with ENTRYs of the same name, a program cannot
When an error is gencrated because a FORM is evaluated, and the first clement of that FORM is an ATOM
which has no value, and the particular ATOM is in the INITIAL OBLIST, an error handler established by the
library System determines if there are any PACKAGEs in the current libraries which contain an ENTRY with
the same name as the PNAME of that ATOM. If there is one such PACKAGE, it is loaded, and the evaluation
which got the error is continued with the correct value. If there is more than one such PACKAGE, the possible
choices are displayed, the user is asked which is the desired PACKAGE, and it is loaded. If there are no
PACKAGEs with ENTRYs of the correct name, the error is not handled, and so it will fall into the standard
error mechanism. ‘This same procedure is also invoked when GVAL is applicd to an ATOM on the INITIAL
4] Program Libraries

---

<!-- page 71 -->

66 the MI3I. Programming Environment |

i
OBLIST and the ATOM has no value.
4.1.3. USE-DEFER

It is sometimes desirable to have available functions that are rarely invoked. but are nonetheless available.
(One example would be certain crror handling routines.)

The USE-DEFER function sets up the OBLIST path so that, when a reference is made to an ENTRY in the
specified file, the correct ATOM is found, but the PACKAGE is not actually lwaded at that time. When a
function at a later time tries ty call the function which is the value of one of the entries in this PACKAGE, the
whole PACKAGE will be automatically loaded. USE-DEFER has two constraints which USE does not. First, the
PACKAGE must be in one of the currently active libraries; it may not simply be a file as in the case of USE.
Second, no reference may be made to ATOMs which are entries but do not have values which are upplicable. In
other words, ATOMs which are entries because they are data (rather than functions) may not be referenced
when USE-DEFER is employed instead of USE.

Beciuse USE-DEFER utilizes the dynamic loader, which utilizes the ERROR interrupts, USE-DEFER will
not work in a demon or any other MDI program which sets up its own error handlers. All such MDL
programs should SETG the ATOM L-NO-DEFER wa non-FALSE, which (as explained previously) will cause
USE-DEFER to behave cxactly like USE. ‘Then, PACKAGEs containing a USE-DEFER can be used without
modification in demons and the like.

4.1.4. USE-TOTAL

USE-TOTAL is analogous to USE, but instead uf splicing in only the ENTRY OBLIST of the PACKAGE, it
additionally splices in the internal OBLIST. This is useful in some debugging situations, as it reduces the
number of trailers printed and also makes the internal identifiers of the PACKAGE more accessible,

4.1.5. Translations

It is occasionally useful to have more than one copy of a particular PACKAGE loaded at once. One
example that comes to mind is the case of debugging a debugging PACKAGE. ‘The Jibrary System contains a
mechanism for ‘translating’ a PACKAGE name into another one. More specifically, it is pussible to tell USE: ‘If
you ever load the PACKAGE named foo, pretend it was named bar instead.’ Note that this does not change the
searching and loading procedure described above, unly the names of the OBLI'STs and so on used to store the
ATOMs in the PACKAGE.

Program Libraries 4.1

---

<!-- page 72 -->

r
a ‘The MDI. Programming Environment * 67
1"
a “TRANSLATE olii:string new:string-or-false>
causes the PACKAGE old. when it is USEd, to behave as if it were named new. If new is FALSE. it means that
old should be loaded as though it were not a PACKAGE at all: its ATOMs will appear un the DEFAULT OBLIST
or<1 .OBLIST> (normally INITIAL).
SUNTRANSLATE old:string>
causes any translation of ofd to be removed.
<TRANSLATIONS>
lists all translations currently in existence,
»L-TRANSLATIONS
is a LIST containing all the translations.
4.1.6. The Library Data File

In addition to its ability to map between PACKAGEs, ENTRYs, and the files which contain them, the library
serves another purpose, Ifa user is compiling a function which USEs a given PACKAGE, that PACKAGE isnot
usually going to be run. All that is necessary is to examine the calling sequences of its functions, and make
sure that all ‘side-effects’ (such as the definition of new TYPEs) occur. If only these necessary parts of the

PACKAGE are loaded, a great saving of time and space is effected.

. The library data file provides a way of achieving this end. When a PACKAGE is added to the library, more
information than the list of ENTRYs and the file containing the PACKAGE is collected. In particular,
MANIFEST GVALs, NEWTYPE definitions, some MACROs, and RSUBR DECLs are stored, Since this is the
information used by the compiler, one can save a great deal of space and time by using information from the
library where possible.

If ,L-USE-DATFILE is truc, USE of a PACKAGE will load from the data file if possible. [tis impossible if
the PACKAGE has changed since the data file entry was created. In those cases, the PACKAGE itsclf is loaded
instead, If ,.L-ALWAYS-DATFILE is truc, an ERROR will result if the data file entry is outdated: one can
ERRET T to cause the real PACKAGE to be loaded.

USE-DATFILE is just like USE, except that it temporarily SETGs L-USE-DATFILE and
L-ALWAYS-DATFILE toT.

The data file contains, for cach PACKAGE, information for cach interesting ENTRY: MANIFEST GVALs,
NEWTYPE definitions, RSUBR DECLs, and MACROs. It also has, of course, the lists of ENTRYs and RENTRYs
needed by the dynamic loader. It docs not contain other structures, nor docs it contain functions. When a

4] Program Libraries

---

<!-- page 73 -->

68 [he MDI. Programming Environment |
PACKAGE is loaded from the data file, it is effectively USE-DEFERed: if you end up needing to run part of
the PACKAGE, it will be loaded dynamically.
Sume PACKAGES can not have data file entrics. Ifa PACKAGE defines MACROs that use data not stored in
the data file (iF the MACRO calls a FUNCTION, for cxample}, the PACKAGE will not get a data file entry: it
would normally end up being loaded from the file anyway.
It is possible for a data file entry two become obsolete (if a new version of a PACKAGE is created without the
library entry being updated). For this reason, the library is examined periodically for such entries and an
attempt is made to update the appropriate entries.
4.1.7. Run-time Switches |
There are a number of variables which may be set dynamically to tailor the Library System's performance.
.L-SEARCH-PATH |
as described above (see section 4.1.1) is a LIST specifying the libraries and directories to look in, and the files :
to look for when trying to luad a PACKAGE. This variable is used by USE, USE-DEFER, USE-DATUM, and the .
dynamic loader.
.L-SECOND-NAMES
as described above (see section 4.1.1) is a VECTOR of the second names of files to look for when attempting to
load a PACKAGE from a directory.
.L-NOLSY
[fthe GVAL of L-NOISY is non-FALSE, the names of PACKAGES and DATUMs are printed whenever they are
loaded, dynamically or otherwise. This feature may be turned off by SE TGing L-NOISY to #FALSE ().
L-NOTSY has an initial GVAL of T. |
,L-NO-MAGIC ;
Dynamic loading may be disabled by SETGing L-NO-MAGIC to a non-FALSE. L-NO-MAGIC has an initial
GVAL of'a FALSE.
,L-ALWAYS- INQUIRE
If the GVAL of L-ALWAYS-INQUIRE is non-FALSE, the dynamic luader will always ask the user before it :
loads anything. The GVAL of L-ALWAYS- INQUIRE is initially a FALSE.
,L-NO-DEFER |
If the GVAL of L-NO-DEFER is non-FALSE, USE-DEFER will work cxactly like USE. L-NO-DEFER is
initially SETGed to#FALSE ().
Program Libraries 4] |

---

<!-- page 74 -->

al The M11. Programming Environment 69
& 4.1.8. Library Utility Functions
= A number of functions exist which allow the user to examine libraries, list their contents, and retrieve their
= entrics. All of the functions below except L-PATH and L-OBL accept an optional STRING argument, a
7 library specification. If it is defaulted, they operate on the public library, specified by the string "LIBMUD;
LIBMUD" or "<MDOLLIB>LIBMUD".
<L-LOAD packoye:string library:string>
L-LOAD requires a STRING (the name of a PACKAGE or DATUM) and attempts to load it from Jibrary (if
f given) or the current libraries, as per L- SEARCH-PATH.,
r €L-FIND funetion-name:string library:string>
L-FIND requires a STRING (the name of an ENTRY), returning a UVECTOR of two-clement VECTORS of the
form:
[ package-in- which-fiunetion-exists:string
librarn- ir which- package exisis:string]
‘This finds all of the entries which have the same PNAME but are in different PACKAGES.
The remaining functions are in the PACKAGE "L", rather than in the PACKAGE "PKG". For cach of
E these, the optional /ibran’ argument is by default she library: that is, "LIBMUD:LIBMUD" or
Ass “€MOLLIB>LIBMUD".
fe, CL-FILE packaee:sring library:string>
re L-FILE requires a STRING (the name of a PACKAGE or DATUM) and returns a STRING which is the file
“ specification of the file, pointed to by the library, which contains the body of that PACKAGE ur DATUM,
<L-WHERE package:sirineg library:string>
L-WHERE is similar to L-FILE but returns a VECTOR of STRINGs which is the actual complete file .
specification of the file containing the PACKAGE (i.c., the ‘real’ slots in a CHANNEL open to the file).
€L=LISTE /ibrary:siring>
L-LISTE prints the names of all of the entries of all of the PACKAGES in the library.
<L-LISTP fibrary:siring>
L-LISTP prints the names of all of the PACKAGEs and DATUMs in the library.
€L-COUNTE /ibrary:string>
L-COUNTE returns a FIX, the number of entries defined by all of the PACKAGEs in the library.
<L-COUNTP Jibrary:string>
L-COUNTP returns a FIX, the number of PACKAGEs and DATUMs in the library.
4.1 Program Libraries

---

<!-- page 75 -->

70 ‘The MIL. Programming Environment
€L-LISTPE packaee-sring library:string>
L-LISTPE requires a STRING (the name of a PACKAGE) and prints the names of all of its entries.
<L-PATH>
L-PATH prints a list of the names of all of the OBLISTs in the user's current OBLIST path.
¢L-OBL afom>
L-OBL requires an ATOM and returns an ATOM, the name of the first ATOM’s OBLIST. L-OBL isin fact
<GET <OBLIST? afom> OBLIST>
4.1.9. Internal Library Functions
‘There are several internal functions used for searching librarics (which is, after all, all the Library System
ever does).
<PACKAGE-FIND package-siring [ibrary:string>
searches library for package. If there is no such PACKAGE or DATUM in Jibrary, it returns a FALSE.
Otherwise, it returns a STRING, which is the name of the file containing package.
CENTRY-FIND eniryestring-oratom libraryssiring>
searches /ibrary for PACKAGES containing entry. It returns a FALSE if there are none, otherwise a LIST some
multiple of four clements long, where each set of four clements describes a package containing an ENTRY
with that PNAME,. These clements are:
package: string is the PACKAGE being described.
file-name:siring 1s the file-name containing the package.
rpackage?:atonr-or-false indicates, if non-FALSE, that the package is in fact an RPACKAGE,
reniry?:atomr-or-false indicates, if non-FALSE, that the entry is an RENTRY.
CDEFER-FIND package:siring Iibrary:siring>
returns a FALSE if the PACKAGE or DATUM is not found, or a VECTOR of five elements describing the
PACKAGE, |
rpackage?:atom-or-jalse indicates, as above, whether the package is an RPACKAGE.
name:siring is the name of the package.
file-name:string is the file containing the package.
entries: list isa LIST of the PNAMEs of the ENTRYs of the package.
rentries:list isa LIST of the PNAMEs of the RENTRYs of the package.
Program Libraries 4.1

---

<!-- page 76 -->

¥

The MIDL Programming Environment 7]
This is all the information about the package that the library contains.
4.1.10. Library Maintenance

‘The PACKAGE called "LUP" contains functions used to modify libraries, and to add, update and delete
PACKAGEs and DATUMs, It should be noted that libraries do not contain the bodics of PACKAGEs and
DATUMs. Rather, they point to files which contain these.

<LUP-ACT Jibrary:string>
requires one argument, a library specification STRING, and activates the library so specified, If the library
doesn't exist, it is created. In order to protect the library from loss due to system or MDL crashes, activating a
library for modification copies the library data files and locks the library so that no one clse may modify it.
Modifications are made to the copies, which are renamed back over the originals only when the library is
explicitly deactivated. Obviously, PACKAGES added to a library aren't available, even to the person adding
them, until the library is deactivated,
<LUP-DCT>

deactivates the currently active library.

<LUP-ADD-PACK package-file:siring

update?:boolean

datfile-entry?:boolean>

package-file is a file specification of the file containing the body of the PACKAGE to be added.

LUP-ADD-PACK will find the PACKAGE statement within the file (or complain if it can’t).

update? is optional, and if non-FALSE, it allows the PACKAGE to update an older version of itself,
something which is not otherwise allowed. Note that, since the library points to the file which contains the
body of the PACKAGE. that file should not be deleted later, else the library won't be able to find it

datfile-entry? is by default T, but if it is FALSE, no entry will be created in the datfile for this PACKAGE.

Since datfile entries are generally useful only in the compiler (and similar environments), it doesn’t do much
good to have them for PACKAGEs that are only called from top level (c.¢., F INDATOM).

When adding a PACKAGE to the public library. the PACKAGE’s object file should be copied to the
appropriate library directory ("LIBRMn" on ITS, or "¢MDLLIB>" on ‘Tops-20) and the library pointed at
that copy of the file. If no library is activated when LUP-ADD-PACK nuns, it will activate "LIBMUD:
LIBMUD" or "<MDLLIB>LIBMUD".

4] Program Libraries

---

<!-- page 77 -->

n the MUI. Programming Environment
<LUP-ADD-DATUM mame:siring i
file-string
update?: boolean?
is analogous to LUP-ADD-PACK, adding a DATUM to the active library. LUP-ADD-DATUM requires two
STRING arguments, the name-of the DATUM and the specification of the file which contains the body of the
DATUM. LUP-ADD-DATUM will accept the same optional argument that LUP-ADD-PACK accepts, with the
same meaning and default. The same restrictions concerning the file «hich contains the DATUM also apply.
é<LUP-DEL package:string>
LUP-DEL requires onc STRING argument, the name of a PACKAGE or data sct. and deletes that PACKAGE or
DATUM from the currently active library. LUP-DEL docs not touch the file containing the body of the
PACKAGE or DATUM.
€LUP-MOVE package:siring file:string>
causes the file pointer of package to be changed to point to file. ‘Vhis is a faster operation than re-adding the
PACKAGE. and it is intended for situations in which an existing library file has been moved for some reason.
éLIB-GC Jibrarny:string>
garbage-collects the library in question, if this is required. Garbage-collection is occasionally useful since it
causes all the elements of cach hash bucket to live near each other in the library file, thus improving
performance during searches. It also allocates some free storage ir cach page of the file.
4.2. The Pure-mapping Library
‘The basic idea behind MDL. pure mapping is to separate out the code part of RSUBRs in compiled
programs. ‘The RSUBRs themselves are kept in a file known as an FBIN (sce 6.3). These RSUBRs do not
contain the code but instead point to a file which contains the code. This scheme has several advantages.
First, the code can be dynamically mapped in when needed. ‘This allows MDI. to use more code than will fit
in the virtual address space of the machine it is running on. Secondly, since the code is pure it can be shared
between several MDLs using it. Finally, the FBIN file itsclf is smaller than a corresponding NBIN file and
therefore FLOADs more rapidly.

In the most basic implementation of FBINs, there are three files: the FBIN, the SAV file (which contains
the code), and the FIXUP file, which contains the information necessary to update the SAV FILE for new
releases of MDL. As is obvious, this entails a lot of files, and potentially a lot of file directories. ‘The MDL
Pure-mapping Library reduces this storage overhead by collecting all of the SAV and F LXUP files together.

The scheme uses two large data bases, cach contained in one file. The data bases are called “SAV" and !
‘FIXUP’. ‘These files store all currently existent SAVs and FIXUPs for all existing versions of MDL. Each data
Program Libraries 4,1

---

<!-- page 78 -->

. The MDI. Programming Environment ~ 73
base is structured like a file system. There is a main ‘directory’ that points to a number of other ‘directories’,
each of which points to a number of ‘files’ inside the data base. In this section the word ‘file’ or ‘directory’ in

a quotes refers to an object inside a data base. The files co ntaining the data bases are named (on IT'S)

“3 “MUDSAV;SAV) FILE" and  "MUDSAV:FIXUP FILE". On Tenex/TOPS-20, they are

i "<MDL>SAV. FILE" and "<MDL>FIXUP. FILE",

4.2.1. The Demon
i While all Midis can read from the Pure-mapping | ibrary, there is only one program which can write into
it. This is a maintainer demon which runs once a day to keep the Library updated. This demon can add ‘files’,
| delete ‘files’, and add ‘subdirectories’ to both data bases.
‘To facilitate updating of the | ibrary there isa directory on which to put files to be added as well as files to
indicate what is to be deleted. ‘his is the "MUDTMP” directory on ITS and the "<MDLLIB>" directory on
: Tenex/TOPS-20. Any file on it with the second name of SAVinn or FTX nnn (where wan isa 2 or 3 digit MID,
release number) will be added to the appropriate data base. If the files "DELETE SAVS" or "DELETE

d FIXUPS" exist, then they will be used to delete ‘files’ from the data bases. These files must be ASCII files of

; the form

A filename 1 [SPACE] filename 2 [CRLF]

; An example of a valid delete file is as follows
34 NCODGE SAV53
Pm INCODGE SAV53
P The demon will ignore any deletion requests for ‘files’ not in the data base.
Te
f The demon does its work in several passes, The basic passes are the delete pass, the planning pass, the
update pass, and the salvage pass. The delete pass deletes ‘files’ if either a "DELETE SAVS" or "DELETE
| FIXUPS" file exists on its working directory. The planning pass builds a plan file by examining the working
: directory and calculating where new ‘files’ will be placed in the data bases, ‘I'he planning pass builds two files
using a special internal format, These files will be used by the update puss to add ‘files’ to the duta bases. The
planning pass also enlarges the data base files as much as necessary Lo accomodate the new ‘files’. The update
phase reads the plan files and adds new SAV and FIXUP ‘files’ tu the data bases. If a ‘directory’ overflows, a
new ‘directory’ is added during this pass, and all the ‘dircctorics’ arc recreated (i.c., all the “files” have to be
rehashed, since they were originally placed in a ‘directory’ according to a hashing algorithm based on the
humber of ‘directories’). The salvage pass is used to pick up any free storage that has been lost through system
crashes or lost through holes created during the updating of the data bases,
4.2 The Pure-mapping Library

---

<!-- page 79 -->

74 (he MIDI. Programming Environment
Throughout the entire processing of the data bases attempts are made tu keep the data bases in a consistent
state. “)irectories’ are updated only after ‘files’ are guaranteed to be in the data bases. The plan files described
are used to keep the data bases consistent in case the system crashes while the demon is in the update pass.
A major goal in the design of the data bases is to allow recovery in case of demon errors or system disk
crashes. To this end the data bases are backed up on tape every other week. (It would be dumped more often
but the file is currently over two million words long). This of course leaves the problem that ‘files’ added to
the data bases between dumps could be lost in a disk crash. To aid in recovery from such a crash, all ‘files’
added between dumps are copied to the "MUDRST" directory (on I'l'S) or the "<MDL.S$V>" directory (on
Tenex/TOPS-20). Moreover a file is kept listing all the ‘files’ added during the previous week. This file is
called "ADDED FILES”. All this information is deleted once the data base is dumped to tape.
4.2.2. User Programs
Occasionally it is useful for a user to list the data base ‘directories’, to see if certain ‘files’ are in it. and copy
‘files’ out of the data base. DBMA IN is a program which allows the user to do these things.
The following are functions available to the user. |
4.2.2.1. Listing Functions
<CLISTF data-base:string>
is used to list all the ‘files’ in a data base. It takes one optional argument which is the name of the data base
(either "SAV" or "FIXUP"). If no arguinent is supplied, "SAV" is used by default. (Ihis is always the
default whenever a function takes an optional argument specifying the data base.) CLISTF prints cach ‘file’,
its length, and where it is located. The format of a line of listing is as follows:
{nl fi2 size block ;
where fil is the first ‘file’ name, ji:2 is the second ‘file’ name, size is the length of the ‘file’ in blocks (1024. j
words for SAVs, 256. words for F IXUPs), and Slock is the block at which the ‘file’ starts. This is the format
used whenever listing ‘files’.
SLISTF data-base:string directories>
is used to list all the ‘dircctories’ of an entire data base. It takes two optional arguments, the data-base to be ,
listed, and a specification of which ‘directories’ to list. “Whe ‘directories’ may be:
a FIX: list the ‘directory’ specified by the FIX:
a LIST of FiXs: list the ‘directories’ specified in the LIST:
the ATOM ALL: list all the “dircctorics’ (this is the default).
The Pure-mapping Library 42

---

<!-- page 80 -->

: The MII. Programming Environment 1S
<FLIST déata-base:string>
- lists free areas of storage in the data base. It lists the free storage in the form:
- length block |
F where Jength is the length of the area of free storage and block is the block number of the staring block. ‘This
function takes one optional argument which is the name of the data base to be examined. At the end of the
| listing it will tell the total amount of free storage.
|
| 4.2.2.2. Find Functions
| <FIND-FILE filessiring data-base:string>
is used to find a specific ‘file’, It takes as its argument a ‘file’ specification and prints the ‘file’ name along with
| the information printed by the listing functions if the “file” exists, otherwise it returns an object of type
| FALSE. The ‘file’ specification must be of the form:
) "dirs fal fn2”
| where diris cither SAV or FIXUP and fir! and _fir2 are the first and sccond ‘file’ naines respectively.
€SPEC-FIND fulzsiring cata-base:siring>
) is used to find all ‘files’ with the same basic name, disregarding the leading digit(s) which are added to make
; ‘file’ names unique. It takes one required argument which is the fir/ to look for, It takes an optional second
| argument which is the dafa-base to look in. For example the call
. <SPEC-FIND "MAIL">
‘ might print:
MAIL SAV53 8 140
| IMAIL SAV53 8 360
4.2.2.3. Other Functions
| {DELETE file:siring data-base:siring>
; allows the user to delete a ‘file’ from a data base. It takes the same type of ‘file’ specification that FIND-FILE
takes. ‘The ‘file’ you specify will be deleted the next time the demon that maintains the data base runs.
<GET-FILE filecstring outputsstring data-base:siring>
allows the user to retrieve a ‘file’ from the data base. It takes two arguments. ‘I'he first is the ‘file’ specification
of the file to retrieve aut of the data base and the second is the eurpul file you wish to copy it to.
<STATUS>
gives the information about the state of the data bases. It tells the number of ‘files’ and the amount of free
storage in cach data base. STATUS takes no arguments.
42 The Pure-mapping library

---

<!-- page 81 -->

Kr”
16 ‘The MIDI. Programming Environment
4.2.3. Using DBMAIN
There are several ways to use DBMAIN. Itcan be used by typing
:DBMAIN function arg! ... argn
to DDT. The jcF-line is of the form function arg! ... argn, where function is the name of the function to be used.
For example
:DBMAIN FLIST "FIXUP"
will list the free storage block for the "FIXUP" data base, DBMAIN will kill itsclf after finishing and can be
killed carlicr by typing tS.

‘The jel-line mentioned above can be modified to allow output to be routed to a file. This can be done by
preceding the normal jel-line with a string specifying the file name of the output file.

:-DBMAIN "“LISTOF SAVS" CLISTF
will produce a listing of the files in the SAV data base and will print this in formation to the file "LISTOF
SAVS".
4.2.4. Garbage Collection

One problem of the MDI. Pure-mapping Library is that many useless SAV and FIXUP ‘files’ remain as new
revisions of user programs are created. ‘l’o alleviate this problem there ts a garbage collection system for the
dita bases.

The major goal of this scheme is to determine which ‘files’ in the data bases are no longer useful. To do
this all files in the system are scanned to see what SAV files are still pointed to (nor including those pointed to
only from within ITS archive files). A SAV ‘file’ can be pointed tw from FBIN files and SAVE files. A SAVE
file contains pointers in its PURVEC (Pure VECTOR). All FBIN files should begin with something of the form

"<PCODE _file:string>
where file is the name of the SAV ‘file’ associated with this FBIN. If an FBIN has more than one SAV ‘file’
associated with it then there can be several PCODE FORMs at the beginning of the file. For purposes of
garbage collection, this FORM (or FORMs) wus be retained whenever an FBIN file is edited. If these PCODE
FORMs disappear, their pointers to the SAV ‘files’ will go with them, and the SAV ‘files’ might be garbage
collected. :

Garbage collections proceed by looking at every file on the disk, building a list of all ‘files’ pointed to. ‘The
program then examines the data bases and any ‘files’ which are not pointed to are deleted.

It is possible that deletions can fragment the free arca in the data bases, If compaction becomes necessary,
The Pure-mapping Library 42

---

<!-- page 82 -->

| The MDI. Programming Environment 77
there cxists a routine to do in-place compaction of the data bases,

4.2.5. Internal Structure

The "SAV" and "FIXUP" data bases have similar formats, The ‘files’ in the data base are pointed to by

entries in what is essentially a hash table. Associated with cach data base is a main ‘directory’ (the hash table).
This ‘directory’ is located in the first 1024 words of the file. This main ‘directory’ points to other ‘directories’
in the data base (the hashing buckets). Each of these ‘directories’ is 1024 words long. The first ‘file’ name is
used to determine which ‘dircetory’ the ‘file’ is on. ‘The structure of the main ‘directory’ is as follows,

word 0/ number # of entries in the main ‘directory’

words I-n/ block number of each ‘directory’

There can be up to 1023 ‘directories’ and cach of these can contain approximately 500 ‘files’. This provides a
virtually unlimited ‘directory’,

Word 0 of cach “directory” gives its length in words. From Word 1 on are ‘directory’ entries. All entries
have the same two word format. ‘The first word contains the the first ‘file’ name in SIXBIT, ‘The second word
contains the following fields:
length of the ‘file’ iu blocks (a block for a SAV ‘file’ is 1024 words long while a block fora FIXUP ‘file’ is 256

words long) (bits 1-6)
version revision of MDL this ‘file’ belongs to (bits 8-17)
block in the data base where this ‘file’ starts (bits 18-35)

|
The ‘directories’ are sorted by strict numerical order (¢.g., AAA SAV53 comes before 1AAA SAV53).
Fach data base contains a free storage table. This table occupies the second 1024 words of the data base,
The first word of the table is the number of entries in the free storage table. The remaining entries define
arcas of free storage. These arc of the form
| length, , block
where Jengrh is the number of blocks for this free area, and block is the block number at which it starts.

There are two major differences between the "SAV" data base and the "FIXUP" data base. The first deals
with block sizes. In the "SAV" data base the block sive is 1024 words. In the "FIXUP" data base the block
size is 256 words. This smaller size allows for more compaction of these small ‘files’.

| The second major difference is that while there can be many versions of the same ‘file’ in the "SAV" data
, base (c.g. NCODGE SAV53 and NCODGE SAV54), there can only be one version in the "FIXUP" data base.
— 42 The Pure-mapping Library

---

<!-- page 83 -->

78 ‘The MIDI. Programming Environment
‘This will be the FIXUP ‘file’ most recently added. ‘The corresponding SAV ‘file’ for this FIXUP ‘file’ should
exist to allow the SAV file to be updated for future MDI. revisions,

‘The Pure-mapping Library 4.2

---

<!-- page 84 -->

The MDI. Programming Environment ° 79
5. The Compiler
The purpose of the MpI. compiler is to transform interpreted MDI. code into assembly language. The
compiler comes in several incarnations for various purposes.
PCOMP is a program which runs the ‘installed’ compiler -- that is, the one which is most debugged, supported,
and otherwise official. ‘he “P* stands for ‘purified,’ incidentally.
NPCOMP is a program which runs a newer, less well-debugged compiler, if there is onc. NPCOMP is often
where development work of one sort or another is being debugged,
The "Batch Compiler.’ often called COMBAT, though strictly speaking the name refers to a different program
(see section 5.2) is a program that compiles, at night, those compilations that have been queued for it
The remainder of this chapter describes the specifics of interaction with the compiler, including 4 section on
its internals,
5.1. Interfacing to the Compiler
The operation of the MDL compiler is controlled by a few very high-level functions and a sometimes
bewildering array of ATOMs whose values are switches and data. ‘This section will describe each such ATOM
and its use. The reader should bear in mind that in the normal case he will be using COMBAT to set up his
compilations and thus will not have to deal directly with these ATOMs and calls,
5.1.1. Compiler Functions
<COMPILE source; funetion-orlist oulput;channe[>
is the lowest level call to the compiler. It compiles exactly one FUNCTION (or a LIST of them) and prints the
generated code on the CHANNEL given as the second argument, COMPILE is used primarily for compiler
debugging,
| <FILE-COMPILE jnpur-siring owtpwt:string>
| FILE-COMPILE attempts to provide a convenient interface between the user and the compiler. ‘The user
; simply gives FILE=COMPILE the name of an input file, and it can do all the rest. ‘The user may specify other
; information about output files, compiler modes, etc., but if he doesn’t, reasonable assumptions are made,
FILE~COMPILE works in the following way. First it reads in the input file and collects int a LIST the
names of all of the defined FUNCTIONs that it finds. It sorts this LIST based on which FUNCTIONS call
which other FUNCTIONS, ‘Ihe FUNCTIONS which call no other FUNCTIONS are at the beginning of the
LIST, followed by those that only call FUNCTIONS that call no other FUNCT IONs, and so on. Groups of
= FUNCT IONs that are mutually recursive are collected in LISTs subordinate to the main LIST,
: 5.0

---

<!-- page 85 -->

80 ‘The MIDI. Programming Environment
ach FUNCTION will produce a separate RSUBR. COMPILE is called successively on cach member of the
LIST of FUNCTIONS, LISTs of mutually recursive FUNCTIONS arc also passed COMPILE.

After cach FUNCTION or LIST of FUNCTIONS Is compiled, the resulting RSUBR is written into a
temporary file to enable more convenient crash recovery. This file ts written in such a way that, no matter
when the system crashes, the contents of the temporary file are guaranteed to be in a consistent state.

When all is compiled, F TLE-COMPILE writes out an outpul file which is identical to the input file except
that all FUNCTIONS have been replaced with their compiled counterparts, Ifany of the FUNCT LONs did not
compile duc to programmer errars oF compiler bugs, those FUNCT TONs are left unchanged in the output file.

During its operation, FILE-COMPILE mainuiins a "RECORD" file which contains all of the messages,
warnings and error messages produced by the compiler. It may optionally produce a listing of the object code

produced, in Mit assembler format, ‘This is primarily useful for compiler debugging. (Note that a somewhat
less complete listing may be made at a later time. See section 7.3.)

On I'S, FILE-COMPILE usually runs as a demin called COMBAT ZONE. In this case another interface
| called FCOMP resides above F ILE-COMPILE. This interface reads files that are compilation specifications
I and passes them to F ILE-COMPILE.

<FCOMP %.INCHAN jnpwi-file gutput-file>
, As most compiler usage is based on Comnat plan files, FCOMP ts the most-seen driver of the compiler, (Note
| that the % in front of . INCHAN causes the CHANNEL the PLAN file is being read from to be passed as one
argument to FCOMP.) :
. <STATUS>
|
ig an informational function; it tells how far the compilation of a given group has progressed, which
FUNCTION is being worked on, and how many FUNCTIONS remain to be compiled. It also prints the
accumulated real time and cpu time since the beginning of the compilation, Obviously, you must tG the
compilation to use it, but see section 8.3.
5.1.2. Compiler Switches
The calls to the various compiler drivers are rather short, for the simple reason that the controlling
information is passed to the compiler as the LVALs of a set of ATOMs.
Interfacing to the Compiler §.1
q
SS |

---

<!-- page 86 -->

| ‘The MIDI. Programming Environment 81
SET DEBUG-COMPILE!- doolean>
(by default FALSE) causes the compiler to generate extra information about what it’s doing, This information
is in the form of ‘warnings’ produced when the compiler was forced to generate less than optimal code. For
example, invocations of the arithmetic SUBRs can be open-compiled if the variables used can be determined
lu be exclusively FIXes, ‘The debugging compiler will warn you if it is foreed to resort to less efficient
arithmetic calls,
€SET PRECOMPILED!= _file:siring>
Often, a file of FUNCTIONS his been compiled before, and now only a few FUNCTIONS have been updated
and need to be compiled-again. Most of the file is already correctly compiled: it is quite wasteful to recompile
the entire thing, Ifa PRECOMPILED is given, the file is loaded before compilation: any fictions which have
corresponding RSUBRs in the precompilation, and which are not on the REDO list, are not recompiled, It is
dppropriate ta specify the temporary file as a precompilation if your previous compilation was interrupted by
a system crash,
| <SET REDO!~ Jistofatoms>
REDO is a LIST of FUNCTION names to be recompiled, regardless of whether or nut they are compiled in the
} precompilation, In conjunction with PRECOMPILED and PACKAGE -MODE, REDO allows comipilation of
precisely those FUNCT IONs which have been changed since the last compilation. Note that ComMiat will set
: lip these values more-or-less automatically in most situations.
. SET PACKAGE-MODE!~- srring>
‘ This should be the name of a PACKAGE, which is assumed to be the PACKAGE being compiled, FUNCTION
| names in the REDO LIST will be looked up in the appropriate PACKAGE OBLISTs if this flag is set, thereby
| saving some typing of trailers.
SET TEMPNAME ! = (/file:string>
The compiler writes intermediate results to the temporary file, which is normally the file “sname: fim >" on
I'S, where fnm is the first name of the input file. It is rarely (if ever) necessary to change that default.
SET SOURCE!= file:string>
Setting this switch causes the compiler to write out the assembler input it generates. ‘This is sometimes useful
for compiler debugging. On I'l'S, such output normally goes to "sane; fin SOURCE", where finn is the
first name of the input file,
. <SET SPECIAL!- beolean>
The compiler normally assumes that variables which aren't declared SPECIAL aren't SPECIAL, ‘This means
that they will be available only to the RSUBR in which they are declared: SPECIAL variables are bound on
the control stack, just as all variables are in interpreted code. If this flag is T (by default FALSE), all variables
will be assumed to be SPECIAL unless dechired otherwise. This is analogous to SPECIAL-MODE being
rE: 5.1 Interfacing to the Compiler

---

<!-- page 87 -->

82 ‘The MIDI. Programming Environment
SPECIAL, and it is not recommended that any code be written using this convention.
¢SET EXPFLOAD!- boolean>
If ruc, FLOADs in the file being compiled will be expanded at load time: what was FLOADed before will be
treated as part of the file. EXPFLOAD is examined by GROUP-LOAD, and not the compiler itself. The default
is FALSE.
SET EXPSPLICE!- boolean>
If truc, objects of type SPLICE (primtype LIST) which are encountered in the course of EVALing the forms |
processed by GROUP-LOAD will be spliced directly into the group; It Is therefore a lot like EXPFLOAD.
EXPSPLICE is cxamined-by GROUP-LOAD, and not the compiler itself. ‘The default is therefore FALSE. Its
only known use has been to make functions at load time and have them compiled.
CSET CAREFUL!=- dovleand
Defaults w T. If FALSE, the compiler will omit most of the bounds-checking code it normally generates for
NTHs, PUTs, and so on, ‘This obviously will make the compiled code run faster, but also makes debugging the
compiled code nearly impossible.
<SET REASONABLE! ~ boolean>
Defaults to T. Lf FALSE, the compiler will generate reasonable code only if everything ever called from the
functions being compiled is loaded into the compiler. A call to a function not loaded produces an EVAL ofa
FORM, thereby ensuring that such constructs as "CALL® in the called function will work correctly. ‘This is
admittedly pretty unreasonable (if not paranoid), whenee the name of the switch.
«SET GLUE!- boolean>
Defaults to T. IF FALSE, the compiler will not generate GLUE bits. As you always want GLUE bits, there is no
reason to ever change this.
€SET MACRO-COMPILE!- boolean>
Defaults to FALSE, If non-FALSE, the compiler will compile MACROs into RSUBRs. This doesn't change
anything produced by macro expansions, but does cause the expansion to speed up. Since the compiler
expands the inacro and then compiles the expansion, this is rarcly useful.
<SET MACRO-FLUSH!~- boolean>
Defaults to FALSE. If non-FALSE, MACROs which appear in the file being compiled will not appear in the
resulting NBIN. This saves space, at the expense of making debugging harder, '
<SET MAX-SPACE|=- bvelean>
Defaults to FALSE. If non-FALSE, the compiler Mushes from core most of each RSUBR once it has been
compiled; only the DECL is needed to help compile other functions. Since the entire RSUBR is written out in
the temporary file, no information is lost. ‘This can, for compilations which are too large, result in
considerable improvements in speed, primarily because more space is available in the MDL and less time is
Interfacing to the Compiler $.1
OE ——— — |

---

<!-- page 88 -->

‘The MID1. Programming Environment 83

spent in the garbage collector.

CSET HAIRY-ANALYSIS!= boolean>

Defaults to T. Tf this is not set. the compiler will not perform the complex type checking it usually does, If

HAIRY-ANALYSIS is FALSE, the code will be generated faster, as type-analysis is expensive, but will not

exccule as Fast.

5.2. COMBAT

| The usual method of dealing with the compiler is through the program COMBAT, whose specialty is the
preparation of ‘plan files’ to be loaded by the compiler, CoMBAt is a program which knows about cach of the
previously described compiler switches and the interactions among them. It has an easy-to-use interface, an
| ability to store commonly used "plan files’ as compilation types, and in general is designed tu make using the
| Min, compiler a less-cumbersame task,
| 5.2.1. User interface
COMBA1"s user interface is patterned after, though not identical to, a CALICO interface [1]. In particular, it
i expects in response to any given prompt a particular type of input from the user, which nay be a file name, a
‘symbol’, or text. Ordinarily, the type of input expected is indicated by the ‘syntactic prompt’ which follows .
|
i the normal prompt; this is one of \( FILESPEC)’, (SYM), and ‘(TEXT)’. ‘The “Toggle verbosity’ compilation
type turns the printing of the syntactic prompt on and off, and causes a tuilor file to be written out when used.
A number of special characters are defined for any of these types of input
. 7@: Clears the input buffer, as in MDL.

TD: Redisplays the input buffer, as in MDL.

tL: Clears the screen and redisplays the input buffer, as in MDL,

H tG: When given as the first character of an answer, allows one to get the answer from a user-defined type.
see the section on tailoring,

ii

+Q; Has special effects when a compilation plan is being made (see below). Sce also the section on file name
input.

TR: Causes COMBAT to “back up’. Typically this means go to the previous question asked, but in certain
modes it may have a slightly different effect. When a MUDCOM is running, this kills it and backs up to the
last question asked.

tS: Abnormally ends whatever is being done, and returns to the “I'ype of compilation’ question, If a
MUDCOM is running, it will be killed. When a long compilation plan (‘How to run’ is ‘Many’) is being

5.1 Interfacing to the Compiler

---

<!-- page 89 -->

4 ‘The MIM. Programming Environment

made, the portions already made will be saved, See the ‘Flush many’ compilation type.

?: When given as the first character of an answer, this causes a more detailed description of what is expected
to be printed, along with the current default and how to obtain it.

\: ‘This quotes whatever character follows it, including DEL, ESC, ete. It does not have the effect of quoting
strange characters in file names: see the section on file name input \, used as a quote character, never
echoes, and cannot be rubbed out
In addition, when the syntactic prompt is (SYM), tF is useful (see below),

5.2.1.1. Symbolic input
If you are familiar with CALICO, this section can probably be skipped. When entering symbolic input,

one need only type the characters required to uniquely specify the desired choice: the interface will complete

the response. and in addition can display the available choices at any point.

SPACE completes the response as far as it can. If the response is uniquely specified, it will be displayed in
its entirety, followed by “!’: if more than one choice is still possible, then the portion of those choices which is
unambiguously specified will be displayed, followed by ‘2 Kor instance, if Expand floads’ and ‘Expand
splices’ are among the choices, and “Ex SPACE" has been typed, ‘Expand &’ will be displayed if the "Ex
reduces the chuices to those two.

In some cases, if SPACE is the first character typed, it will select the default (first) choice and terminate.

When tF is typed, all remaining choices will be displayed.

To terminate responses in this mode, either ESC or CRLF may be used. In cither case, the current
response is completed as far as it can be. If only one choice then remains, the answer is terminated and the
single choice will be used. If more than one choice Is possible, it is just as if SPACE had been typed.

Typing ESC or CRLF before any other characters have been entered causes the default answer to be used.
5.2.1.2. Filenames

File names ure expected in the standard dev: sname; fname! fname? format on TTS; on Tenex/TOPS-20,
standard file name recognition is used. ‘l'ypically, typing simply ESC or CRLF answers ‘na’ ta the question,
while SPACE ESC says ‘use the default’. In certain special cases ("Input file’ and “Output file’), when some
answer to the question is imperative, the default will be used in either case. File names should not be
surrounded by quotes in this mode; they are not MpL STRINGS!

COMBAT 5.2

---

<!-- page 90 -->

| ‘The MDI. Programming Environment ' 85
IL is rather painful to get funny characters (such as SPACE) into file names. When the file-name parser
sees it TQ, iL uses the following character in the name being generated regardless. Unfortunately, the tQ must
be quoted to get it past the reader, since it has special effects in the normal case, ‘Thus, the file name given to
MDLas "TAA; FOO >" hasto be typed ta COMBAT as TAA: \tQ FOO >.
5.2.1.3. Text
Text ts just that; relatively arbitrary characters, terminated by ESC. Since CRLF is allowed in text. it does
not terminate input. ‘Text type input is used in a number of cases where it isn't quite appropriate, such as the
‘Redo list’ and ‘Package mode’ questions. If it is known that the expected response is a LIST of STRING, as
in those cases, the appropriate brackets or quotes should ner be typed.
9.2.2. Combat Questions
This section discusses the questions that can be asked of the user during the preparation of a COMnAAT plan
file, which is FLOADed by the Comaar demon or by PCOMP to effect a compilation. The perceptive reader
will notice a strong resemblance to section §.1.2, in which the switches relevant to the compiler are listed,
Questions asked by the pre-existing compilation types (Verbose’ and Short’) are su indicated, All questions
ure available in user-defined compilation types (see section 5.2.5),
‘Sname"; sets the default directory for questions that want a file name as an answer: also causes the FORM
SSNAME snante>, where sname is the answer given, to be included in the plan, ‘This sets the default
directory for files referenced by the compiler; it also causes the temporary file (see below) to gu to the
shame directory,
: "Use new compiler?’ (Verbose and Short): specifies whether the ‘new’ com piler or the ‘old’ compiler should
be used. Often, when there is only one compiler, this question will not be asked. If answered
aMrmatively, it causes the FORM
: “OR <GASSIGNED? EXPERIMENTAL! => <NEWCOMP!->>
ty be included in the plan. ‘This FORM will load a new com piler on wp of the old if necessary,
: ‘Debugging compiler? (Verbose): causes DEBUG-COMPILE | - to be set to T, which causes the new compiler
lo generate extra information about what it’s doing, This currently is asked only if the new-compiler
i question is answered affirmatively.
‘Input from’ (Verbose and Short): the file to be compiled, This appears in two places in the plan: as
<SETG COMBAT!- input-file>
; and in the call to FCOMP described below,
|
‘Output to’ (Verbose): the file name to be used fur the NBIN, The default is the input file name, with NBIN as
the second file name instead of whatever it was for the input. ‘This completes the call to FCOMP that ends
every plan: :
5.2, COMBAT

---

<!-- page 91 -->

86 ‘The MIDI, Programming Environment
<FCOMP %.INCHAN inpul-file output-file>
This call is what actually invokes the compiler.

‘Precompilation from’ (Verbose): specifics a file containing a previously compiled version of the input file.
Any FUNCTIONS which have corresponding RSUBRs in the precompilation, and which are not on the
‘Reda’ list, are not recompiled. It is appropriate to specify the temporary file as a precompilation if your
previous compilation was interrupted by a system crash, Seis PRECOMPILEO! -.

‘Compare with’ (Verbose): ‘This question is asked only if a precompilation file is specified. If answered
affirmatively (user types cither SPACE ESC or a file name) MUDCOM (sce section 8.1) will be run with jel
of the input file name, and the file nume provided here (the default is as for precompilation), plus some
extra stuff specified beluw. If FOO NBIN’ is given here, then Munpcom will look for the newest revision
of FOO which was created before the NBIN, MUDCOM determines which FUNCTIONS in the file have
changed and therefore need ta be recompiled. It ulso determines whether the file is a PACKAGE, and
answers the "Package mode’ question appropriately. It is therefore not usually necessary for the user to
answer the ‘Redo’ and ‘Package mode’ questions directly,

‘Cheek macros? (Verbose): asked only if ‘Compare with’ is answered affirmatively. ‘This adds ‘/M* to the jel
passed to MUDCOM, which cuuses it to check for MACROs and MANIFESTS which have changed: if'a
FUNCTION uses a MACRO or MANIFEST which has changed, the FUNCTION will be listed as changed,
Mupcom does not normally check for this,

‘Extra ICL (Verbose): asked only if ‘Compare with’ is answered affirmatively, Whatever is supplied here will
be passed to MUDCCM as jel, before the files to compare, ‘This can be used to load macro files: sce section
B.1,

“Redo' (Verbose): asked only ifa precompilation file was given, Takes a bunch of FUNCTION names, which
will be recompiled. Note that the names supplied here will be appended to the list returned by MUDCOM,
ifany, and that duplications in the list are ignored, Sets REDO! -.

‘Package mode’ (Verbose); asked ifa precompilation file was given and MUDCOM was not run (MUDCOM will
set this if run). ‘Uhis should be the name of a PACKAGE, which is assumed to be the PACKAGE being
compiled. FUNCTION names in the ‘Redo’ list will be looked up in the appropriate PACKAGE OBLISTs if
this flag is set, thereby saving sume typing of trailers. Sets PACKAGE -MODE!-.

“Temporary file to’: ‘The compiler writes intermediate results to the temporary file, which is normally

"sname;fnamel >" (on ITS)

"<snane> iframe. TEMP" (on Tenex/TOPS-20)
You may change that by answering this question; there ts rarely a good reason to do so, Sets
TEMPNAME | =.

‘Source file to’: ‘The compiler can be caused to write out the assembler input it generates by answering this
question, Assembler output normally goes to

COMBAT hw!

---

<!-- page 92 -->

The MUL. Progranmning Environment a7
“sname; fname! SOURCE" (on IT'S)
"<sname> ; fame, SOURCE" (on Tenex/lOPS-20)
which is the default for this question; another name may be provided if desired, Sets SOURCE | -.

‘Special?"; ‘The compiler normally assumes that variables which aren't DECLed SPECIAL aren't SPECIAL. If
this flag is T (defaults to FALSE), all variables will be assumed to be SPECTAL unless declared otherwise.
Seis SPECIAL!-.

‘Expand floads?": (Verbose) [f true, FLOADs in the file being compiled will be expanded at load time, Sets
EXPFLOAD! -,

‘Expand splices”; If true, objects of type SPLICE (PRIMTYPE LIST) will be expanded and inserted into the
group. Sets EXPSPLICE!-.

‘Careful?’: (Verbose) By default T, but if FALSE, the compiler will omit most of the bounds-checking code it
hormally generites for NTHs, PUTS, and so an. ‘This obviously will make the compiled code run faster: it
also makes debugging the compiled code nearly impossible, Sets CAREFUL! -.

‘Reasonable’: By default T, but if FALSE, the compiler will generate reasonable code only if everything you

j call from the functions being compiled is loaded into the compiler. Sets REASONABLE! -.

Gluc?: Uy default T, but if FALSE, the compiler will not generate GLUE bits. ‘There is no good reason to
ewr answer this. Sets GLUE! -,

‘Macro compile’; By default FALSE, but if true, the compiler will compile MACROs, Sets
MACRO-COMPILE | -.

‘Macro flush’; By default FALSE, but if true, MACROs which appear in the file being compiled will not
appear in the NBIN, Sets MACRO=FLUSH! -,

‘Max space?; By default FALSE, but if true, the compiler flushes from core most of cach RSUBR once it has

| been compiled; only the DECL is needed to help compile other functions, ‘Nhis can, for compilations

which are very large, result in considerable improvements in speed. Scts MAX=SPACE !-.

‘First things to do’, “Things to do’ (Verbose), and “Last things to do’: It frequently is necessary to perform
some actions before a compilation can be run: definitions files must be loaded, special environment setup
might have to be performed, and so on. All three of these questions are designed to allow that: whatever

you supply is put out after everything else in the plan but before the call to FCOMP. ‘There are three
questions, instead of one, to allow some things to be specified in a tiilored compilation type, while others
are provided at compile time, or possibly from another tailored type. ‘The three questions do not depend
on each other, they are asked in the order given here, and the answers appeur in the plan in the same
order.

5.2.3. Requesting Compilations

The first question asked by Compa is “Type of compilation’, In addition to a number of special
} possibilities described later, there are two answers to this question (in addition to any provided by the user
5.2 COMBAT

---

<!-- page 93 -->

80 ‘The MDL. Programming Environment
through the tailoring facility) which request pre-defined tailored compilation types. These are "Verbose’ and
‘Short’.
Verbose’ causes all the normal questions to be asked: ‘New compiler?’, ‘Input file’, ‘Precompilation’,
switches, “Things to do’, and so on. ‘Short’, on the other hand, defaults the answers to all questions except
‘New compiler’, ‘Input file’, and ‘How to nin’,
When requesting a compilation, one may type tQ al any time. This has the same immediate effect as an
ESC, but in addition causes ull questions between the one just answered and the "Things to do’ question to be
defaulted. ‘This is particularly useful in the "Verbose" sequence of questions. |
If ‘Many’ was given as ‘How to run’ for a previous compilation request, and the resulting plan has not yet |
been written out, subsequent plans will be appended to it, Using ‘Many’ will sometimes effect a major
savings of time if several compilations wish to perform the same environmental setup; if they USE many of
the same PACKAGES, for example, When using ‘Many’ in combination with predefined compilation types, it |
is useful to remember that whatever is specified under "Things to do’ may end wp being performed for cach
plan. You might modify your compilation types to reflect this, or alternatively, edit the plun file produced by
COMBAT to remove redundant operations.
:
i
The only way to get rid of the “Many’ plan is to answer “Many flush’ w the “Type’ question. Typing tS or {
answering ‘Abort’ to the ‘How to run’ question will abort the current portion of the “Many compilation, but
not the whole thing, |
If ‘Many’ was mistakenly given as ‘How to run’, and you don't wish to destroy the plan you have dl
gencrated, it is possible to (in essence) go back to the ‘How to run’ question by answering ‘Many print for the
compilation type. In this case, you ure not back in the plan-making loop; tR acts just like tS. |
+R, here, backs up to the last question asked, ‘There are two qualifications, First, if tQ has been typed,
then it backs up to the last question that would have been asked if tQ had not been typed. Second, the four |
questions ‘Precompilation’, ‘Compare’, ‘Redo’, and “Package mode’ are treated as a group: if the “Package h
mode’ question has not yet been answered, it is possible to back up normally; but once that question has been !
answered, backing up to it will go to the first member of the group, 'Precompilation’, )
tG allows one to obtain the answer to the current question from any user-defined compilation type. It *
requests a type name, and uses the answer or default supplied therein, printing the information so obtained, |
The tG must be typed as the first character of the answer for this to occur. This allows one to use parts of a ;
COMBAT $2 {

---

<!-- page 94 -->

|
| ‘The MII. Programming Environment 89
defined type without cither using the type itself or altering it for the occasion, For ‘Text’ type input (such as
“Things to do’), the string is placed in the input buffer but not completed, so it may be edited before an ESC is
typed. See also the “Xerox type’ command.
Note that there is a distinction made between ‘Compare’ and ‘Redo’; the former causes a MUDCOM to be
run, and the latter asks for the names of FUNCTIONS to be recompiled. It is possible to do both, in which case
the two groups of FUNCTIONS are appended to form the ‘Redo’ list for the compilation. Note also that if a
MUBDCOM has been run, the ‘Package mode’ question will not be asked, since the answer is supplied by the
MUDCOM, Either tR or tS may be used to kill a running MUDCOM.
One of the responses to die low to mun’ question is ‘Abort’, which returns directly to the “ype of
compilation’ question without writing oul a plan, starting up a PCOMP, or anything else, Its effect is exactly
thatofa tS. In particular, if you are making a long plan, only the portion just completed, nor the entire
I
compilation, will be aborted,
It is alsa possible at the ‘How to run’ question to supply an answer to any of the compilation questions
(Input file, ete.) ‘The ‘Question’ response asks for the name of a question, then asks that question, Any
| number of questions can be asked in this manner, one at atime. ‘This is particularly useful for filling in the
blinks left by a ‘Short’ type compilation, or by user-defined compilation types,
When a compilation request has been finished, COMBAT normally loops back to the “Type of compilation’
' question, but changes the defiult from "Verbose to ‘None’ (meaning 'Quit’), unless another compilation may
} reasonably be expected, Thus, one may leave by typing a single ESC.
It is possible to modify COMBAT's behavior such that it cither kills itself after finishing the compilation
plan, or loops back with ‘Verbose’ as the default for the “Type of compilation’ question,
COMBAT first decides whether a long compilation plan is being made; if so, the default remains ‘Verbose.’
IF not, it then examines the current compilation type: if ‘Another compilation” has been set to ‘Yes’, the
question will be asked with default ‘Verbose’; if it has been set to ‘No’, COMBAT will kill itself: if to ‘Ask’,
further consideration is required.
| IF the user is in Multiple’ mode (the ‘Multiple’ compilation type), the type of compilation will be asked
} with the “Verbose default, Otherwise, COMBAT examines the state of two tailorable switches, set by the
‘Another compilation?’ compilation type, IF 'Another compilatiun?’ has been set to ‘No’, COMBAT will dic: if
to “Yes’, the type question will be asked with default ‘Verbose’; if to ‘Ask’, the type question will be asked
52 COMBAT

---

<!-- page 95 -->

0 ‘The MIL Programming kavironment

with default ‘None’. Normally this is ‘Ask’.

Note that ‘Another compilation?’ is like "Toggle verbosity’ in that it will have no effect unless user-defined
compilation types exist.

5.2.4. 'How to Run’ Options

"There are four options available when answering the ‘How to Run’ question which determine where your
plan file will be written and when the compilation it specifics will be run,

‘Poomp' places the plan file on the <SNAME> directory, and names it "PCOMP >". Additionally, COMBAT
will start. a PCOMP (or NPCOMP, as appropriate) process if it is exited after writing « PCOMP file. ‘Pcomp’ is
the standard method for running a compilation in one’s own process,

‘COMIAT’ writes the plan file to “COMBAT;PLAN >". ‘The COMBAT demon successively compiles all such
plins at night, informing the persons who submitted them of the result.

‘waste’ is like ‘COMBAT’, except that the plan is written to “COMBAT; WASTE >". ‘The ‘waste’ queue Is only
run after midnight, which is usually sufficient for those who are doing ‘overnight compilations, ‘Waste’
is the answer used by default for How to Run’,

‘File’ places the plan file on the <SNAME> directory, and names it "PLAN >". ‘This means that it will not
be run until you explicitly load it into a compiler process,

5.2.5. User Tailoring
It is often the case that a particular file is compiled quite often, or that some sequence of actions must be

performed as the “lhings to do’ before many compilations. COMpat allows the user to define his own

‘Compilation types’, cach of which specifies exactly those questions which should be asked and the answers

for those which should not, For example, one could have a type named ‘Ksign’, which says that the input file

is always "SEND;ESIGN >" and in addition provides for the FLOADing of two files in “Things to do’.

Further, since most questions are defaulted, one might choose to answer only those questions which are

interesting, such as ‘Precompilation’. It is also possible to supply a default answer for a question which will be

asked.
in addition, there are some questions which are not asked by the ‘Verbose’ compilation type, but which
nevertheless are available to user-defined types. ‘hese are: ‘Macro compile’, “Macro flush’, ‘Max space’,

"Fxpand splices’, ‘Special mode’, "Glue’, and others.

One can select any of one’s own defined compilation types as an answer to the “Type of compilation’
question, just like ‘Verbose’ and ‘Short’. Except that the questions asked may differ, user-defined types are

COMBAT 5.2

---

<!-- page 96 -->

| The MDI. Programming Environment * 91
identical to the predefined types,
5.2.5.1. Tailor files |

User-defined types are saved (and loaded) from the file "shame: %~COMBT TAILOR". It ts possible to load
other tailor files, but the "%COMBT" file in same is loaded during startup. ‘Tailor files are quite similar to
Mbt. GC-DUMPed files and thus cannot be edited other than with COMBAT.
5.2.5.2. Create type -

This special compilation type requests a name for the type being made, then enters a loop with the prompt
‘Question’. One may choose any of the available questions, and cither supply an answer or (by default)
request that the question be asked when a compilation of this type is being submitted. Note that only the
‘How to run’ and the following “lype of compilation?’ questions will be asked unless others are explicitly
supplied: but one may supply answers to "How to run’ when creating a type.

In this mode, tR will return to the ‘Question’ loop if one is about to supply an answer: otherwise, it returns

to the “Type of compilation’ loop, aborting the type creation.

1G behaves exactly as it dues in the normal loop. To indicate that one is finished, one sould answer ‘Finis’

to the ‘Question’ prompt, It is possible to supply several different versions of the answer to a particular

question: the last one given will be used, One may wish to default a particular question, after specifying that

it was to be asked or after supplying some different default. This may be done by answering ‘Delete question’
to the ‘Question’ prompt, whereupon one will be asked for a particular question to ignore. ‘his question will
then be completely ignored. Note that al! interesting questions are initially in this state.

There is also a ‘Set question default’ ‘Question’, This requests a question name, then asks the user to
supply an answer. ‘The question will be asked, with the default supplied, ‘Thus default scttings of switches can
be changed, and one can supply a file name for the precompilation while still being asked whether
precompilation is desired. Unfortunately, user-supplied defaults for “Vext’-type questions are used if ESC is

answered; to get rid of the default, type SPACE ESC. Note that this is exactly the inverse of the convention
for defaulting file names.
4

When ‘Finis’ has been typed, a new copy of one’s tailor file is written out. This may, in combination with
‘Load tailor’ and ‘Replace tailor’, have undesirable side effects,

5.2 COMBAT

---

<!-- page 97 -->

92 The M11. Programming [environment
5.2.9.3. Print type

This requests the name of one of the types currently loaded, and prints out for it all questions which either
will be asked when a compilation is being submitted or which have user-supplied defaults. If a particular
question has been globally ‘turned off (such as the ‘New compiler?’ question, when there is no new compiler),
an asterisk will be printed on the appropriate line to indicate that the information there is currently not used,
5.2.5.4, Delete type

This requests the name of one of the currently-loaded types, and deletes it, A new copy of the tailor file is
written out so all trace of the type will vanish when this command is used,
5.2.5.5. Alter type

This requests a type name, then becomes identical to ‘Create type’, except that some questions already
have answers. Again, ‘linis’ must be typed to leave the loop and cause the modifications t be filed: typing
tRor tS will leave the loop, but the modifications will be forgotten,
5.2.5.6. Load tailor, Replace tailor

Both of these request a file name, defiulting to the last one used for either a ‘Load tailor’ or ‘Replace tailor’
command. Initially thin is “snane;%COMBT TALLOR". ‘Load tailor appends the types defined in the
specified file to those already loaded, while "Replace tailor’ first throws away those already loaded, The types
defined in this way are not distinguished from those loaded from one’s own COMBAT tailor file; in particular,
using “Toggle verbosity’ or any of ‘Create’, ‘Alter’, and “Delete type’ will cause all the types currently loaded to '
be written out to the COMBAT tailor file. If, therefore, one has done a ‘Replace tailor’, one can casily lose all
of one’s own types in this manner. I.c., itis very casy to destroy yourself.
5.2.5.7. Xerox tailor

This requests the name of an existing user-defined type, and a new type name. The new type becomes an
exact copy wf the previuusly-existing type. ‘This is particularly useful when one has several different types
which do almost the same thing. |
5.3. The Compiler (Internals)

The compiler’s job is to take a Mil. FUNCTION of group of FUNCTIONS and produce an operationally
equivalent machine-language subroutine (RSUBR) using whatever information can be extracted from the
source code and whatever additional information the user wishes to supply. ‘The efficiency of the output code
produced is directly proportional to the amount of information supplied by the programmer and inyersely

i
COMBAT 5.2 |
‘

---

<!-- page 98 -->

|
‘The MIDI. Programming Environment 93
proportional to the generality of the source program,
‘The information supplied by the programmer is usually in the form af optional data-type declarations
(DECLs) and the use of programmer-defined data types (NEWTYPEs) that have built-in declarations. Unlike
many programming languages, however, declarations are never required. ‘The compiler will compile
programs with no declarations at all, but the resulting output will not run as fast as with well-declared code,
The current compiler can achieve speed-up factors of anywhere from about 4 to 100. The factor of 4
represents the specd-up fora very general program with very poor declarations. On the other hand, the factor
of 100 represents a program with a very narrow range of application that has very good (that is, restrictive)
declarations, Typical programs can expect to achieve factors of 20-40,
| 5.3.1. How it Works
The compiler as it currently exists is really two distinct programs. GETORDER is basically un interface
between files of MDL. functions and the compiler. [tis a relatively small program that reads in the file, sets up
the various compiler switehes, calls the compiler one or more times and writes out the final file of RSUBRs.
COMPILE itself is basically a compiler with three major snd three minor passes, Pass 1 builds a model of
the program, pass 2 analyzes each node af the tree and does data type analysis, pass 2.5 (minor) allocates stack
space for variables and temporaries, pass 3 gencrates outpul code and two minor passes do finul stack
/ allocation and peep-hole optimization.
| ;
5.3.1.1. COMPILE and COMPILE-GROUP
‘There are two distinet modes of compilation available. ‘They are simple and multiple, Simple compilation
occurs when COMPILE is called with one FUNCTION. It simply compiles that FUNCTION and returns.
Multiple compilation occurs when COMPILE is called with a listof FUNCTIONS, It compiles cach FUNCTION
into a separate RSUBR, It differs fram multiple calls to COMPILE in that it sometimes partially compiles a
FUNCTION out of order to determine its calling sequence and do argument type-checking. ‘This behavior is
necessary when compiling mutually recursive FUNCT IONS.
! In all modes of compilation, COMPILE-FUNCTION is called to actually compile the individual
\
FUNCTIONs. It calls the various compiler passes. ‘
5.3 The Compiler (Internals)

---

<!-- page 99 -->

| 94 . ‘The MDI. Programming Environment
Es
b 5.3.2. Modeling Pass
‘The first pass of the compiler takes the input FUNCTION and builds an expanded model of it. In the
i process of doing this, it produces a symbol table entry for every local variable bound and/or declared in the
FUNCTION, any of its PROGS/REPEATs or MAPF/MAPR FUNCTIONS. It also produces Ure RSUBR DECL for
4 the final output, Pass | also tries to decide if an internal entry (that is, an entry which can be called efficiently
i (see section 6.1)) can be used with this FUNCTION, If an internal entry turns out to be possible, Pass |
| generates an appropriate calling sequence for internal calls to use.
| The model built by Pass | looks like the original FUNCTION with all of the nodes in the FUNCTION's
| structure replaced with objects of type NODE (a new type defined for the compiler), A node in the model may
| have anywhere from § to 30 elements, ‘he 5 clement nade is for simple quoted objects like fixed-point
| numbers, ATOMs cte, ‘Ihe 30 clement nodes are for major clements of the program such as the node for the
: FUNCTION itsclf and nodes for PROGS und REPEATs. ‘The majority of the nodes are general SUBR nodes,
| which have 10 clements.
| The Pass 1 structure is built in the following way. The top level program in Pass 1 generates a node for the
: entire FUNCTION, This node gets the following information put into it
1, A code specifying that this is a FUNCTION node.
| 2. The duta type that this FUNCTION is declared to return (or ANY).
| 3. ALIST that will eventually contain (he nodes comprising the body of the FUNCTION,
|
|
4, A UVECTOR of internal names for internal calls to this FUNCTION.
}
| 5, A symbol table for the variables declared and/or bound in this FUNCTION.
|
i 6. A list of entries in the symbol table specifying how the arguments are to be set up (whether they
| are optional, QUOTEd, TUPLE etc.).
| 7. The final RSUBR DECLs.
8. A specification of how to pass arguments w this FUNCTION when it is compiled (whether the
arguments should be in registers or on the stack),
| 9, The number of required arguments and the total number of possible arguments.
In addition to the above information, slots exist in the node for additional information to be supplied by
| later compiler passes,
‘The Compiler (Internals) 5.3
q

---

<!-- page 100 -->

|
‘The MIDI. Programming Environment 95
After the main nude for the FUNCTION is built, the sub-nodes for the FORMs comprising the body of the
FUNCTION are built. This is done by first dispatching to special Pass | code for the first clement of the FORM,
If no special code exists for this first clement, a dispatch is made on the TYPE of the first clement of the FORM
(that is, ATOM, FIX, FUNCTION etc.). If no special code exists for cither the first clement or its TYPE, a
general FORM node is built. In the case of an ATOM as the first clement of the FORM, the normal lookup rules
are invoked on the ATOM and it is dispatched again based on its value. ATOMs with no values cither cause
compilation warnings or are assumed to be RSUBRs (depending on compiler switch REASONABLE).
All FSUBRs (COND, AND, OR, FUNCTION, PROG, REPEAT, UNWIND, ctc.) have special Pass | code and
produce very specifie nudes. Most SUBRs don'l dispateh to specific code during this pass. ‘he exceptions are
things like MAPF, ILIST. GET ete., which have somewhat non-standard treatment of their arguments.
(Actually, MAPF and MAPR don’t treat their arguments non-standardly, but they ire treated specially in Pass 1
so that the inner FUNCTION may be open compiled.)
As mentioned previously, all nodes have at least § clements. ‘These ure as follows:
L. A node type code,
2. A pointer to the parent node (if one exists).
/ 3. A specification of the data type the node will generate,
1
4, A list of sub-nodes referred to as Kids,
5. A name for the node, which may have different meanings for different nodes.
| In addition, nodes other than nodes for QUOTEd objects have additional clement that are filled in during
later passes of the compiler.
After Pass | all additional passes work on the model built during Pass 1, The original FUNCTION is no
longer even considered,
j 5.3.3. Analysis Pass
! During Pass 1, very little information is determined regarding the resulting data types of various nodes.
H Indeed, with the exception of nodes produced by quoted objects, structured objects which will produce code
to build copies of themselves, and FUNCTIONs, PROGs and REPEATs with declared values, no type
information is produced, Even in the cases where type information is produced during Pass 1, it is usually not
as detailed as other passes would like, The Analysis Pass has the job of refining the result type of cach
5.3 The Compiler (Internals)

---

<!-- page 101 -->

96 ‘The MIDI, Programming nvironment
individual node based on various criteria

1. The declared types of the variables.used in the program including GDECLs and MAN IFESTS.

3.'The known type transformations produced by various SuBRs. (For example, it Is known that

LENGTH always produces a FIX result.)

3. Some analysis of the context of the nodes within the program. (For example in the following

code:

<COND (AND CTYPE? .X% LIST? <NOT CEMPTY? .>>>
<1 .%9)p
regardless of how X is declared, it is obviously a LIST when the EMPTY? is nun, and it obviously 6
notempty when the <1. X> 1s run.)

‘he Analysis Pass performs a standard depth-first left-torright tree walk on the Pass 1 miadel, ‘The main
dispatch function during this pass is called ANA, It docs an initial dispatch based on the node type of each
nude, Since most nodes are still considered “SUBR nodes’, most of the dispatches end up at the SUBR call
analyzer. ‘The SUBR call analyzer has two types of further dispatch available, First it looks in a table for
SUBRs that are capuble of being completely open-ended: if it finds an entry in the table, the analyzer for that
SUBR isinvoked, If this SUBR Is incapable of being open-coded, ANA checks another table to see if this SUBR
has an internal entry available. If it does, the node is changed froma SUBR node to an internal SUBR node. If
both dispatches fail, another table is checked to sec if the object type returned by this SUBR is known, and if it

ig the result is put into the SUBR node.

Most of the work done by the Analysis Pass happens when the first dispatch occurs and special SUBR
analyzers are invoked. Generally speaking, these analyzers check to see if they know cnough about their
arguments to transform their nodes to an open-code specification. For example, an invocation of the SUBR
REST only transforms to an open-code node if both the PRIMTYPE of the first argume nt is known at compile
time and there are no SEGMENTS in the call to REST, If a special SUBR analyzer decides that it can't
open-compile in this case, it cither leaves the node as a SUBR node or transforms it to an internal SUBR node.

5.3.4. The Type Analysis Model

In addition to the model of the FUNCTION built in Pass 1, the Analysis Pass adds additional information to
the model concerning the current states uf local variables. As the analyzer plunges down into the tree, it tries
to keep track of the current DECL of each variable. Specifically, there ‘s a slot in cach symbol table entry
called CURRENT-TYPE, The analyzer updates that slot based on its current knowledge. A call to SET causes
the CURRENT-TYPE slot to be changed to the analyzed type of SET’s second argument. When multiple

The Compiler (Internals) 53

---

<!-- page 102 -->

| ‘The MDL. Programming Environment ~ 97
control paths meet, the CURRENT-TYPE slots of a variable are OR'd together at the joining point,
Conditional control structure nodes for COND, AND and OR also maintain two lists of transient information.
These are called TRUTH and UNTRUTH, ‘They specify what information will be valid if the true or false
branches are taken respectively. For instance, a COND clause compilation can assume that any TRUTH
information generated in the predicate of the COND will be valid for the rest of the clause,
Sume of the analyzers for the more widely used predicates have special code in them to add information to
the current TRUTH and UNTRUTH values. ‘These predicates include TYPE?, EMPTY ?, LENGTH? and NOT.
|.ouping control structures pose additional problems for the type analysis model, ‘The approach taken by
the type analyzer is to build a copy of the current types of all variables before analyzing the loop structure.
‘This copy of the local type information constitutes the assumptions currently in ¢ffect, After the loop analysis
is compete, the assumptions are checked against the current state of the variables, [fany of the assumptions
; have been violated, the assumptions are updated and the loop is re-analyzed.
5.3.5. Life-and-Death Analysis
. The Analysis Pass also performs a life-and-death analysis on the local variables. ‘This is done by ass'ming
that the variable’s value is dead at each LVAL node for that variable. If another LVAL node for this variable is
: discovered that is reachable from this one before any intervening SET nodes for this variable, the original
node is updated to be alive. ‘This life-and-death information is used during the Code Generation Pass.
5.3.6. The Variable Allocation Pass
4
| The Variable Allocation Pass (VAP) is a relatively simple one, Its purpose is to allocate stack space for all
of the variables bound in the FUNCTION, its PROGs and REPEATs and its MAPF /MAPR FUNCTIONs, There
are various switches that control the manner in which this allocation is performed.

The most important switch specifies whether or not this FUNCTION necds a FRAME or not. The VAP
always starts out assuming it does not need to build a FRAME. ‘This assumption will be changed if it is
discovered that extertially accessible named ACTIVATIONs exist in the FUNCTION or any of its inner blocks
(PROGs or REPEATS or FUNCTIONS) or if at any time it is discovered that the address of a variable cannot be

specified as a fixed offset from the top of the stack. Whenever this assumption is changed, the VAP starts

over again with the new assumption in affect.

: Another switeh that controls the behavior of the VAP specifics whether or not the stack slots for inner
§.3 The Compiler (Internals)

---

<!-- page 103 -->

98 ‘The MID. Programming Environment

blocks will be pre-allocated because the stack will be in a ‘fuxzy" state when these blocks are running. The

stack is said to be in a ‘fuzzy’ state when the number of slots currently being used cannot be determined at |
1

compile time. ‘This usually occurs when a TUPLE is being constructed for a MAPF. For instance, in |

<DEFINE F (X Z)
<MAPF ,VECTOR <FUNCTION (Y) <#8? .¥ .2?> who?

the clements of the VECTOR will be between the top of the stack and the location of variable Z. Even if F has

a FRAME. the location of ¥ will not be known relative to the FRAME pointer at compile time. ‘Therefore, the

initialization code for F will pre-allocate the stack space for Y.

(uring the VAP, cach symbol table entry gets its address field set based on where that variable will be on |
the stack. Also nodes for PROGs, REPEATs and MAPF/MAPR FUNCTIONS that have bound variables get |
additional information inserted in themselves. This information includes where the SPECIAL variables start |
and where the UNSPEC TAL variables start, |
5.3.7. The Code Generation Pass |

‘The Cude Generation Pass (CGP) is probably the most complicated of all the passes, Fortunately, the
Analysis Pass has already refined the model so that the CGP can dispatch immediately to the special-purpose
code generators, Resides building a list of assembly-language instructions as output, the CGP keeps track of
the current state of the stack, the contents of the registers, the current state of variables (whether they are in
registers or on the stack or both) and the contents of the temporaries.

The general dispatch routine during the CGP is called GEN, It takes two arguments; A NODE and a
specification of where to leave the result. ‘The secand argument can be any of the following:

1. The ATOM FLUSHED, meaning that the code will be executed for effect rather than value,
2 ‘The ATOM DONT-CARE, meaning that the caller of GEN is leaving the decision up to the specific
generator as to where to leave the result.
3, An object of type DATUM which specifics a place for the type and value of the result to be Ieft.
‘Type DATUM is of PRIMTYPE LIST and contains two clements, onc for the type and the other for the
value. The elements of a DATUM may take on a variety of values in different circumstances, ‘These include:
1.A TYPE name. This can only occur in the type slot and it means that the type of the object is
known at compile time and this is it, [t indicates that the code gencrator need not put the
type-code anywhere,
2, The ATOM DONT~-CARE. ‘This means that the caller doesn’t care where the result for this field is
‘The Compiler (Internals) 53 '
+

---

<!-- page 104 -->

The MDI. Programming Environment 99
left.
3. The ATOM ANY=AC. ‘This tells the generator to leave the result in any available AC.
4, An object of type AC. This tells the generator tw force the result into a specific AC.
3. An object of type ADDRESS:C or ADDRESS: PAIR. Both of these specify addresses on the stack
orin the interpreter.
6. An object of type OF FPTR. An OFFPTR has three fields: 2 DATUM, an offset (a FIX), and a
PRIMTYPE, An OFFPTR tells the generator to leave the result in the word pointed to by the inner
DATUM and offset by the offset.
IFan clement of a DATUM is ANY=AC or DONT-CARE, the generator is required to update the DATUM to
reflect the wctual location of the result, lf the element isa TYPE, the generawir may change it to an AC which
means that it happened to cnd up with the TYPE in that AC.
|
d The generators always return a DATUM specifying where the result was actually left, unless the caller
wanted the result FLUSHED, ‘There is one special DATUM that can be returned. It is the GVAL of the ATOM
’ NO-DATUM and it means that the specified nude will not return a value (that is, it isa RETURN or an AGAIN or
| something).
There are six wbjects of type AC in the compiler, corresponding to ACs 0, A, B,C, D and F. AC 0 is special
| since it can't be used as a pointer, and it always contains very transient information, It is never used to fill in
i an ANY-AC slot in a DATUM. ‘The other five ACs are in the pool of availuble ACs. Objects of type AC have
about ten different slots associated with them. ‘hey are used for finding available ACs and generating output
code that uses them. The slots used in AC allocation are as follows:
i
| 1. ACLINK. If this is FALSE, the AC contains no temporary value for the current computation.
| Otherwise, it is a list of active DATUMs that contain it
2. ACAGE. ‘This is only used when the ACLINK is non-FALSE. It is updated to a higher number at
each use of the AC and is used in an 1L.RU algorithm when an active AC must be flushed.
3, ACRESTOUE. If this AC is currently equivalent to sume local variables, this slot contains a list of
the symbol-table entries for these variables. ‘The symbol-table catries themselves have a slot
called INACS that points back to the ACs that contain its type and/or value. ‘They also contain a
slot culled STORED that specifies whether the only copy of the variable is in the ACs or it is also in
i memory.
! 4, ACPROT. This slot is a boolean saying whether this AC is protected or not. If the AC is protected, it
4 can't be allocated for any reason, Protection is only invoked for very stretches of code.
F aia The Coinpiler (Internals)

---

<!-- page 105 -->

100 ‘The MIDI. Programming Environment
$, ACPREF, This slot says that this AC deserves slightly preferential treatment. it means, all other
things equal, don't choose this AC.
‘The AC allocation algorithm consists primarily of trying to find the best possible candidate when an AC is
needed. The routine GE TREG is used to find an available AC, First it rejects all ACs that are protected (if they |
all are protected, the compiler generates an internal error since this should never hap pen). If there are one or
more ACs with their ACLINKs FALSE, GETREG will choose from among them. It will prefer ACs with no |
ACRESIDUE, that are numerically adjacent to another free AC (because some PIDP=10 instructions destroy the
next AC), and which do not have their ACPREFs on. If the AC chosen has an ACRESTDUE, code is generated |
if necessary to store any of the variables that are only in ACs, |
If no AC exists with un ACLINK that is FALSE. GETREG finds the AC with the smallest ACAGE. Code is
generated to store the contents of the AC in a temporary so that it is available. ‘I'he DATUMs that were in the
ACLINK are updated to indicate that they are now pointing to temporaries as opposed to ACs, ‘Thus it is
nussible that a generator could need sub-results in ACs, and after causing one to be gencrated in an AC, find
that while generating the second one the first slipped back into a temporary, ‘The generator would then have
to generate code to reload an AC from the lemporary. |
The CGP invokes various special-case optimizations by passing information up and down the tree as code
is generated. The generators for conditional branching FSUBRs like OR, AND and COND employ a predicate ;
generator whenever possible. ‘This generator is like GEN except that it takes three additional arguments. a
label to branch to, a flag saying whether to branch on truth or falseness, and a flag saying whether this
predicate is being NOTed, The general predicate generator then looks at the predicate node to sec if it can
take the additional arguments for predicate generation, Ifit can, the general predicate generator just passes all '
the arguments down; otherwise it calls GEN and gencrates the additional testing and branching code itself. |
Currently AND, OR, COND, ==?, N==?, G?, G=?, L?, L=?, 07, 17, TYPE?, NOT, ASSIGNED?, MEMQ,
LENGTH? and EMPTY? have special predicate code associated with their generators, Others may be added as
the need develops. -
Other optimizations are invoked by simply recognizing common patterns of Mbt. code, For instance, the
compiler recognizes <SET X <+ .A 1>> as a PDP-10 AOS instruction and it generates very efficient code
for CREST .X <- “LENGTH .X> 1>> by recognizing the pattern of code. |
‘The compiler always takes advantage of as much knowledge as it has about the types generated by
particular nodes to generate good code, ‘This is especially the case when it Is handling the code for NTH, REST
and PUT in structures, It uses type information concerning the length of the structure and the amount being
‘The Compiler (Internals) 5.3

---

<!-- page 106 -->

‘The MI31. Programming Environment 101
RESTed for the NTH, REST or PUT, to figure out whether or not to generate bounds checks in the compiled
cade, Italso uses information about the current type of the slot being read or written to decide whether not to
read or write the type word. Obviously, a lot of this type information was the sume information obtained
during the Analysis Pass of the compilation.

Some code generation routines are capable of changing the order of generation of the sub-nodes. ‘This is
done to try to get the node requiring the most ACs compiled first so that it won't interfere with any AC
requirements of the current node, ‘This obviously requires that the commuted nodes have no interacting side
effects.

{

53 The Compiler (Internals)

---

<!-- page 107 -->

102 ‘The MID. Programming Environment
|
‘i

---

<!-- page 108 -->

The MDL Programming Environment * 103
6. Making It Run Faster

Once you have a working program, you will probably want it to run fast. ‘The must obvious way of doing
this is to compile it. MDI. provides other ways to speed up code, chiefly by climinating mediated subroutine
calls, and by reducing the size of garbage-collected space.

Mediated subroutine calls (or "MCALLs') are the standard method of function calling in MOL. ‘They
provide a great deal of information and control during program development and debugging, but the
overhead of an MCALL is superfluous in debugged production programs. Consequently, several methods exist
for removing this overhead,

A subtle impediment to increased speed ina production program is the amount of time devoted to garbage
collection, As this is proportional to the sive of the garbage collected space, it is advantageous to make that
space as small as possible. One way to do this is to purify as many of the static data structures in the MDL as
possible,

| One by-product of the procedures mentioned above is that much of the resulting code and structure
becomes pure and therefore shareable between many MDI. processes.
| 6.1. GLUE
A facility cxists to allow separately compiled and assembled RSUBRs to be ‘glued’ together. ‘This makes
calls between RSUBRs in the group much faster, as MCALLS are replaced by PUSHJs, ‘The many instructions
of an MCALL are replaced by the single PUSHJ, but the mediation provided by MCALL js lost: No FRAME is
produced. GLUEing is accomplished by the concatentation of the code and reference VECTORs of the RSUBRs
; being GLUEd, which gives them acommon ‘frame of reference,’
| Additionally, GLUE is interfaced with the compiler such that:
1, The RSUBRs can be nin unGLUEd for convenient tracing and debugging. After debugging, they
can be GLUEd together and run much faster,
2. An individual FUNCTION can be recompiled without the overhead of recompiling everything
GLUEd to its RSUBR. After the recompilation, the entire sct can be reGLUEd,
6.1.1. How to Glue
"GLUE" is a PACKAGE and it may be obtained by doing
6.0

---

<!-- page 109 -->

L04 ‘The MIDI. Programming Environment
<USE “GLUE”?
The call to glue a group of RSUBRs and/or RSUBR-ENTRYS Is:
€GROUP-GLUE growp-namealom
substitute: boolean
script:channel
package:string-or-list
survivors: [ist
victims: list>
where:
eroup-name is an ATOM as returned by GROUP-LOAD, and it is the only required argument.
substitute is a flag: if it is true, the current RSUBRs und RSUBR-ENTRYs will be fixed so that they may still run
in the current Mbt. “Mis is expensive but necessiry if PRINTTYPEs or interrupt handlers are among the
RSUBRs in the group. If the flag ts FALSE or not supplied, the group must be GROUP-DUMPed and
reloaded before use.
script if supplied and a CHANNEL is used by GROUP-GLUE to print out its progress through its task.
Otherwise, GROUP-GLUE works silently.
package, if provided and nonsFAL SE. implies PACKAGE mode will be used, This argument should be a
STRING specifying the PAC KAGE that is being glued. In PACKAGE mode only the ENTRYs of that
PACKAGE will be preserved and all RSUBR-ENTRYs assuciated with internal functions will be removed,
This option cat also oe used by setling the ATOM PKG to the name of the PACKAGE. Package may also be
a LIST of PACKAGE names, in which case the ENTRYs of all the PACKAGES listed will be preserved.
survivors if provided indicates that SURVIVOR mode will be used. ‘This argument should be a list of those
RSUBR-ENTRYs to be preserved. All other RSUBR-ENTRYs will be flushed. ‘This option overrides
PACKAGE mode, This option can also be used by setting the ATOM SURV to the LIST of RSUBR-ENTRYS
being preserved. ;
victims allows ‘survivors’ to be specified by default: that is, it is a LIST of those functions which should not
eurvive after GLUE has nun, ‘This 1s sometimes more convenient to specify than explicit survivors.
‘There are two advantages to removing unneeded RSUBR-ENTRYS. ‘The group is made smaller by the absence
of the RSUBR-ENTRYS. Also the code for the group is reduced, as the code for handling MCALLs to those
RSUBR-ENTRYs is removed. In general only the ENTRYs need to be kept for a PACKAGE, ‘This can be done
by specifying the PACKAGE using PACKAGE mode. SURVIVOR mode should be used if the user wishes to
explicitly state which RSUBR-ENT RYsare lo be kept.
6.1.2. GLUE as a Program
tn addition to the "GLUE" PACKAGE, there ts a prograin in which GLUE and POUMP (sce section 6.3) are
preloaded, It will prompt for cach of the usval arguments to GROUP-GLUE, permitting the user to
conveniently GLUE (and POUMP) several PACKAGEs in one session.
GLUE 6.1

---

<!-- page 110 -->

| The MIDI. Programming Environment 105
6.2. Glue Bits
GLUE is able to perform its transformations on compiled or assembled cude with the aid ofa data structure
produced during assembly. ‘Mis structure is called the “GLUE Bits’, Itis an association placed on the RSUBR
by this FORM:
CAND <ASSIGNED? GLUED
»GLUE
PUT ruvbr GLUE glue bitssuvector> >
Thus if .GLUE is non-FALSE the association will be available to programs wishing tw use it
| Internally, the GLUE bits consist of two bits for each word of code in the CODE clement of the RSUBR,
| followed by words specifying calling information. For each INTERNAL - ENTRY in the code, there is a word
giving the number of arguments it tukes and the offset of the INTERNAL-ENTRY in the CODE UVECTOR,
‘The two bits for individual instructions are interpreted with the index field of the instruction as follows:
bits O implics the instruction is tininteresting:
| Index ficld (M) and bits 1 implics the instruction isa reference to the code itself (a jump, perhaps):
Index field (R) and bits | implies a reference to an impure slot of the RVECTOR (the compiler does not
/ generate such references):
Index field (R) and bits 2 implies the instruction isan MCALL;
Index field (R) and bits 3 implics the instruction isa reference to a pure slot of the RVECTOR, |
Sce section 7 for more details on the format of MbI. Assembly code,
6.3. PDUMP |
. MDL provides a mechanism for shari hg compiled programs among several Mnt. processes, and for
dynamically moving the compiled code in and out of the virtual address space as space is needed in the
interpreter. ‘This mechanism is described in detail in section 4.2, This section describes how to convert a
compiled program intw a sharuble version, known 45 an FBIN (Iast-1Nary) version of the program,
First load the group-purifier,
? 6.2 Glue Bits

---

<!-- page 111 -->

106 ‘The MDI. Programming Environment
| <USE "PDUMP">
| Next, GROUP-LOAD your group (or groups).
| €GROUP-LOAD binary-file:string> |
which returns the group-name of the group. ‘This (and any other groups to be dumped together) is then
passed wo the pure-dumper:
<PDUMP proup-namel:aluin group-name2:atom ... >
| ‘This creates several files, only one of which you need be concerned with:
sname: group-naniel FBIN
| If given more than one group-namie, POUMP will create one FEIN file for cach group, but only a single FIXUP
| and a single SAV file containing the fixups and code for all of the groups named. ‘he F EXUP and SAV files
are put on the "MUDTMP” directory and eventually are inserted in the pure code library, as deseribed in
| | section 4.2.
| Alternative methods of PDUMPing are to specify that as an option in to the program GLUE (see section
| 6.1.2), or to use its preloaded POUMP directly after exiting its READER with 5.
A warning about combining GLUE and POUMP: if you attempt to POUMP several groups that have been
i GLUEd together, you will lose. ‘This is because the references to the ‘group-RSUBR’ will fall on the wrong
| H OBLISTs.
| | PDUMP also produces a structure analogous tw the GLUE bits (see section 6.2) produced by the compiler,
| but containing only information about the RVECTOR of the RSUBR, for the use of PURIFY (sec section 6.5).
|
| 6.4. SUBRFY
. SUBRification is a way of getting rid of many of the MCALLs which could not be practically removed using
| | GLUE. Ifa FUNCTION is called by many separate groups, it is difficult to GLUE it to all the groups or to GLUE
| | all the groups together.
| ‘ Whit is really necded is to be able to allow something to be called with PUSHJ from separate groups
without forcing it to be part of those groups. This is indeed the case with PUSHJ entries to Md). SUBRs (in
| the interpreter). A user can make his RSUBRs look like SUBRs in this respect.
SUBRFY takes a group, which must be in NBIN format. It purifies the RSUBRs and RSUBR-ENTRYs in the
group and changes them so that they can be called with PUSHJ. It also produces a file, known as the ‘preload’
file, which can be used by the compiler to generate PUSHJs to the functions in the SUBRified group.
| |
PDUMP 6.3
a

---

<!-- page 112 -->

The MDI. Programming Environment 107
SUBRFY should be loaded before loading the group to be processed. The reason for this is that it
guarantees that GLUE bits stay around. ‘To load SUBRFY
CUSE "“SUBRFY">
You should then GROUP-LOAD the group. Your group should be GLUEd already, since SUBRFY does not
GLUE the group together.
SUBRFY can then be called in the following manner:
<SUBRFY group:aiom
file-name;string
outpul:channel>
| where
) group is the name of the group.
file-name is the name of the file in which SUBRFY should put the information for the compiler, ‘This defaults
to the name of the input file with second name "PRELOD",
Owe isan Optional argument which specifies a CHANNEL on which to print information about SUBRFY's
progress. ‘The default is not to print anything,
The file produced by SUBRFY should be FLOADed for compilations where functions in the SUBRified group
| are called, ‘This cau be done by FLOADing it in the “Things to do’ part of a COMBAT plan.
Like purification, SUBRification changes the MDL, ‘The only way to preserve the SUBRified group is to
) SAVE the MDL. Viefore SAVEing the MDL the "SUBRFY" PACKAGE should be removed. ‘his can be done
by doing a
<KILL-SUBRFY>
followed by a
<GC 0 TD,
SUBRFYing a group implies that the group is not going to change at all frequently, if ever. A new
SUBRF Yed SAVE file may be created at any time, and elements af the group may be recompiled, However, if
the calling sequences of any of the functions in that group change, you invalidate any functions compiled
using the ‘preload’ file for that group. In short, think twice before tying yourself down with SUBRFY.
6.5. Purification
A facility exists to permit the purification of Mp, objects. Purified objects can be shared between MDL
Processes and also are not examined by the garbage collector. What follows is a description of how this
| facility can be used.
" 6.4 SUBRFY

---

<!-- page 113 -->

108 ‘The MIL Programming Environment |
|
The purification facility in Mbt. is most useful in the creation of subsystems, Nun-purified RVECTORs of |
RSUBRs and tables used by subsystems are kept in garbage collected space. ‘This means that these objects,
which will never become garbage, are examined at each garbage collection, slowing down the garbage
collection process. Also, if two people are using the same subsystem, they cannot share the lables and RSUBRs |
kept in garbage collected space. By using purification these two problems can be alleviated, |
To purify most objects the user can call the PURTFY SUBR, ‘The object will be purified, and all references |
W that object in the MDI. core image will be changed to point to the new pure wbject, This simple method
cannot be used in the case of RSUBRs, Purification of RSUBRs is u several step process beginning with |
compilation,
6.5.1. Purifying RSUBRs
Once your FBIN or NBIN is ready you can actually do purification. ‘I'v do this first
“USE “PURITY">
‘This PACKAGE contains the routines needed to purify RSUBRs. ‘Then GROUP=LOAD the files you wish to |
have purified. Once this is done type
<GROUP-PURIFY growpratom output:channel> |
This will purify and link all RSUBRs and RSUBR-ENTRYs in the group and will also attempt to purify any |
RSUBRs or RSUBR-ENTRYs called by the group, Giving the optional channel will cause GROUP-PURIFY to :
print information concerning the progress of the purification,
GROUP-PURIFY will only purify RSUBRs and RSUBR-ENTRYs. In order to purify tables, ctc. use the |
PURIFY SUBR directly. Since purification is an cxtremely expensive operation, it is recommended that you
collect together the things you wish to purify intoa LIST, VECTOR, ete. and purify that structured object. ;
Once purification has occurred, several things may be dune w recover wasted garbage collected space, |
The user can get rid of the "PURITY" PACKAGE by doing a |
SKILL: PURITY>
The user can also remove much of the overhead of keeping a group around by UNASSIGNing the i
group-name. Removals of this type should be follwed by an explicit call tw the garbage collector invoking the
‘hairy’ GC feature, as much of the storage to be regained is pointed to by associations. ‘This can be done by
<GC 0 T> P|
In order to save a file with purified MII. objects you must SAVE. Restoring a SAVEd file with purified MDI. |
objects will cause those objects to share with any uther MIL RESTOREd from the same SAVE file. |
Purification 6.5

---

<!-- page 114 -->

‘The MDL. Programming Environment : 109
6.5.2. Purifying an Environment
Many subsystems maintain a list containing pointers to all the static data structures built by that
subsystem: dispatch tables, data bases, and so on. The list can be given to PURIFY to move all its components
into the pure area, However, there are other structures in garbage collected space that may be purified: e.g.,
the RVECTORs of RSUBRs, RSUBR DECLs, and so on.
The "CLEAN" PACKAGE cxamines these structures. looking for those which may be purified, It may also
be used for informational purposes, To get it
<USE "CLEAN">
"CLEAN" has one major ENTRY, CLEANUP, which cxamines every ATOM of every OBLIST in the MDI. It
may perform a variety of functions, but it is most often used to make DECLs share storage and to accumulate a
LIST of purifiable structures. All of its arguments are optional,
| <CLEANUP print?:boolean
resel?sboolean
dec!?:boolean
gdecl?: boolean
pure? boolean
check?‘ boolean
avoid: list-af- oblists>
print? is by default FALSE. Jf non-FALSE, information about cach ATOM examined will be printed as
i CLEANUP runs. This is a Jot of information.
i reset? is by default T. If non-FALSE, the LISTs of objects previously collected will be reset before CLEANUP
: runs.
; deci? is by default T, If non-FALSE, cach DECL clement will be made to exist exactly once in the entire core
] image. F. g., there will be only one copy ofthe DECL <LIST [REST FIX]> inthe core image.
| gdee!? is by default T. It is similar to dee/?, but refers to GDECLS.
* pure? tells whether to make a LIST of all the purifiable objects in the core image. It is by default T.
check? tells whether to make LISTs of all the TYPES, RSUBRs, RSUBR-ENTRYS, cle. in the core image. It is
by default T.
ic
os avoid is a LIST of OBLISTs not to look in; it is by default the OBLISTs associated with "CLEAN" and
"PURITY".
CLEANUP returns (if pure? is non-FALSE) a structure (alse stored as the GVAL of PURELST) which may be
iM. Biven to PURIFY,
The results of running CLEANUP may be examined by
6.5 Purification

---

<!-- page 115 -->

110 ‘The MIDI. Programming Environment
<PRINT-CLEANUP>
As the object in running CLEANUP is to shrink the size of one's MDL and its garbage-collected space, it is
useful to be able to remove CLEAN after it has done its work.
<FLUSH-CLEANUP>
removes everything associated with the PACKAGE from the MDL.
6.5.3. Purification Summary
In a simple case, one can purify a ‘subsystem’ of one group maximally by
<USE "PURITY" “CLEAN">
<GROUP-LOAD "/oo">
<CLEANUP>
éGROUP-PURIFY food
<KILL:PURITY> |
<FLUSH-CLEANUP> i
<GC O T>
<SAVE “foo">
6.6. TEMPLATEs
‘The PRIMTYPE TEMPLATE cuts down on the need for storage by allowing the user to specify exactly what H
he wants a structured object to contain, similar to ‘structures’ in PL/I of C, .
To use this feature one must create a new TYPE of PRIMTYPE TEMPLATE. This can be accomplished by /
using the RSUBR TEMPLATE. The procedure for doing so is:
<USE "TEMPLATE">
.
<TEMPLATE wanecaiom ... gpecg ... >
where name is the name of the new TYPE and specs are specifications for cach clement of the TEMPLATE.
This returns the TYPE name of the TEMPLATE and creates a crear of TEMPLATEs of TYPE name, called
name itself, which can be applied to arguments to create objects of that TYPE of TEMPLATE. |
The specification for the elements can be of several farms, It can be one of |
a TYPE: fyperatori
a 2-clement LIST: (typeratom length:fix)
a 3-clement LIST: (typesatom length:fix count:fix) |
| q
Below arc some cxamples along with explanations: :
Purification 6.5

---

<!-- page 116 -->

The MDI. Programming Environment LL]
LIST |
isan 18 bit LIST pointer.
(FIX 18) ;
is a halfword FIX (can be both positive and negative and is checked for overflow).
(FLOAT 18)
is an 18 bit FLOAT (which is the left halfword of a ‘normal’ FLOAT and therefore somewhat restricts the
precision).
(FIX n)
| (where n is less than 18) is a positive FIX of length » bits (is not checked for overflow).
BOOLEAN
! isnota Mid). TYPE, but a one bit FALSE or non-FALSE depending on whether the bit is 0 or 1.
i (UVECTOR 18 av)
| isan 18 bit UVECTOR pointer. The UVECTOR is of length #, The same can be done for VECTORS,
| (STRING 36 n)
isa 36 bit string byte pointer. The STRING is of length vn.
ANY
is nota MDI. TYPE, rather anything can go here, This is relatively inefficient to use in TEMPLATES as it takes
up 2 words,
>
In order to provide more flexibility in using TEMPLATES, two other ficlds are allowed, an optional field
and a rest field. The optional field allows the user to create TEMPLATE TYPEs which will have the same basic
structure but which can have optional clements determined when the actual TEMPLATE is created. ‘The resi
; field, like the optional field, allows elements to be optional but specifies a pattern for any clements that are
j added on, It is analogous to REST in DECLs, Separation of fields is accomplished by the use of the strings
"REST" and “OPTIONAL”. For example:
<TEMPLATE FOO FIX "OPTIONAL" LIST BOOLEAN "REST" FLOAT>
This creates a TYPE FOO of PRIMTYPE TEMPLATE which always has a FIX as the first clement, can have a
LIST asa second clement, can have a onc bit T or #FALSE () asthe third clement and can have any number
‘ of FLOATs from the fourth element on,
of
| ; 6.6.1. Use of TEMPLATEs |
TEMPLATE TYPES may be thought of as primitive TYPEs, in that they cach have a unique storage
i representation, On the other hand, the TYPEPRIM of any TEMPLATE TYPE is TEMPLATE. A primitive
TEMPLATE (which cannot truly exist in the language) would look like
3 6.6 TEMPLATEs

---

<!-- page 117 -->

Li2 ‘VYhe MDL. Programming Environment
{ element-1 element-2 ... element-n }
oal TEMPLATE TYPEs are represented as NEWTYPEs of this primitive TEMPLATE TYPE.
Atype-name { ... elements... }
This method is similar to the usual method in MDI. for representing any new TYPE, in that a RESTed
TEMPLATE will be printed ‘CHTYPEd to its PRIMTYPE,’ Note that a TEMPLATE so printed cannot be read by
READ: a‘primitive TEMPLATE’ cannot exist. It is best to avoid printing RESTcd TEMPLATES.
ficlow are some examples of the use of TEMPLATEs.
<TEMPLATE BAR:
FIX
"OPTIONAL" BOOLEAW
“REST” (FIX 18) (FLOAT 18)>3
BAR
<BAR 193
#BAR {1}
<BAR 1 T>$
#BAR {1 T)}
<BAR 1 <> 1 1,035
WBAR {1 #FALSE () 1 1.0}
<SET A <BAR 1 <> 11.9 2>>8
#BAR {1 #FALSE () 1 1.8984376 2}
<PUT .A 1 6>3
WBAR {6 #FALSE () 1 1.8984375 2}
<PUT .A 4 1.999>$
WBAR {6 WFALSE () 1 1.9960937 2}
<TEMPLATE BAR (STRING 36 4) "REST" ANY>S
WFALSE ("ALREADY A TEMPLATE")
CTEMPLATE BAR1 (STRING 36 4) "REST" ANY>S
BARi
‘TEMPLATES 6.6

---

<!-- page 118 -->

‘The MDI. Programming Environment 113
<SET A <BAR1 "HELP" 2 () <>>>$
#BARL {"HELP* 2 () WFALSE ()}
<PUT .A 1 "GOOD">$
ABARL ("GOOD" 2 () WFALSE ()}
| €PUT .A 1 "GOOD-BYE">§
*ERROR®
TEMPLATE-~TYPE-VIOLATION
PUT
LISTENING-AT-LEVEL 2 PROCESS 1
6.6.2. Assembly of TEMPLATEs
Once w sch of TEMPLATE TYPEs is created, as for the TYPE definitions of a subsystem, it saves time to
stare away the ‘compiled’ TEMPLATE generators and not recreate them each time the definitions ure to be
used,

‘The "TEMHAK" PACKAGE modifies files which define TEMPLATE TYPEs w contain the TEMPLATE
descriptions and RSUBRs rather than the calls to TEMPLATE. It is only wseful, of course, when the
TEMPLATES are defined in a file which will not normally be edited, since the new files are in ‘NBIN' format.
To load this PACKAGE,

CUSE "TEMHAK">
‘The PACKAGE has two entries,
STEMPLATE-DUMP grows tHaitesatomi> :
lakes the group and modifies it such that <USE "TEMPLATE"> becomes <USE "TEMHLP">, and all
top-level invocations of TEMPLATE are replaced by calls to BUILD-TEMPLATE (fur the TEMPLATE
descriptions), SETGs of the TEMPLATE-gencerating RSUBRs, and the GLUE bits for the RSUBRs.
CFILE-TEMPLATE jupui:siriug owtput:string>
takes an input file and performs the same service, GROUP-DUMPing the result to the optional ousput file (by
default the same file with second name “NBIN"). ‘This is useful for files which contain nothing but TYPE
definitions, a common practice in large subsystems.

Ifthe TEMPLATE TYPEs are defined ina file which will be edited frequently, a different set of routines is
used after creating ie TEMPLATE TYPEs:

6.6 TEMPLATES

---

<!-- page 119 -->

Ll4 ‘The MIDI, Programming Environment
<DUMP-TEMPLATES deseriptions:string>
places the TEMPLATE descriptions (of the RSUBRs) in the specified descriptions file. It docs so for all |
TEMPLATE TYPEscurrently defined, —
<DUMP-RSUBRS ssubrs:siring femplate-typecatom ... >
will perform the sume service for the TEMPLATE-gencrating RSUBRs of the TYPEs given as the second and
later arguments to DUMP-RSUBRS.
‘There will now be two files, one containing the TEMPLATE descriptions and the other the RSUBRs. ‘These
may now be used to create the TEMPLATE TYPEs without USEing "TEMPLATE". To do so: .
USE "“TEMHLP">
eiuk i
‘This defines the RSUBRs needed to take the TEMPLATE descriptions and make them useful to MDL.
€FLOAD ceseriptions:string>
the file of descriptions (the file created with DUMP-TEMPLATES): this must be loaded before the RSUBRs
file. ‘Then loud the RSUBRs file (the file created by DUMP-RSUBRS):;
“<FLOAD rsubrscstring>
For maximum convenience, it may be necessary to pul a FORM in files that create TEMPLATEs: if the
TEMPLATE files deseribed here exist, FLOAD them; otherwise, <USE "TEMPLATE"> and create the
TEMPLATES from scratch, It is of course possible to manually merge the two TEMPLATE definition files |
(preferably by using GROUP-LOAD and GROUP~-DUMP), so long as the TEMPLATE descriptions precede the |
TEMPLATE RSUBRSs.
|
i
TEMPLATE RSUBRs are created with GLUE bits, so it is possible to glue them into groups and to purify
them,
.
F |
"TEMPLATES 6.6

---

<!-- page 120 -->

The M11. Programming Environment ° 115
7. The Assembler
It is occasionally necessary to write MDL routines in assembly language, usually to interface with a feature
of the operating system not available in the interpreter. The MDL assembler (which is also used by the MDL
compiler) provides this ability,
7.1. The Assembler
The Mbt. assembler provides the MDI user with a means of writing RSUBRs dircctly in machine language,
The assembler is also used as the object language of the compiler. This section is a description of the
assembler, its use, and some of its pseudo-operations.
7.1.1. General Organization
The Mbt. assembler is written in Mbi. to produce code that runs in the Mp. environment. It takes
| arguments in the following form
<FILE-ASSEMBLE juput-filesstring
outpul-filecstring
quick: boolean>
| The arguments are an inpur-file containing Mp1. assembly code (possibly for several RSUBRs), an optional
oufput-file in which to put the binary output (by default the same file as jmpue but with second file name
"NBIN"), and an optional third argument which tells whether to use NBIN format output, and which under
normal circumstances should always be T. ‘There are four other optional arguments which are the same as the
second through fifth arguments of ASSEMBLE,
<ASSEMBLE body
locals
messages
list
synbols>
(All the arguments are optional with the exception of body.)
| body may be a CHANNEL, in which case all instructions in the file associated with the CHANNEL are assembled,
or it may be a structured object, in which case all instructions in the abject are assembled.
locals specifies the OBLIST to use for local symbol lookup when the body is a CHANNEL, The default is
1 .OBLIST> when the assembler is called,
messages is a CHANNEL to receive error messages, cic. It defaults  .MESSAGE-CHANNEL.
list is a CHANNEL to receive an assembly listing. If /ist is not supplied, no listing is generated. If fist is a
non-FALSE non-CHANNEL, and messages is a CHANNEL, then the messages CHANNEL will receive the
address of cach label. If list is a FALSE, then no listing is produced, ‘Ihe default is .LINE-CHANNEL
7.0

---

<!-- page 121 -->

Lio The MID, Programming Environment
(Initially LINE-CHANNEL is FALSE.)
symbols indicates if true that a DDT symbol table of all the labels for use with "RDB" (see section 7,2) will be |
generated. ‘lhe default is .MAKE-SYM-TABLE (Initially MAKE-~SYM-TABLE is FALSE.) |
|
7.1.2. The Assembler as a Program
The assembler also exists as program called ASSEM, which encapsulates F ILE-ASSEMBLE. .
7.1.3. Format of Assembler’s Source
‘The Mb. assembler’s equivalent of a line of cude isa FORM, It assembles FORMs inte instructions in much
the same way that a typical assembler treats lines of source code, ATOMs at the top level (ic. not in FORMs) are
treated as labels. ‘The FORMs are assembled bused on the TYPE of the GVAL of the first ATOM in the FORM, |
‘The GVALs of ATOMs whose PNAMES are the PIDP-10 instructions are of TYPE OPCODE (PRIMTYPE WORD;
the ‘value word" has the 36 bit value of the instruction. For example, in ,
«MOVE A* 1 (B)>
the value of MOVE (in the OP OBLIST) is HOPCODE *200000000000*. ‘This FORM is assembled directly |
into an instruction,
If the GVAL of the first ATOM in a FORM is something applicable (SUBR, FUNCTION, RSUBR clc.) the 5
FORM is EVALed and the resulting SPLICE of FORMs is assembled. ‘lhis is how macros und pscudo-ops are .
implemented. Notice that a pseudo-op or macro may produce no code by returning an empty SPLICE, f
7.1.4, Instruction Assembly |
Having determined that a FORM is going to assemble into an instruction, the assembler basically adds up
the valucs of all the items in the FORM, In the case of items of TYPE OPCODE, a full 36 bit add is performed. "
ltiems of TYPE ADDRESS refer to labels in the program. Since the code is all location insensitive and will |
move around during garbage collection, references to labels must be indexed by accumulator M, the base 4
register, Therefore, label symbols include an M in the lef half and must also be added in with a full-word add, ;
liems of PRIMTYPE WORD other than OPCODEs and ADDRESSes are ANDBed with *777777* before being |
added, and the carry from right half to left half is suppressed. When ATOMs are found in FORMs that are being
assembled into instructions, special lookup rules are in effect. If the ATOM has a global value, that value is
used. Ifthe ATOM docs not have a global value but has a local value, it is used. Ifthe ATOM has neither a local
or global value, it is assumed to be a local symbol for this assembly. In this case the symbol valuc is used if it .
has already been defined, otherwise it is added to a list of as yet undefined symbols, i
}
‘The Assembler 71 !

---

<!-- page 122 -->

The MDI. Programming Environment 117
Objects other than ATOMs or PRIMTYPE WORDs cause the assembler to take special action.
— LISTsare used to indicate swapping left and right halves, For example
«MOVE (1)>
| would put the 1 in the index ficld of the MOVE instruction (similar to MIDAS),
— A VECTOR indicates.a constant. The VECTOR may cuntain any number of FORMs to be assembled
at the end of the program, For example:
! <PUSH TP* [<1 (1)>]>
pushes a constant containing | in the right and left halves,
; — A FORM is simply EVALed and the value returned is used.
7.1.5. Initial Symbols
The OBLIST structure in effect during assembly is
(ap nd! DEFAULT local root)
The OBLIST op is nained OP and contains the PI 2P-10 opcodes, the Mit. accumulator definitions (in both
accumulator and address fields), and the pscudo-ops, The OBLIST wd! is named MUDDLE and contains values
of many labels in the interpreter. ‘This enables programs to do things like <IRST FINIS>. the standard way
to exit from an RSUBR. When an instruction is assembled using a symbol from the MUDDLE OBL IST, a fixup
is also generated so that, if the symbol gets a different value in a new MDI. the code can be fixed up when it is
loaded. Local is the user's local symbol OBLTST and rog/ is the ROOT OBL IST.

As stated earlier, every accumulator has two symbols associated with it, one for the address field and one
for the accumulator field. ‘This is because there is no syntax to specify which field is intended. The address
symbol is simply the accumulator’s name, and the accumulator symbol is the name with an asterisk (*)
appended to it; e.g. A versus A*,

7.1.6, Macro Writing

Whenever an clement or subelement of an instruction is a FORM and the first clement of the FORM has an
APPLICABLE GVAL, the FORM is evaluated and the result (unless it isa SPLICE) is re-evaluated as if it were

in place of the FORM, ‘This feature constitutes the assembler's macro Facility,
For compatibility between ‘top-level’ macros, which generate whole instructions, and macros which
. Zenerate pars of an instruction, top-level macros may wish to return several instructions. 'I'o indicate that
what is returned is several instructions, it is necessary to return an object of type SPLICE (PRIMTYPE L IST),
The elements of the SPLICE are treated as individual instructions, An emply SPLICE may be returned from
bi (Al The Assembler

---

<!-- page 123 -->

8 ! ‘The MIDI. Programming Environment
a macro which is part of an instruction, and the cffect is as if a 0 were returned. This is the only SPLICE
which may be returned from a macro which is a part of an instruction,
7.1.7. Pseudo Operations
The next part of this document will describe pseudo-ops available in the Mbt. assembler, ‘There is no
difference between a pseudo-op and macro in the assembler except that the pscudo-operations are supplied
by the system. .
TITLE pwome;siring>
‘This is about the only required pseudo-op. It must be the first instruction to be assembled. It takes one
argument, the name of the RSUBR being assembled, If additional TITLEs are found in a file being
assembled, they are assumed to both end the previous RSUBR and begin the neat. ‘The assembler prints cach
TITLE on the messuges CHANNEL as it is encountered.
<SUB-ENTRY enirysatom decl>
This pscudo-op is used to define additional RSUBR-ENTRYs for the RSUBR being assembled, The entry
argument is the name of the RSUBR-ENTRY and the optional dec! argument is a DECL for the entry.
CINTERNAL-ENTRY euiryzafom gangs; fix>
is used W create an INTERNAL-ENTRY for a GLUEable RSUBR. Its arguments are the name of the
INTERNAL-ENTRY and the number of arguments that will have been pushed on the stack for it when it is
called, Sce also section 7.1.9 for details on writing GLUEable RSUBRs.
<DECLARE ("VALUE" dee! dec! dec! ....)>
is used to supply declarations for the RSUBR named in the TITLE, It must occur before any code-gencrating
instructions. DECLARE takes a LIST as its one argument. ‘The format of the LIST is as described in [3]. ‘The
string "VALUE" is optional; if supplied it causes the first dee! to declare the TYPE of the value of the RSUBR,
Each additional dec! is associated with one argument. Special STRINGs may also appear in the LIST with the
following meanings:
"QUOTE" The next argument is QUOTEd (not EVALed).
“OPTIONAL” ‘The rest of the arguments are optional (the RSUBR must supply any defaults for these).
"CALL" If this appears, it must be directly after the "VALUE" deci, It says there is one argument and it is the
FORM generating the call (see "CALL" for FUNCT IONs in [3)).
"ARGS" ‘This must be the last STRING. It says treat the rest of the arguments in the FORM as a LIST and |
pass it as the argument (sec "ARGS" for FUNCT IONs in [3}). .
“TUPLE® EVAL the rest of the arguments and pass them,
The Assembler 71
|
‘

---

<!-- page 124 -->

———————eeeeoereeeee
‘The MII. Programming Environment l19
<END>
indicates the end of an RSUBR or group of RSUBRs, Only the text between TITLE and END pscudu-ops will
be processed by the assembler. This makes it possible to intermix assembler source code and normal MpL
| source code in the same file (although assembly must be done before compilation in such cases).
. <TYPE-CODE {ype:atom>
allows references to the internal TYPE codes for both system and user defined TYPEs. It takes one argument,
the MDL TYPE name. For example:
<MOVSI A* <TYPE-CODE FIX>>
puts the TYPE code for FIX into the left half of accumulator A.
<TYPE-WORD fypesatom any ... >
| generates a reference to a word containing the TYPE code for ‘pe in the left half and possibly other junk in
the right half. ‘The first argument is the TYPE name and the rest of the arguments are optional but if supplied
| are added into the right half, Ifthe TYPE is an initial TYPE and no right half is generated, a reference to the
| ‘ST sype' location in the interpreter is gencrated, For example,
‘ <PUSH TP* <TYPE-WORD FIX>>
<PUSH TP* [0]>
would push a FIX 0 on the stack,
| <GETYP ge Jypezatom>
has the same form as a PIDP=10 instruction. It gets the TYPE cude for {ype into the right half of its
"| accumulator From its address. This is done by generating an appropriate LDB (load byte) instruction,
<MQUOTE object:any>
i allows the RSUBR to reference garbage collected space, It adds its argument to the RVECTOR (if it isn’t
i already there) and evaluates to an address of the form offset( R), pointing to the value word for object,
<PQUOTE object:any>
4 is identical to <<MQUOTE objectzany> =1> i.e. it points to the ty pe-word, not the value-word, his is a more
consistent way to look at things.
| CIQUOTE object:any label:atem>
| is like PQUOTE except that this will add a new clement to the reference VECTOR cach time called. The
5 optional label if given defines the ATOM to be a label referring to that clement. ‘his is the only way to refer to
that clement again.
| <PSEUDO are:any>
evaluates its argument for its side effects and assembles no code.
. Vl The Assembler

---

<!-- page 125 -->

120 ‘he MDL. Programming Environment
<SIXBIT sicing> |
makes SIXBIT of the legal characters of string.
€SQUOZE string sqbils:word> |
makes SQUOZE of the legal characters of string and sticks the low-order four bits of the optional sqbits in the |
high-order four bits of the value, See the MIDAS Manual [4] for an explanation of the SQUOZE code.
<BYTE boundanfix byte-size:fix location? |
Example: <BYTE 1 36 (C) 1 is like <("014300%) (C) 1>.
ARG arenumn:fix> ;
is ike <(AB) <* 2 <~ .argnum 1>>>, ARG should not be used in GLUEable code. i
€STACK gyufsafom sym2-atoni syn3iaiom 6. ? |
makes sywi/ a symbol for <(TB) 9, sym? a symbol for <(TB) 2>, synita symbol for <(TB) 42, etc.
STACK should not be used in GLUEable code. |
€DPUSH g¢ ares?
<DPOP ga¢ args?

<DMOVE ac ares |

<DMOVEM ge ares>
are the double-word PDP-10 instructions, For example,

<DPUSH ac args?
expands into

#SPLICE (<PUSH ac args> <PUSH ac args 1>)

CUNDEF? syybol:atom>
evaluates to true only if the symbal has previously in the code been used as a symbol, but has not been
defined.

CIF-NEEDED sumbol:atom instructions ... > |
If <UNDEF? symbof> evaluates to true, then all the instructions arc inserted at the current location, otherwise i
they are not.

€* INSERT file-speccsiring>
takes a file and reads instructions from it and inserts the instruc tions read at the current place.

7.1.8. The Type RSUBR
An RSUBR is a MDI, object of PRIMTYPE VECTOR. ‘The first clement of an RSUBR is always of TYPE ;
CODE (or PCODE). CODE isof PR IMTYPE UVECTOR, consisting of words or instructions. Ihe second clement 7
of an RSUBR is an ATOM which is the RSUBR's name. If the RSUBR has declarations they are the third }
element. ‘Ihe rest of the RSUBR contains MDL objects which must be referenced by the code
|
The Assembler Tah

---

<!-- page 126 -->

The MDI. Programming Environment * 121
An RSUBR-ENTRY is a VECTOR of two or three items. ‘The first item is cither an RSUBR or an ATOM
whose GVAL is an RSUBR, the second is an ATOM which is the entry's name and the third is a DECL for the
entry, ‘The difference between an RSUBR and ‘an RSUBR-ENTRY is that an RSUBR always Starts running at
| the beginning of the code when it is called while an RSUGR-ENTRY usually starts running somewhere in the
i middle of the code,
| 7.1.9. Writing Gluable RSUBRs
Certain conventions must be followed when writing hand coded RSUBRs in order to gct the most benefit
| from GLUEing. If the RSUBR (or RSUBR-ENTRY) has "TUPLE® in its DECL. it is already in the best shape
possible. In all other cases, the code after the TI TLE or SUB-ENTRY pseudo-operation should simply push
" the arguments onto the TP stack and PUSHJ P*® w one of the internal entries based on the nuniber of items
on the stack, After the PUSHJ it should doa <JRST FINIS>. An internal entry is sect up by using the
i INTERNAL-ENTRY pscudo-op which takes two arguments: an avon and afix, The ato acts as if it were a
‘| label on the next instruction and nay be used asa label, ‘Ihe Jix specifies how many items (type-value pairs)
are on the stack at this internal entry. In the simple case where there are no aptional arguments, only one
internal entry exists and its number argument 1s exactly the required number of arguments, If optional
. arguments exist, some kind of dispatch will have to be done,
| In the rest of the body of the RSUB R, no references to AB or TB (through the ARG or STACK pscudo-ops or
: directly) can be made, because after GLUEing their contents may be meaningless, All references to the TP
i stack must be indexed by TP, The usual precautions concerning the possible movement of code if an INTGO
or MCALL is done also apply (i.c. the use of <SUBM M* (P)> at the beginning and <JRST MPOPJ> at the
} end of the code are essentially mandatory),
7.2. Debugging Binary Code
q Binary code produced by the MDI. assembler or the MDI. compiler may be debugged with DDT, like any
other binary code, However, an interface between that code and the DDT environment must exist, ‘That
| interface is the "RDB" PACKAGE. Itis obtained by
i <USE "RDB"> |
} The symbol table optionally produced by the assembler can be passed to DDT and at the same time the
| RSUBR frozen (moved out of normal garbage-cullected space) by:
a
= | 71 The Assembler

---

<!-- page 127 -->

122 The MID). Programming Environment
CRFREEZE name-of rsubr-atom? |
Note that namne-of-rsubr may also refer to an RSUBR-ENTRY. |
<RBREAK naine-of rsubr:atom>
is similar, but in addition causes ODT to puta breakpoint at the first instruction of the RSUBR.
If there ig no symbol table, RFREEZE and RBREAK merely freeve the RSUBR and pass up symbols for the
RSUBR name and any sub-cntries.
In all cases the symbols passed up are made up of the legal SQUOZE characters (letters, digits, |\$, 1N\%,
1\.) of the name, up to six characters. For cxample the ATOM FOO-* BLECH becomes the symbol FOOBLE.
<ADR object:any>
returns the address of object as a FIX. For example, ZADR rsubr> would return the location of the rsubr in
core,
<RUNBREAK naine-of-rsubriatom>
clears the breakpoint(s) at the beginning of the RSUBR and of any of its sub-entries.
7.3. Unassembling Binary Code
: Converting compile i or assembled binary code back into something resembling the original assembler
source code is an operation that is performed primarily in one situation: tracking down a Mp1. compiler bug.
It is. however, almost invaluable in that situation, ‘The PACKAGE containing the unassembler is "UNASSM".
‘lhe main entry is
<UNASSEMBLE code:rsubr-or group
oulpul:channel-or-string !
glue?:boolean?
code is the object being unassembled. Icis cither an RSUBR (not an RSUBR-ENTRY, note), of an ATOM whose
LVAL is a group (as created by GROUP-LOAD).
ou/put is where to put the output, if it isa STRING, then the output is put in a file with that name, If oufput is
a CHANNEL, then output is done on that CHANNEL, 'Yhhe file is "code UNASSM" by default.
give? (by default T) tells whether there are glue bits for the code loaded. If there are none, this argument
should be given as. a FALSE.
The output produced by UNASSEMBLE is like the MDI. compiler’s assembler input, with the addition of
comments which give code and stack offsets for stack slots referenced. ‘This information is useful in tracing
exactly what is going on in the code, but it is not always accurate, since the compiler's stack model is
sometimes too complex for the unassembler to understand.
Debugging Binary Code 7.2

---

<!-- page 128 -->

The MDI. Programming Environment 123
Mbt compiler bug reports are expected to contain MDL source and UNASSEMBLEd compiled code if
possible.
: 73 Unassembling Binary Code

---

<!-- page 129 -->

124 : ‘The MIDI. Programming Environment
|
8.0

---

<!-- page 130 -->

The MDI. Programming Environment 125
8. Informational Aids
‘This chapter discusses a few programs, most written in assembly language rather than MDL, which are
nonetheless of use to MDL programmers. Most are informatiynal aids of one sort or another. They include:
MUDCOM, a program for comparing versions of a MDI, program. It is used by COMBAT (see section 5,2) to aid
in the preparation of compiler plan files. It has several useful aliases.
Mat, the MDL ‘atsign’ program, produces listings, indexes and cross-reference files for MDI. programs, @, a
similar program which is not MOL-specific, will perform approximately the same tasks.
MUDINO is an interface to the ITS IPC device and is therefore a means of interacting with any Mp1. that has
| the IPC device enabled, It has an alias, STATUS, which is particularly useful for determining the progress
| of compilations,
|
| 8.1. File Comparison and Checking with MUDCOM
a MUDCOM is an assembly language program (not written in Mpt.), which nonetheless understands the
syntax of MDI programs. It is used for comparing two versions of the same program, and also (under the
| name MUDCIIK) for checking the syntax of Mbi, source files more rapidly than they can be loaded into a
| MDL, MUDCOM is not interactive; all instructions must be passed on the je/ line.
MUDCOM understands the following MDL. structures at top level:
‘ FUNCTIONS SDEFINE FOO 2402?
MACROs <DEFMAC BAR .....>
GVALs <SETG MUMBLE ....>
| LVALs <SET MUMBLE ,,,..>
MANIFEST
PACKAGE
ENTRY
y ENDPACKAGE
MSETG “MSETG FOO 1>is<SETG FOO 1> <MANIFEST FOO)

j The fel for MUDCOM in the simplest case is filename! , filename2,. MUDCOM will compare the two files and
print out information conceming those structures it understands which have been removed, changed, or
inserted,

}- MUbCOM has a number of switches which can be set. ‘They are given as /switch, where switch is the name
oF the switch. Currently the following switches are weeful:

oa T prints totals at the end of the comparison.

L prints all FUNCT IONs and GVALs in the file, |

; 8.0

---

<!-- page 131 -->

126 ‘The MDI. Programming Environment
C checks the file given for syntax (only one file name at a time). |
M checks the files for changed MACROs' and MANIFESTS In this mode, MUDCOM will make a second pass
through the first file given in the je/, looking for all occurrences of calls to changed MACROs and
MANIFESTs. MUDCOM will consider FUNCT IONs making such calls as having been ‘changed’ and will tell
which MACRO or MANIFEST caused the ‘change’.
The following other jel is understood by MUDCOM:
(atom ... ) appearing before the file names in the jel will cause MUDCOM to think that those FUNCT IONs
have been changed and will print them as such,
"filename" appearing anywhere in the je causes commands to be read from that file until the end-of file ts
reached.
{filename ... ) is used to specify files to search in calls to MUDIND (see below).
Aliases of MUDCOM;
1. MUDCIIK. MUDCHK filename checks a file for MDI. syntax errors, ‘This is the same as
MUDCOM /C filename
2, MUDIST, MUDLST filename lists all FUNCT IONs and GVALs found in the file. ‘This is the same as
MUDCOM /L filename
3. MUDEND. :;MUDFND atom... {jfile file} searches Jiles for FUNCT IONS/GVALs called afons, It
can be used for finding a FUNCTION in a haystack, ‘This is the same as
MUDCOM (atom atom) {jile file}
Since typing this can be tedious, it is easier to use the "filename" convention and have a disk
file containing the files to be searched (surrounded by (}s). Thus,
MUDFND FOO BAR BLETCH "MARC;ZORK FILES"
will look fur the typical FUNCT ION names in the files specified in MARC; ZORK FILES,
8.2. The MDL Listing Program MAT

MAT is a program for producing listings of MPL programs on the Xerox Graphics Printer (XGP) or a
lineprinter. (MAT is short for "Min. Atsign’, after the general listing program named @).

Kesides a listing of the program itself, MAT includes a symbol table -- a list of defined objects (arguments to
DEFINE, SETG, etc.) and optionally a cross-reference listing -- a list of every place in the program cach ATOM
is used, MAT can also a produce a record fic, so that the next time MAT is run on the same program, only pages
that have changed will be printed.

File Comparison and Checking with MUDCOM 8.1
3

---

<!-- page 132 -->

‘The MDL Programming Environment ‘ 127
|
MAT is invoked with a je/ line in the following format:
MAT /rec=outputinput-files ... ‘switches ...
More specifically. it takes any number of input files (separated on the jef line by commas) and produces a
listing of them in the owipur file, with options specified by the switches (cach preceded by a /, and optionally a
record file /ree (see section 8.2.4),
The aw/put file name defaults on ITS to xuname;inpur @ or @XGP depending on whether the X switch is
used, and on Tenex/TOPS-20 to input, MAT of input. XGP in the connected directory.
8.2.1. MAT Switches
i The specific sorts of options available in MAT are controlled by a va ricty of switches which determine such
things as whether to produce a cross-reference listing, whether to use the XGP as the vutput device, and so
on. ‘The following switches are implemented:
: /C
causes a cross-reference listing to be produced, ‘This is a wble showing cach reference to cach ATOM (other
* than SUBRs, F SUBRs, and locals) in the inpur files,
/DLfile-name]
: specifies file-srame as the file containing the user's definitions. Definitions are discussed in detail below.
/F[text-font, header-font, comment-font]
. specifies the XGP fonts to use in the oufpul file. They are respectively the font to use for the program itself,
the font for subtitles and other headers, and the font for Mil, COMMENTs and wp-level STRINGs. ‘The
: default directory is FONTS and the default second file name is KST. The default font is 20FG. /F also causes
a /X to be performed,
| /ILfile-name]
| specifies a file which contains the names of input files, This is in lieu of typing them all in each time MAT is
i run, useful for large subsystems incorporating many files, The input files listed should be separated by
i commas or carriage-returns.
/W
causes output of only the symbol tables and cross-reference listing (if specified). No heading or title pages are
: produced,
| /P
| On I'S, VALRETsa :PROCED to DDT and continues, Useful for long MAT runs.
8.2 The MDL Listing Program MAT

---

<!-- page 133 -->

128 ‘The MIDL. Programming Environment
/Q[ message ]
prints message at the bottom of cach page. ‘The default is a copyright message.
/R |
creates a record file (this is automatic if /rec=" is used), Sce below for details about record files.
i)
outputs cach file in a multiple file listing separately,
‘TL name! name2]
specifies names to use on the title page (in lieu of the file names of first inpur file). |
/U
prints a separate symbol table for each type of defined item in the input file(s) (e.g. FUNCTION, GVAL, etc.).
‘Xk
declares that output is to be for the XGP. ‘This changes the default owfput file second name to @XGP. If /F is
used, /X% is done automatically,
8.2.2. Subtitles
Subtitles can be used by including STRINGs in an input file which begin with the word SUBTITLE. The
remainder of the STRING will be used os part of the header of cach output page until another subtitle is
found, ‘The STRING need not be a COMMENT. Subtitles may have a maximum of 79 characters,
Any file containing subtitles will have a table of contents al the beginning of the listing.
8.2.3. MAT Definition
The facility exists in MAT to cause user specified actions to occur at the time a specific ATOM is about to be
cross-referenced, The most important use of this is for functions which define things which the user would
like MA‘ to recognize, for example, a function one of whose side-effects is to SETG one of its arguments.
When MAT encounters an invocation of the function FOO, where FOO has been defined to MAT, it runs
code generited by the user's MAT definition for FOO, which causes various actions to be performed,
MAT definitions are always located in a disk file which is specified by the /D switch. Each definition must
be of the form:
[ame arg! arg) argi ...] ;
where mane is the name of the item which is being defined and the args are action specifications as described
below. 2
‘The MDL Listing Program MAT 8.2 :

---

<!-- page 134 -->

The MIL Programming Environment 129
The syntax of a MAT definition is somewhat complex, Rasically, there are two types of actions which can
take place: ‘setting’ an ATOM to be equivalent tw a specified type (i.c., FUNCTION, MACRO, ctc.) or
| i
‘cross-referencing’ the ATOM (i.c., making it appear in the cross-reference listing).
The actual definition for an ATOM js a string of MAT action Specifications, one for cach argument in a call
lw that ATOM, For example, defining FOO to be
[FOO SETG SKIP SETG]
implies at least three arguments to FOO, the first and third of which should be treated as if they were SETGed.
' ‘Thus, if
4 <FOO FROB 1 MUMBLE>
were encountered in an input file, it would be treated as though
: <SETG FROB any>
€SETG MUMBLE any>
had been encountered, ‘The symbol table would then paint to the line on which the application of FOO
; appeared as the location of the definitions of FROB and MUMBLE,
+
The following tokens are meaningful action specifications:
CREF means to cross-reference this ATOM,
; SKIP means to do nothing with this argument (a place holder),
4 REST means that the rest of the action specifications may be repeated for the rest of the arguments,
o name (where name is the name of a Mil, SUBR which causes some action to be routinel y performed) means to
act as though the ATOM had had that SUBR applied to it, Kor example, SETG will cause MAT to treat the
; item as if a SETG had been performed on it. similarly, MANIFEST will cause MAT w believe it
i MANIFESTed.
ALSO means to do another thing to this ATOM. Thus, [SETG ALSO MANIFEST ] specifies that the argument
should be treated as though it were both SETGed and MANIFESTed.
=xy where xy are two characters, causes a user defined symbol type to be created. In the cross-reference, this
will appear as xy in front of the name of the ATOM,
Any of the preceding tokens may have ! -oblist added. This means that instead of the ATOM being set to
: the specified type, arom! ~oblist will be set. ‘Mhus, for exam ple,
= REST SETG!-FLAGS
. might specify a function which takes a LIST of ATOMs and performs
8.2 ‘The MDL. Listing Program MAT

---

<!-- page 135 -->

130 ‘The MDI. Programming Environment
<SETG <INSERT aiom <GET FLAGS OBLIST>> any?
on each of them.
[SPEC xy name] specifies name to be the expansion of xy for purposes of the symbol table. Name cannot
have spaces in it
Since not all items to be recognized within a function call are at top level, there is a facility for telling MAT
lo recognize structures, This is done by inserting the correct bracket (which MAT will encounter) around the
part of the action specification referring to a structure. For example, a definition for GDECL (which is
handled internally, however) might be
REST (REST GDECL) SKIP
which specifies that the arguments are alternately a LIST of things to GDECL and an argument which is
unimportant,
A special case of bracketing is when the location of the structure is not known. In this case, bracker!
means ‘find the next object that starts with this bracket’, An cxample later demonstrates this.
What follows are some examples from a real definition file, |
[WEWSTRUC NEWTYPE SKIP REST SETG SKIP]
NEWSTRUC takes an ATOM which becomes the name of a NEWTYPE, the DECL for that TYPE (which is not
interesting to MAT) and an arbitrary number of pairs of ATOMs (names of offsets in the structure) and their
DECLs (again, not interesting).
[FLAGWORD REST SETG]
FLAGWORD takes an arbitrary number of ATOMs and SETGs them something,
[SPEC PG Pure-Gval]
[SPEC OB Object]
[SPEC AC Action]
[SPEC VB Verb]
[SPEC OS Object-Synonym]
[SPEC AD Adjective]
These define the long descriptions for the newly defined symbol types created in the examples,
[PSETG =PG]
PSETG takes an ATOM and a value and SETGs the ATOM (also putting it ina LIST of ATOMs to purify),
([GET-0BJ "CREF" ]
GET-08J tikes a STRING PNAME of an object and returns the wbject. This definition allows "object" to be
cross-referenced here. Note that CREF is in quotes because the clement being dealt with is a STRING, |
The MDL. Listing Program MAT 8.2 |

---

<!-- page 136 -->

The MIL. Programming Environment 13]
[OBJECT ["=0B" REST "=0S*] [REST "sAD")]
OBJECT creates objects which are referenced by GET-OBJ. OBJECT first takes a VECTOR of STRINGs, the
first of which is the true object specifier (OB) and the rest of which are synonyms (0S), The second argument
isa VECTOR of STRINGS, which are PNAMEs of adjectives referring to the object (AD),
LADD-ACTION “=ACI-ACTIONS" SKIP REST [[!"=VB!-WORDS* SKIP]]]
ADD-ACT ION creates ‘verbs’. The name of the verb is the first argument, which isa STRING. ADD-ACTION
SETGs siring! -ACTIONS to an item of type ACTION (AC). ‘The second irgument is not interesting, The rest
of the arguments are VECTORs, somewhere in which is a VECTOR of a STRING and an uninteresting object.
ADD-ACTION SETGs this latter STRING (the PNAME of an ATOM in the WORDS OBL [ST) to something of
type verb (VB). This is about as complicated as a MAY type specification is likely to get.
[1ADD-ACTION "=AC!-ACTIONS ALSO =VB!-WORDS"]
LADD-ACT ION takes as its first argument a STRING which is SETGed buth in the ACTIONS OBLIST and in
the WORDS OBLIST, toan ACTION (AC) anda verb (VB), respectively,
8.2.4. MAT Record Files
Listing Reeord (or LREC) files, akin t @ LREC files, can be produced in MAY by including files in the jel
line. Use of an LREC file has the advantage that future invocations of MAT using it need only output the
changed pages of the listing. ‘The LREC file produced will be placed in file and contains all relevant jel
information, so that future calls to MAT for comparison listings need only have files in the je/ line, Additional
jel may then be appended. ‘There is, however, no way to turn off flags once set up. ‘Wherefore, if a
cross-reference file is to be used only occasionally, leaving the cross-reference (/C) flag off for the initial
listing and appending it at other times is preferable,
An alternate way of creating a Listing Record file is to use /R which is equivalent to
inpul-file-first-file-name LREC=
in the jel. Obviously, /R is not sufficient for future comparisons,
8.3. The MDL-IPC Device Interface MUDINQ
Muning is a small program that formulates, sends, and receives messages to and fram Mbps over the ITS
IPC (‘Inter-process Communication’) device, ‘he user specifics a target MIM. process by its wnante and jname,
cither on the je/ line or to MUDING directly, He then inputs the messuge to be sent to that Mbt. The message
sent is enclosed in an invisible protective shield (an ERROR handler and so forth) to prevent it from
interfering in the operation of the target. ‘The message is PARSEd and EVALed by the target, and the result
; put in a file which is printed by MUDIN@ when it appears.
aah 8.2 The MII. Listing Program MAT

---

<!-- page 137 -->

132 ‘The MIDL Programming Environment |
The most common use of this program is to answer the question “What could my compilation (or
whatever) be doing after all this time?’ The answer may be obtained by MUuUDINQing a <FR&> or <FRAMES>
at it. |
Inquiring after the state of a compilation is such a common use of MUDINQ that there ts an alias of it,
SraTus. which MUDINOs a <STATUS> (see section 5.1.1) at a compiler process and waits for a response. |
Finally, an alias of MUDING called WII0M lists those MDL Jobs listening on the IPC device.
For more details on the operation of the Mp. IPC interface, sec [3].
|
The MDL-IPC Device Interface MUDINQ 8.3 |

---

<!-- page 138 -->

133 3 The MDI. Programming Environment
| References
| (1
Edward H. Black, .
Using MDIL's Calico User Interface.
Technical Report SYS.11.2L, MIT LCS Programming Technology Division, 1976.
[2]
Richard M. Stallman.
EMACS.
‘Technical Report 519, MIT Al Laboratory, August, 1979,
[3]
S. W, Galley and Greg Pfister.
The MDI. Programming Language.
M.L-T. Laboratory for Computer Science, 1979.
[4]
Peter Samson,
MIDAS.
Technical Report 90, MIT Al Laboratory, October, 1965,
, iy
P. David Lebling, R, V. Baron and Bruce K, Daniels,
RMODE: A Real-time Edit Facility,
Technical Report $Y'8,04,07-1, MIT LCS Programming Technology Division, October, 1977,
;
4 Table of Contents

---

<!-- page 139 -->

134 The MID, Programming Environment
|
‘Table of Contents |

---

<!-- page 140 -->

135 The MIL, Programming Environment
Index
BK 29
“ZCOMBT TAILOR" 9] ' BLOCK 9,40
"<MDL.SV>" 74 BOOLEAN 111
“CMDL FIXUP. FILE" 73 BOUND? 49
"€MDLSSAV.FILE" 73 BREAKR 29
“<MDLLI8>* 73 BUILD-TEMPLATE 113
"ADDED FILES" 74 BYTE 120
"CLEAN" 109 Cc %
"CRITIC" 55 C: %
“DEBUGR™ 41 CAN-NOT-BE=DUMPED 15
"DELETE FIXUPS" 73 CAREFUL 82, 87
"DELETE SAVS" 73 CHANNEL 40
"EDIT" 19 ; CLEAN-MONITORS 49
“FINDATOM”™ 40 CLEANUP 109
"FRMSP" 19 CLISTF 74
| “GLUE” 103 COMBAT 79, 83,85, 90
"GRLOAD* 39 COMMENT 15, 16
*L" @ COMPILE 79, 92,93
*LUP" 71 COMPILE-FUNCTION 93
“MONITOR” 30,46 CRITIC 55
"MUDMAN" 3 CAITIC-NOTES 55
*MUDAST" 74 cu 28
“MUOSAV; FIXUP FILE* 73 D 24
“MUDSAV:SAV FILE" 73 DBMAIN 74,76
"MUDTMP" 73, 106 DEBUG 4]
| "POUMP" 106 DEBUG=COMPILE 81, 85
| "PKG" 10 DEBUGR 15
"pp? 16 DECLARE 118
| “PRELOD* 107 DEFER=FIND 70
"PURITY" 108 DEFINE 4]
"RDB" 116,121 DELETE 75
"RECORD" 80 DL 23
"SUBRFY" 107 DMOVE 120
“TEMHAK* 113 DMOVEM 120
"TEMHLP™ 113 DO 27
“TEMPLATE* 110 DPOP 130
] "TRACE" 44 DPUSH 120
| “UNASSM* 123 OR 23
“UMLINK" 54 DROP 10,13
& 18,21 DUMP=-RSUBRS 114
1 18 DUMP=TEMPLATES 114
ELIS 18 E-PKG 20
* 72 E=-VERBOSE 25
*IMSERT 120 EDIT 15,19, 41
NULL 15 EDIT-TABLE 31
OUTCHAN 15 END 118
? 2 ENDBLOCK 9
Tf? 2 EWDPACKAGE 10,13
ADDRESS 116 EMTRY 10,12, 63
ADR 122 EWTRY-FIWD 70
ALREADY-USEO-ELSEWHERE 12 ‘ ENV 61
ARG 120 EPRINI 17
ASSEM 116 EPRINT 17
ASSEMBLE 115 ERRET 38
ASSIGNED? 49 EVAL-WHEN 61
B 23 EXPERIMENTAL &§
lh BA 29 EXPFLOAD 41, 82,87
a Table of Contents

---

<!-- page 141 -->

137 The MIDL, Programming Environment
OUT-FAST 44 $U 27
OUT-PRINT 45 SUB-EWTRY 118
OUI-UNIQUE 44 SUBAFY 106, 107
OUTCHAN $9 ' SURV 104
P 25 Sw 27
PA 29 TEMPLATE 110
| PACKAGE 10, 11,12, 14,63 TEMPLATE-DUMP 113
PACKAGE-FIND 70 TEMPMAME 81,86
PACKAGE=-MODE 81, 86 TITLE 118
PC 29 TRACE 15, 44, 45
PCODE 76 TRANSLATE 67
PCOMP 79,90 TRANSLATIONS 67
POUMP 104, 106 TYPE-CODE 119
PNAME ld TYPE=WORD. 119
PPRINF 16 U2
PPRINT 14 uc 28
PQUOTE 119 UL 24
PRECOMPILED 81, 8 uM Ww
PRIN] 17 UNASSEMBLE 122
PRINT-CLEANUP 110 UNDEF? 120
| PSLUDO 119 UNLINK $4
PT 25 UNPURIFY 54
Py 25 UNPURIFY-PAGE1-TUNLINK $4
PURE? 54 UNTRACE 45
PURELST 109 WNTRANSLATE 67
PURIFY 107 UR 24
9 8 USE 10, 12,13, 14,63
QR 22 USE=DATUM 10,13, 14
QUICKPRINT 16 USE-DEFER 66
| AR 23 USE-TOTAL 66
ROREAK 123 ut 23
| READ!-INTERRUPTS 44 V 2125
REASONABLE §2, 87 VALUE 40
AEDEFINE 16 VERBOSE 45
REDO #1, 86 VERTICAL 16
AEMTRY 12 WM 31
| REPAIR 42 WRITE!=INTERRUPTS 46
RETRY 9 x 27
RFREEZE 131 tA 42
AM 31 tE 42
ROOT 12 TF DO
RPACKAGE 12 NW 42
| RUNBREAK 132 tO 42
RVECTOR 107 *Q 42
hw Ww th 42
5 ts 23
SAV 72,106
| SAVE 108 Mat 126
| SELF=-FAST 44 Munck 126
SHORT-PRINT 29 Munoom 86, 125
SIX8IT LI9 Mupenn 126
SL 44 Mung 13]
SOURCE 81,87 MumsT 126
SPEC-FIND 75
SPECIAL 81,87
SOUOZE 120,122
SR 24
STACK 130
STATUS 75,80
Table of Contents

---

<!-- page 142 -->

136 : The MIDI. Programming Environment

EXPSPLICE 41, 82,87 KILL: PURITY 108

EXTERNAL 13 KT W

Fu L 2

FRIW 72, 105 , L-ALWAYS-INQUIRE 68

FCOMP 80, 85 L-COUNTE 69

FEATURE? 61 L=COUNTP 69

FEATURES 61 . L=FILE 69

FILE-ASSEMBLE 115 L=-FIND 69

FILE-COMPILE 79 L-LISTE 69

FILE-TEMPLATE 113 L-LISTP 69

FIND-FILE 75 L-LISTPE 70

FINDATOM 50 L-LOAD 69

FIXUP 15,72, 106 L-NO-DEFER 66, 68

FLIST 75 L-NO-MAGIC 68

FLOAD 14,107 L-NOISY 68

FLUSH-CLEANUP 110 L-08L 70

FORM-FAST 44 L-PATH 70

FRe 18,37 L=SEARCH-PATH 64, 68, 69

FREP 19 L-SECOND-MAMES 64,65, 68

FRAVAL 19 L-TRANSLATIONS 67

‘FRAMES 18,37 L-UNUSE 10,13

FRATM 19 L-WHERE 69

FALVAL 19,37 LAST-OUT 42

FRM 18, 20 Lie-6¢ 72

FATYPE 19 LIBMUD 64

G 25 LIWE-CHAWNEL 115

GET-FILE 75 LISTF 74

GETyP 119 LOAD 14

GLUE 82,87, 103, 104, 107, 121 LOOKAHEAD 16

60 23 LUP-ACT 71

GROUP-DUMP 39, 104,113 LUP-ADD-DATUM 72

GROUP-GLUE 104 LUP-DCT 71

GROUP-LOAD 26, 39, 82, 106, 107, 108 LUP-DEL 72

GROUP-PURIFY 106 LUP-WOVE 72

HAIRY-ANALYSIS 8&3 M iT

HELP 43 MACRO 86

1 3 MACRO-COMPILE 82,87

I* % MACRO-FLUSH 8&2, 87

1:3 MAGIC-RSUBR 40

IF-NEEDED 120 MAKE-SYM-TABLE 116 |

16 % MANIFEST 86 |

IN-GREAK 44 MAX-SPACE 82,87

IM-PRINT 45 MCALL 103

IWCHAN 59 MONITOR 47

IWDENT-OIF 43 MOWITORS 49 |

IWDENT-INC 43 MOWOB) 48, 49

INDEWT-MOD 43 MOMSPEC 49 . |

IMITIAL 14,65 MQUOTE 119

IMTERWAL~EMTRY 118, 121 MUDOLE 117

IQUOTE 119 NEWVAL 48

IT 2 WODE Sd

KM NPCOMP 79

K: 27 oa

KB Ww OBLIST 9,99

Kc 2 OLDVAL 4

KEEP-FIXUPS 15, 16,41 op 117

KILL-ALL-MOWITORS 49 OPCODE 116 |

KILL-WOMITOR 49 oT 23

KILL-SUBRFY 107 , OUT-BREAK 45 |
|

Table of Contents

|
