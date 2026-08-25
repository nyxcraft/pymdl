<PACKAGE "MATXGP">

<ENTRY XGP? XGP-FONTS>

;"pymdl's own MAT extension: the /X and /F switches of ch8.2.1.

  MAT itself is vendored VERBATIM (5609/mdllib/mat.mud.1, Jun 1982), and it
  is the only mat source in the archive.  The string XGP does not occur in
  it, and its switch vocabulary is not the manual's -- it has /N where the
  manual documents /W, and no /D /R /W /F /X at all -- so the manual
  describes a LATER revision than any surviving tape.

  The switches are therefore added HERE rather than in mat.mud, because
  implementing a documented feature by editing the corpus destroys the
  distinction between what the era had and what we supplied.

  WHAT /X CAN HONESTLY MEAN.  The XGP was a raster printer driven by
  downloadable FONTS;name KST fonts.  Nothing of it survives in anything we
  hold -- no KST font, no FONTS directory, no .XGP output, not even the
  default 20FG -- so there is no format to reproduce and no oracle to check
  a reproduction against.  We implement the part the manual actually
  SPECIFIES and nothing more:

    /X                declares output is for the XGP, which changes the
                      default output file second name (8.2)
    /F[t,h,c]         names the three fonts, and performs a /X (8.2.1)

  The fonts are RECORDED, in ,XGP-FONTS, and change no output byte.  That is
  the honest end of it: this MAT lays out characters, and pymdl has no XGP
  to lay them out for.  Inventing a raster format, or quietly substituting
  PostScript, would be a different program wearing the manual's name.

  In this revision the output second name is ,TITLE2 (MY-OPEN opens
  <OPEN \"PRINT\" fn1 ,TITLE2>), whose default is \"MAT\" rather than the
  manual's ITS \"@\".  /X sets it to \"XGP\", which is the manual's rule
  expressed in the revision we actually run."

<USE "MAT">

<SETG XGP? <>>
<SETG XGP-FONTS ("20FG" "20FG" "20FG")>   ;"8.2.1: the default font is 20FG"

;"The vendored entry, kept so the wrapper can call it.  Captured ONCE: a
  second load of this file would otherwise capture the WRAPPER as the
  original and recurse until the stack goes."
<OR <GASSIGNED? MAT-ERA> <SETG MAT-ERA ,MAT>>

<DEFINE READ-FONTS (S "AUX" (FONTS ()) (CUR ""))
  ;"Parse /F's [text,header,comment] and answer what follows the ]."
  #DECL ((S CUR) STRING)
  <COND (<OR <EMPTY? .S> <N==? <1 .S> !\[>>
         .S)                 ;"a bare /F: keep the defaults, consume nothing"
        (ELSE
         <SET S <REST .S>>
         <REPEAT ()
           <COND (<EMPTY? .S>
                  <SETG XGP-FONTS <FONTS-OR-DEFAULT .FONTS .CUR>>
                  <RETURN .S>)
                 (<==? <1 .S> !\]>
                  <SETG XGP-FONTS <FONTS-OR-DEFAULT .FONTS .CUR>>
                  <RETURN <REST .S>>)
                 (<==? <1 .S> !\,>
                  <SET FONTS (!.FONTS .CUR)>
                  <SET CUR "">
                  <SET S <REST .S>>)
                 (<==? <1 .S> !\ >          ;"spaces are not font names"
                  <SET S <REST .S>>)
                 (ELSE <SET CUR <STRING .CUR <1 .S>>>
                       <SET S <REST .S>>)>>)>>

<DEFINE FONTS-OR-DEFAULT (FONTS CUR "AUX" (L (!.FONTS .CUR)) (OUT ()))
  ;"Three fonts: text, header, comment.  A missing or empty one keeps 20FG,
    since 8.2.1 gives 20FG as THE default rather than a per-slot one."
  <REPEAT ()
    <COND (<==? <LENGTH .OUT> 3> <RETURN .OUT>)>
    <SET OUT (!.OUT <COND (<AND <NOT <EMPTY? .L>> <NOT <EMPTY? <1 .L>>>>
                           <1 .L>)
                          (ELSE "20FG")>)>
    <COND (<NOT <EMPTY? .L>> <SET L <REST .L>>)>>>

<DEFINE STRIP-XGP (JCL "AUX" (OUT "") (S .JCL))
  ;"Answer JCL with /X and /F removed, having SETG'd what they mean.  The
    era MAT would signal Unrecognized Switch on either."
  #DECL ((JCL OUT S) STRING)
  <SETG XGP? <>>
  <SETG XGP-FONTS ("20FG" "20FG" "20FG")>
  <REPEAT ()
    <COND (<EMPTY? .S> <RETURN .OUT>)
          (<AND <==? <1 .S> !\/>
                <NOT <EMPTY? <REST .S>>>
                <MEMQ <2 .S> "XxFf">>
           <SETG XGP? T>                  ;"8.2.1: /F also causes a /X"
           <COND (<MEMQ <2 .S> "Ff"> <SET S <READ-FONTS <REST .S 2>>>)
                 (ELSE <SET S <REST .S 2>>)>)
          (ELSE <SET OUT <STRING .OUT <1 .S>>> <SET S <REST .S>>)>>>

<SETG MAT
  <FUNCTION (JCL "OPT" (SIZE 1000) "AUX" STRIPPED WAS ANS)
    #DECL ((JCL) STRING (SIZE) FIX)
    <SET STRIPPED <STRIP-XGP .JCL>>
    <COND (<NOT ,XGP?> <MAT-ERA .STRIPPED .SIZE>)
          (ELSE
           <SET WAS ,TITLE2!-IMAT>
           <SETG TITLE2!-IMAT "XGP">
           <SET ANS <MAT-ERA .STRIPPED .SIZE>>
           ;"restore, but only if the run's own /T did not set it: an
             explicit /T outranks /X and its value should persist as the
             era's does"
           <COND (<=? ,TITLE2!-IMAT "XGP"> <SETG TITLE2!-IMAT .WAS>)>
           .ANS)>>>

<ENDPACKAGE>
