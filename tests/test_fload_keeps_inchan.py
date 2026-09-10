"""FLOAD does not rebind INCHAN to the file it loads.

MDL 55, measured 2026-09-10 on apsim, with MUDSAV;INCH MUD holding
<SETG CH .INCHAN> <SETG NC <NEXTCHR>>:

    <FLOAD "MUDSAV;INCH MUD">   -> DONE
    <2 ,CH> <3 ,CH>             -> "READ"  INPUT      (the terminal channel)
    <==? ,CH .INCHAN>           -> T
    ,NC                         -> the ESC that activated the FLOAD command

So a form evaluated by FLOAD that reads with no channel reads the TERMINAL.
DOCTOR (9006255/muddle/doctor.ugp021) is built on it: its last form starts
the session inside the FLOAD, its first <READCHR> is "FLUSH ALTMODE", and the
conversation reads on.  pymdl bound INCHAN to the file for the duration of the
load, so that READCHR read the file's own tail and died END-OF-FILE."""

import io

import pymdl
from pymdl import unparse


def test_a_loaded_files_inchan_is_the_terminal_and_readchr_reads_it(tmp_path):
    (tmp_path / "inch.mud").write_text("<SETG CH .INCHAN>\n<SETG C <READCHR>>\n<SETG R <READ>>\n")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    ip.input_lines = ["X", "(HELLO 1 2)"]
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip), ip)
    assert ev('<FLOAD "inch.mud">') == '"DONE"'
    assert ev("<==? ,CH .INCHAN>") == "T"
    assert ev("<2 ,CH>") == '"READ"'
    assert ev(",C") == "!\\X"
    assert ev(",R") == "(HELLO 1 2)"
