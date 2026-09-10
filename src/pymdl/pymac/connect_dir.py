"""CONNECT-DIR -- connect to a directory; this machine's code for it.

compil/connect-dir.mud is the era's assembly (7005401's connect-dir): a
Tops-20 ACCES JSYS with the connect bit, over a directory STRING and an
optional password STRING, answering the directory name when it won and
#FALSE when it did not.  Nothing in the compiler tree calls it (the load
files FLOAD it for the batch driver's sake), so this peer has never run in
anger; it exists so that every piece of machine code in the tree has this
machine's code beside it.  pymdl has one file namespace and no directory
passwords, so every connect wins: the answer is the directory string."""

from .. import types as T


def connect_dir(interp, args):
    if args and isinstance(args[0], T.String):
        return args[0]
    return T.False_()
