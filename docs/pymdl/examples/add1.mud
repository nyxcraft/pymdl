;"Chapter 35's first assembler example: an RSUBR that adds one to a FIX.
The book's examples (tests/test_book_examples.py) run with this directory as
the file root, so a chapter may <FILE-ASSEMBLE \"add1.mud\"> or <FLOAD> it."

<TITLE ADD1>
<DECLARE ("VALUE" FIX FIX)>
<MOVE B* 1 (AB)>
<ADDI B* 1>
<MOVSI A* <TYPE-CODE FIX>>
<JRST FINIS>
<END>
