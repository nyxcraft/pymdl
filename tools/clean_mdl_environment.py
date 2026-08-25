#!/usr/bin/env python3
"""Generate cleaned Markdown chapters for the MDL Programming Environment manual.

The source file in docs/mdl-environment is a raw OCR layer over a scanned PDF.
This script keeps the PDF/OCR files as the source of truth and generates a
reader-friendly chapter split that matches the style of docs/mdl.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC_DIR = ROOT / "docs" / "mdl-environment"
SOURCE = DOC_DIR / "MDL_Programming_Environment.md"


CHAPTERS = [
    ("01-overview.md", 1, "Overview of the MDL Programming Environment", range(12, 14)),
    ("02-package-system.md", 2, "The Package System", range(14, 20)),
    ("03-program-writing-debugging.md", 3, "Program Writing and Debugging Aids", range(20, 67)),
    ("04-library-system.md", 4, "The Library System", range(68, 83)),
    ("05-compiler.md", 5, "The Compiler", range(84, 108)),
    ("06-making-it-run-faster.md", 6, "Making It Run Faster", range(108, 119)),
    ("07-assembler.md", 7, "The Assembler", range(120, 128)),
    ("08-informational-aids.md", 8, "Informational Aids", range(130, 139)),
]


CHAPTER_LINKS = [
    ("00-front-matter.md", "Front Matter"),
    ("01-overview.md", "Chapter 1. Overview of the MDL Programming Environment"),
    ("02-package-system.md", "Chapter 2. The Package System"),
    ("03-program-writing-debugging.md", "Chapter 3. Program Writing and Debugging Aids"),
    ("04-library-system.md", "Chapter 4. The Library System"),
    ("05-compiler.md", "Chapter 5. The Compiler"),
    ("06-making-it-run-faster.md", "Chapter 6. Making It Run Faster"),
    ("07-assembler.md", "Chapter 7. The Assembler"),
    ("08-informational-aids.md", "Chapter 8. Informational Aids"),
    ("09-print-index.md", "Printed Index"),
]


SECTIONS = {
    "2.1": "The Theory of Lexical Blocking in MDL",
    "2.2": "Package System Overview",
    "2.2.1": "Sample PACKAGE",
    "2.3": "PACKAGE",
    "2.3.1": "ENTRY",
    "2.3.2": "USE",
    "2.3.3": "USE-DATUM",
    "2.3.4": "DROP and L-UNUSE",
    "2.3.5": "ENDPACKAGE",
    "2.3.6": "PACKAGE Restrictions",
    "2.3.7": "ENTRY Name Conflicts",
    "3.1": "Pretty-Printing",
    "3.1.1": "PPRINT Control Switches",
    "3.1.2": "Lower-level Pretty Printing",
    "3.1.3": "Ampersand Printing",
    "3.1.4": "Examining the Stack",
    "3.2": "The MDL Editor",
    "3.2.1": 'The Edit "LISTEN Loop"',
    "3.2.1.1": "The Reader",
    "3.2.1.2": "The Ampersand Printer",
    "3.2.2": "Edit Commands",
    "3.2.2.1": "General",
    "3.2.2.2": "General Commands",
    "3.2.2.3": "Movement Commands",
    "3.2.2.4": "Printing Commands",
    "3.2.2.5": "Editing Commands",
    "3.2.2.6": "Macro Facility",
    "3.2.2.7": "Cursors",
    "3.2.2.8": "Breakpoints",
    "3.2.2.9": "Edit Monitors",
    "3.2.2.10": "User-defined Edit Commands",
    "3.2.3": "Examples",
    "3.2.3.1": "Simple Editing",
    "3.2.3.2": "X and G Commands",
    "3.2.3.3": "Unconditional Breakpoints",
    "3.2.3.4": "Conditional Breakpoints",
    "3.2.4": "Edit Command Summary",
    "3.3": "Debugging and the Interpreter",
    "3.4": "Loading and Dumping",
    "3.5": "The One-step Debugger",
    "3.5.1": "MDL Debugger Command Summary",
    "3.5.2": "MDL Debugger Special Features",
    "3.6": "Execution Tracing",
    "3.6.1": "Using TRACE",
    "3.6.2": "Understanding TRACE",
    "3.7": "Monitors",
    "3.7.1": "Monitor Internals",
    "3.7.2": "Creating MONITORs",
    "3.7.3": "Monitor Events",
    "3.7.4": "Killing Monitors",
    "3.7.5": "Other Monitor Routines",
    "3.7.6": "What You Can't Do with Monitors",
    "3.8": "FINDATOM",
    "3.9": '"PINFO"',
    "3.10": "Debugging in a Run-time Environment",
    "3.10.1": "DFL",
    "3.10.2": "RDFL",
    "3.10.3": "UN-DFL",
    "3.10.4": "UNLINK",
    "3.11": "CRITIC",
    "3.11.1": "Global Problems with the Group",
    "3.11.2": "Parameter List Problems",
    "3.11.3": "Unused ATOMs",
    "3.11.4": "Function Calling Errors",
    "3.11.5": "SPECIAL/UNSPECIAL Problems",
    "3.11.6": "DECLing Problems",
    "3.11.7": "Miscellaneous",
    "3.12": "Program Environments",
    "4.1": "Program Libraries",
    "4.1.1": "Library Searching",
    "4.1.2": "Dynamic Loading",
    "4.1.3": "USE-DEFER",
    "4.1.4": "USE-TOTAL",
    "4.1.5": "Translations",
    "4.1.6": "The Library Data File",
    "4.1.7": "Run-time Switches",
    "4.1.8": "Library Utility Functions",
    "4.1.9": "Internal Library Functions",
    "4.1.10": "Library Maintenance",
    "4.2": "The Pure-mapping Library",
    "4.2.1": "The Demon",
    "4.2.2": "User Programs",
    "4.2.2.1": "Listing Functions",
    "4.2.2.2": "Find Functions",
    "4.2.2.3": "Other Functions",
    "4.2.3": "Using DBMAIN",
    "4.2.4": "Garbage Collection",
    "4.2.5": "Internal Structure",
    "5.1": "Interfacing to the Compiler",
    "5.1.1": "Compiler Functions",
    "5.1.2": "Compiler Switches",
    "5.2": "COMBAT",
    "5.2.1": "User Interface",
    "5.2.1.1": "Symbolic Input",
    "5.2.1.2": "Filenames",
    "5.2.1.3": "Text",
    "5.2.2": "Combat Questions",
    "5.2.3": "Requesting Compilations",
    "5.2.4": "'How to Run' Options",
    "5.2.5": "User Tailoring",
    "5.2.5.1": "Tailor Files",
    "5.2.5.2": "Create Type",
    "5.2.5.3": "Print Type",
    "5.2.5.4": "Delete Type",
    "5.2.5.5": "Alter Type",
    "5.2.5.6": "Load Tailor, Replace Tailor",
    "5.2.5.7": "Xerox Tailor",
    "5.3": "The Compiler (Internals)",
    "5.3.1": "How It Works",
    "5.3.1.1": "COMPILE and COMPILE-GROUP",
    "5.3.2": "Modeling Pass",
    "5.3.3": "Analysis Pass",
    "5.3.4": "The Type Analysis Model",
    "5.3.5": "Life-and-Death Analysis",
    "5.3.6": "The Variable Allocation Pass",
    "5.3.7": "The Code Generation Pass",
    "6.1": "GLUE",
    "6.1.1": "How to Glue",
    "6.1.2": "GLUE as a Program",
    "6.2": "Glue Bits",
    "6.3": "PDUMP",
    "6.4": "SUBRFY",
    "6.5": "Purification",
    "6.5.1": "Purifying RSUBRs",
    "6.5.2": "Purifying an Environment",
    "6.5.3": "Purification Summary",
    "6.6": "TEMPLATEs",
    "6.6.1": "Use of TEMPLATEs",
    "6.6.2": "Assembly of TEMPLATEs",
    "7.1": "The Assembler",
    "7.1.1": "General Organization",
    "7.1.2": "The Assembler as a Program",
    "7.1.3": "Format of Assembler's Source",
    "7.1.4": "Instruction Assembly",
    "7.1.5": "Initial Symbols",
    "7.1.6": "Macro Writing",
    "7.1.7": "Pseudo Operations",
    "7.1.8": "The Type RSUBR",
    "7.1.9": "Writing Gluable RSUBRs",
    "7.2": "Debugging Binary Code",
    "7.3": "Unassembling Binary Code",
    "8.1": "File Comparison and Checking with MUDCOM",
    "8.2": "The MDL Listing Program MAT",
    "8.2.1": "MAT Switches",
    "8.2.2": "Subtitles",
    "8.2.3": "MAT Definition",
    "8.2.4": "MAT Record Files",
    "8.3": "The MDL-IPC Device Interface MUDINQ",
}


TITLE_BY_LOWER = {v.lower(): (k, v) for k, v in SECTIONS.items()}


def parse_pages(raw: str) -> dict[int, list[str]]:
    pages: dict[int, list[str]] = {}
    current: int | None = None
    for line in raw.splitlines():
        marker = re.fullmatch(r"<!-- page (\d+) -->", line.strip())
        if marker:
            current = int(marker.group(1))
            pages[current] = []
            continue
        if current is not None:
            pages[current].append(line)
    return pages


def basic_cleanup(line: str) -> str:
    line = line.replace("Y\u00a5!", "Y!")
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2014": "--",
        "\u2013": "--",
        "\u00a2": "<",
        "\u20ac": "<",
        "\u00a3": ".",
        "\u00a5": "Y",
        "\u00a7": "$",
        "\u00ab": "<",
        "\u00bb": ".",
        "\u00ae": "*",
        "\u2122": '"',
        "\u00a9": "",
        "\u00b0": "'",
        "\u00e9": "e",
        "\ufb01": "fi",
        "\ufb02": "fl",
    }
    for old, new in replacements.items():
        line = line.replace(old, new)

    line = line.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    line = line.replace("`", "'")
    line = line.replace("§.", "5.")
    line = line.replace(" . ", ". ")
    line = line.replace(" ,", ",")
    line = line.replace(" ;", ";")
    line = re.sub(r"\s+", " ", line.strip())
    line = re.sub(r"\s+\|$", "", line)

    # OCR variants of MDL. Keep this deliberately targeted.
    mdl_variants = [
        "MIDI",
        "MID!",
        "MIDL",
        "MDI",
        "MD1",
        "M1DL",
        "M11",
        "M1",
        "M101",
        "M191",
        "MOO",
        "MUL",
        "MIL",
        "MII",
        "MIOL",
        "MOL",
        "Mbt",
        "Mbl",
        "MbI",
        "Mii",
        "Mi",
        "Mit",
        "Min",
        "Mpt",
        "MpI",
        "Mp1",
        "Mp",
        "Mdl",
    ]
    for token in mdl_variants:
        line = re.sub(rf"\b{re.escape(token)}\b\.?", "MDL", line)

    word_replacements = [
        (r"\bI['l1\[]?S\b", "ITS"),
        (r"\bI'l'S\b", "ITS"),
        (r"\bTTS\b", "ITS"),
        (r"\bTENFX\b", "TENEX"),
        (r"\bTOPS-?2O\b", "TOPS-20"),
        (r"\bTOPS-?ZO\b", "TOPS-20"),
        (r"\bFUNCT IONs\b", "FUNCTIONs"),
        (r"\bFUNCT ION\b", "FUNCTION"),
        (r"\bFUNCT TON\b", "FUNCTION"),
        (r"\bFUNCTIONs\b", "FUNCTIONs"),
        (r"\bMIDLs\b", "MDLs"),
        (r"\bMDIL\b", "MDL"),
        (r"\bMDs\b", "MDLs"),
        (r"\bRSUBRs\b", "RSUBRs"),
        (r"\bOBLTST\b", "OBLIST"),
        (r"\bOBL1ST\b", "OBLIST"),
        (r"\bLVALs\b", "LVALs"),
        (r"\bGVALs\b", "GVALs"),
        (r"\bSPECTAL\b", "SPECIAL"),
        (r"\bUNSPEC TAL\b", "UNSPECIAL"),
        (r"\bSAV\s*\$V\b", "SAV"),
        (r"\bF\s*IXUP\b", "FIXUP"),
        (r"\bF\s*EXUP\b", "FIXUP"),
        (r"\bFTX\b", "FIX"),
        (r"\bFiXs\b", "FIXes"),
        (r"\bTYPEs\b", "TYPEs"),
        (r"\bATOMs\b", "ATOMs"),
        (r"\bSUBRs\b", "SUBRs"),
        (r"\bFSUBRs\b", "FSUBRs"),
        (r"\bLISP\b", "Lisp"),
        (r"\bcach\b", "each"),
        (r"\bCach\b", "Each"),
        (r"\bcither\b", "either"),
        (r"\bCither\b", "Either"),
        (r"\bclement\b", "element"),
        (r"\bClement\b", "Element"),
        (r"\bclements\b", "elements"),
        (r"\bClements\b", "Elements"),
        (r"\bcxample\b", "example"),
        (r"\bCxample\b", "Example"),
        (r"\bcxamples\b", "examples"),
        (r"\bcxists\b", "exists"),
        (r"\bCxists\b", "Exists"),
        (r"\bcxisting\b", "existing"),
        (r"\bcxamined\b", "examined"),
        (r"\bCxamined\b", "Examined"),
        (r"\bcxamine\b", "examine"),
        (r"\bCxamine\b", "Examine"),
        (r"\bcxamining\b", "examining"),
        (r"\bcxamines\b", "examines"),
        (r"\bCxamines\b", "Examines"),
        (r"\bcxecutable\b", "executable"),
        (r"\bcxecution\b", "execution"),
        (r"\bcxceptions\b", "exceptions"),
        (r"\bcxactly\b", "exactly"),
        (r"\bcxtremely\b", "extremely"),
        (r"\bcxtreme\b", "extreme"),
        (r"\bcxpand\b", "expand"),
        (r"\bcxpanded\b", "expanded"),
        (r"\bcxpensive\b", "expensive"),
        (r"\bexccuted\b", "executed"),
        (r"\bexccute\b", "execute"),
        (r"\bexccution\b", "execution"),
        (r"\bexccptions\b", "exceptions"),
        (r"\bcntire\b", "entire"),
        (r"\bCntire\b", "Entire"),
        (r"\bcntry\b", "entry"),
        (r"\bCntry\b", "Entry"),
        (r"\bentrics\b", "entries"),
        (r"\bEntrics\b", "Entries"),
        (r"\bgencral\b", "general"),
        (r"\bGencral\b", "General"),
        (r"\bgencrates\b", "generates"),
        (r"\bgencrator\b", "generator"),
        (r"\bgencrated\b", "generated"),
        (r"\bdeseribed\b", "described"),
        (r"\bdeseribes\b", "describes"),
        (r"\bdeseription\b", "description"),
        (r"\bsume\b", "same"),
        (r"\bSume\b", "Some"),
        (r"\bsme\b", "same"),
        (r"\bwnless\b", "unless"),
        (r"\bund\b", "and"),
        (r"\bUnd\b", "And"),
        (r"\bupon\b", "upon"),
        (r"\bwhich-provides\b", "which provides"),
        (r"\bAtthe\b", "At the"),
        (r"\batthe\b", "at the"),
        (r"\b1s\b", "is"),
        (r"\bts\b", "is"),
        (r"\b1tis\b", "It is"),
        (r"\bItis\b", "It is"),
        (r"\bisa\b", "is a"),
        (r"\bisan\b", "is an"),
        (r"\bisof\b", "is of"),
        (r"\bisane\b", "is one"),
        (r"\bofthe\b", "of the"),
        (r"\bofa\b", "of a"),
        (r"\bfora\b", "for a"),
        (r"\bint the\b", "into the"),
        (r"\blo\b", "to"),
        (r"\bIfthe\b", "If the"),
        (r"\bIFthe\b", "If the"),
        (r"\bIfa\b", "If a"),
        (r"\bIfan\b", "If an"),
        (r"\bIhis\b", "This"),
        (r"\bUhis\b", "This"),
        (r"\bUhere\b", "There"),
        (r"\bUhe\b", "The"),
        (r"\b'the\b", "the"),
        (r"\b'The\b", "The"),
        (r"\bIhe\b", "The"),
        (r"\b'lhe\b", "The"),
        (r"\blhe\b", "The"),
        (r"\bWhe\b", "The"),
        (r"\b‘To\b", "To"),
        (r"\bTu\b", "To"),
        (r"\bwo\b", "to"),
        (r"\bw\b", "to"),
        (r"\btoa\b", "to a"),
        (r"\btw\b", "to"),
        (r"\bintw\b", "into"),
        (r"\binto a\b", "into a"),
        (r"\bafler\b", "after"),
        (r"\bafom\b", "atom"),
        (r"\bATOM Whose\b", "ATOM whose"),
        (r"\ban ATOM Whose\b", "an ATOM whose"),
        (r"\barguinent\b", "argument"),
        (r"\barguinents\b", "arguments"),
        (r"\barewnents\b", "arguments"),
        (r"\bafons\b", "atoms"),
        (r"\batomn\b", "atom"),
        (r"\baiom\b", "atom"),
        (r"\baiwm\b", "atom"),
        (r"\baionr\b", "atom"),
        (r"\batonr\b", "atom"),
        (r"\balom\b", "atom"),
        (r"\bA1OM\b", "ATOM"),
        (r"\bafum\b", "atom"),
        (r"\bafon\b", "atom"),
        (r"\bfiow-many\b", "how-many"),
        (r"\bhowmany\b", "how-many"),
        (r"\bdeseriplion\b", "description"),
        (r"\bDescription\b", "Description"),
        (r"\bdebugge?r\b", "debugger"),
        (r"\bDebugee?r\b", "Debugger"),
        (r"\bdchugging\b", "debugging"),
        (r"\bDchugging\b", "Debugging"),
        (r"\bDebugeing\b", "Debugging"),
        (r"\bDchugee?r\b", "Debugger"),
        (r"\bwiready\b", "unready"),
        (r"\bIibrary\b", "library"),
        (r"\blibrarics\b", "libraries"),
        (r"\bdircctorics\b", "directories"),
        (r"\bdircctories\b", "directories"),
        (r"\bdircetory\b", "directory"),
        (r"\bJibrary\b", "library"),
        (r"\bJiles\b", "files"),
        (r"\bJeft\b", "left"),
        (r"\bJengrh\b", "length"),
        (r"\bscarch\b", "search"),
        (r"\bScarch\b", "Search"),
        (r"\bscarched\b", "searched"),
        (r"\bsec\b", "see"),
        (r"\bSce\b", "See"),
        (r"\btruc\b", "true"),
        (r"\bFALSE\b", "FALSE"),
        (r"\bnan-LEGAL\?\b", "non-LEGAL?"),
        (r"\bnon-FALSE\b", "non-FALSE"),
        (r"\bnon-standard\b", "non-standard"),
        (r"\bpre-loaded\b", "preloaded"),
        (r"\bpreload\b", "preload"),
        (r"\bco ntaining\b", "containing"),
        (r"\bacccomodate\b", "accommodate"),
        (r"\baccomodate\b", "accommodate"),
        (r"\bass'ming\b", "assuming"),
        (r"\bfuxzy\b", "fuzzy"),
        (r"\bCude\b", "Code"),
        (r"\bResides\b", "Besides"),
        (r"\bsecand\b", "second"),
        (r"\bIeft\b", "left"),
        (r"\bisnot\b", "is not"),
        (r"\bdo[ec]s\b", "does"),
        (r"\bdoesn[' ]t\b", "doesn't"),
        (r"\bdoc\b", "do"),
        (r"\bdocs\b", "does"),
        (r"\bdoesn\b", "doesn't"),
        (r"\bwas be\b", "must be"),
        (r"\bmust have been\b", "must have been"),
        (r"\bMust have\b", "Most have"),
        (r"\bonc\b", "one"),
        (r"\bOnc\b", "One"),
        (r"\bnou\b", "no"),
        (r"\bnurmally\b", "normally"),
        (r"\bnormaliy\b", "normally"),
        (r"\bcummand\b", "command"),
        (r"\bcummands\b", "commands"),
        (r"\bcommiutd\b", "command"),
        (r"\bgecurrences\b", "occurrences"),
        (r"\bindivator\b", "indicator"),
        (r"\bnew-siructure\b", "new-structure"),
        (r"\bJooks\b", "looks"),
        (r"\bJook\b", "look"),
        (r"\bbefure\b", "before"),
        (r"\bFister\b", "faster"),
        (r"\bFist\b", "fast"),
        (r"\bfiinctions\b", "functions"),
        (r"\bficld\b", "field"),
        (r"\btubs\b", "tabs"),
        (r"\batguments\b", "arguments"),
        (r"\bckxample\b", "example"),
        (r"\bIeave\b", "leave"),
        (r"\bAow-many\b", "how-many"),
        (r"\bstarizfix\b", "start:fix"),
        (r"\bJefi\b", "left"),
        (r"\binargin\b", "margin"),
        (r"\bJibrary\b", "library"),
        (r"\bPNAMF\b", "PNAME"),
        (r"\bgual\b", "goal"),
        (r"\bsulution\b", "solution"),
        (r"\blime\b", "time"),
        (r"\bluaded\b", "loaded"),
        (r"\bemny\b", "entry"),
        (r"\bfternal\b", "internal"),
        (r"\bentn\b", "entry"),
        (r"\bather\b", "other"),
        (r"\bprogranr-cniry\b", "program-entry"),
        (r"\bprogranrentry\b", "program-entry"),
        (r"\bremuins\b", "remains"),
        (r"\bsumple\b", "sample"),
        (r"\bMi\. PACKAGE\b", "MDL PACKAGE"),
        (r"\bwame\b", "name"),
        (r"\bmame\b", "name"),
        (r"\bsiz[eé]\b", "size"),
        (r"\buf\b", "of"),
        (r"\bsoine\b", "some"),
        (r"\basynonym\b", "a synonym"),
        (r"\baccumulated\b", "accumulated"),
        (r"\bpreviuusly\b", "previously"),
        (r"\bcxampic\b", "example"),
        (r"\blenethy\b", "lengthy"),
        (r"\bViefore\b", "Before"),
        (r"\bPoomp\b", "Pcomp"),
        (r"\bPOUMP\b", "PDUMP"),
        (r"\bPURTFY\b", "PURIFY"),
        (r"\btables\b", "tables"),
        (r"\bprogramms\b", "programs"),
        (r"\binte\b", "into"),
        (r"\bacall\b", "a call"),
        (r"\batype\b", "a type"),
        (r"\bsce\b", "see"),
        (r"\bSce\b", "See"),
        (r"\bwf\b", "of"),
        (r"\bsofiware\b", "software"),
        (r"\bcditor\b", "editor"),
        (r"\bcrror\b", "error"),
        (r"\bcrror\b", "error"),
        (r"\bcumulation\b", "cumulation"),
        (r"\bctc\.\b", "etc."),
        (r"\bwhuse\b", "whose"),
        (r"\baumber\b", "number"),
        (r"\bbenveen\b", "between"),
        (r"\bjuside\b", "inside"),
        (r"\bDeseriplion\b", "Description"),
        (r"\bdeseription\b", "description"),
        (r"\bFxamples\b", "Examples"),
        (r"\bFxample\b", "Example"),
        (r"\bverbuse\b", "verbose"),
        (r"\bbeluw\b", "below"),
        (r"\bfo mean\b", "to mean"),
        (r"\baf\b", "of"),
        (r"\bcuse\b", "case"),
        (r"\bobjeet\b", "object"),
        (r"\bmunad\b", "monad"),
        (r"\bcnough\b", "enough"),
        (r"\blovkahead\b", "lookahead"),
        (r"\bformal\b", "format"),
        (r"\bJeff-inargin\b", "left-margin"),
        (r"\bJeffemurgin\b", "left-margin"),
        (r"\bleft-mmargin\b", "left-margin"),
        (r"\bcolwnn\b", "column"),
        (r"\blefi-margin\b", "left-margin"),
        (r"\bright-marginifix\b", "right-margin:fix"),
        (r"\bfiow-many\b", "how-many"),
        (r"\bgalom\b", "atom"),
        (r"\balam\b", "atom"),
        (r"\bslart\b", "start"),
        (r"\bcolunin\b", "column"),
        (r"\bFRTIYPE\b", "FRTYPE"),
        (r"\bForcxample\b", "For example"),
        (r"\bIcaving\b", "leaving"),
        (r"\bsct\b", "set"),
        (r"\bobjecss\b", "objects"),
        (r"\bAPRIMTYPE\b", "A PRIMTYPE"),
        (r"\bAFIX\b", "A FIX"),
        (r"\bLTSTs\b", "LISTs"),
        (r"\buther\b", "other"),
        (r"\bhus\b", "has"),
        (r"\btikes\b", "takes"),
        (r"\birguments\b", "arguments"),
        (r"\bureuments\b", "arguments"),
        (r"\bwane\b", "name"),
        (r"\bmanne\b", "name"),
        (r"\bSizecfix\b", "size:fix"),
        (r"\bisizesfix\b", "isize:fix"),
        (r"\bublist\b", "OBLIST"),
        (r"\boblist\b", "OBLIST"),
        (r"\bpragrams\b", "programs"),
        (r"\bfour an RPACKAGE\b", "for an RPACKAGE"),
        (r"\bouside\b", "outside"),
        (r"\bpul\b", "put"),
        (r"\bafier\b", "after"),
        (r"\bregardiess\b", "regardless"),
        (r"\bsanie\b", "same"),
        (r"\bboli\b", "both"),
    ]
    for pattern, repl in word_replacements:
        line = re.sub(pattern, repl, line)

    line = re.sub(r"(^|[.!?]\s+)'he\b", r"\1The", line)
    line = re.sub(r"\s'he\b", " the", line)
    line = re.sub(r"\b'This\b", "This", line)
    line = re.sub(r"\b'These\b", "These", line)
    line = line.replace(".*", '."')
    line = line.replace(">>>>", ">>>")
    line = line.replace("X!-YY!-PACKAGE!-", "X!-Y!-PACKAGE!-")
    line = line.replace("Z!-TYY!-Y1-PACKAGE!-", "Z!-IY!-Y!-PACKAGE!-")
    line = line.replace("Z!-TY!-Y1-PACKAGE!-", "Z!-IY!-Y!-PACKAGE!-")
    line = line.replace("F IXUP", "FIXUP")
    line = line.replace("DF L", "DFL")
    line = re.sub(r'^"PACKAGE\b(?=.*:)', "<PACKAGE", line)

    line = re.sub(r"\bMDL\.(?=\s+[a-z])", "MDL", line)
    line = re.sub(r"\bMDL,\s+(?=(?:program|COMMENT|object|function))", "MDL ", line)

    # Repair common OCR angle-bracket starts in MDL forms.
    line = re.sub(r"^([CSc\"'])([A-Z0-9&*?!:+./<,-][^<>]*>)", r"<\2", line)
    line = re.sub(r"(?<!<)\b([CSc])([A-Z][A-Z0-9&*?!:+./-]*(?:\s+[^<>]*)?>)", r"<\2", line)
    line = re.sub(r'"([A-Z][A-Z0-9&*?!:+./-]*(?:\s+[^<>]*)?>)', r"<\1", line)
    line = line.replace("<<OLPP", "<COLPP")
    line = line.replace("<<ETG", "<SETG")
    line = line.replace("<<ET", "<SET")
    line = line.replace("<<IXBIT", "<SIXBIT")
    line = line.replace("<<QUOZE", "<SQUOZE")
    line = line.replace("<<TATUS", "<STATUS")
    known_forms = [
        "PACKAGE",
        "ENTRY",
        "DEFINE",
        "USE",
        "ENDPACKAGE",
        "EDIT",
        "ERRET",
        "RETRY",
        "FRAMES",
        "FR&",
        "FRATM",
        "FRLVAL",
        "FREVAL",
        "FRTYPE",
        "GROUP-LOAD",
        "GROUP-DUMP",
        "DEBUG",
        "HELP",
        "REPAIR",
        "TRACE",
        "UNTRACE",
        "PCK-USES",
        "DFL",
        "RDFL",
        "UN-DFL",
        "CRITIC-NOTES",
        "EVAL-WHEN",
        "PACKAGE-FIND",
        "ENTRY-FIND",
        "DEFER-FIND",
        "LIB-GC",
        "SPEC-FIND",
        "DELETE",
        "GET-FILE",
        "STATUS",
        "GROUP-GLUE",
        "PDUMP",
        "SUBRFY",
        "KILL-SUBRFY",
        "GROUP-PURIFY",
        "CLEANUP",
        "PRINT-CLEANUP",
        "KILL:PURITY",
        "TEMPLATE",
        "ASSEMBLE",
        "FIELD",
        "STACK",
        "DMOVE",
        "IF-NEEDED",
        "FREEZE",
        "UNASSEMBLE",
    ]
    for atom in known_forms:
        line = re.sub(rf"^[CS]({re.escape(atom)}\b.*)$", r"<\1>", line)
    line = re.sub(r'^"([A-Z][A-Z0-9?!:+./-]+\b.*>)$', r"<\1", line)
    line = re.sub(r'^[iI](".*")$', r";\1", line)
    line = re.sub(r'^:"', r';"', line)
    line = line.replace(">>>>", ">>>")
    line = re.sub(r"<\s+", "<", line)
    line = re.sub(r"\s+>", ">", line)
    line = line.replace("<=", "<=").replace("=>", "=>")

    # Tesseract often read the dollar prompt/escape marker as S or F at EOL.
    line = re.sub(r">[SF]\s*$", r">$", line)

    return line.strip()


def is_noise(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if re.search(
        r"Programming (?:Environment|environment|nvironment|Fnvironment|Favironment|kavironment|knvirgunent|linvironment|l:nvironment|\[nvironment|\[environment)",  # noqa: E501
        stripped,
    ) and not re.match(r"^\d+\.", stripped):
        return True
    if re.search(
        r"Progran\w* (?:Environment|environment|nvironment|\[nvironment)", stripped
    ) and not re.match(r"^\d+\.", stripped):
        return True
    if stripped.startswith(("<", "#", ";", '"', ":", "(", ".", ",")):
        return False
    if stripped in {"---", "|", "_", "}", "{", "l", "i", "j", "q", "+", "=", "ee eT", "ment ei ee"}:
        return True
    if re.fullmatch(r"[|_=;:,.\\/\- '\"`]+", stripped):
        return True
    if re.fullmatch(r"\d+", stripped):
        return True
    if re.fullmatch(r"\d+\.0", stripped):
        return True
    if "Table of Contents" in stripped:
        return True
    if re.fullmatch(r"(INTRODUCTION|ACK NOWLEDGMENTS|ACKNOWLEDGMENTS|NOTATION)", stripped):
        return True
    # Running headers/footers such as "3.2 The MDL Editor" or "The MDL Editor 3.2".
    if re.match(r"^\d+(?:\.\d+)+\s+['\"]?[A-Z]", stripped) and not re.match(
        r"^\d+(?:\.\d+)+\.\s+", stripped
    ):
        return True
    if re.match(r"^[A-Z][A-Za-z0-9 \"'(),/-]+ \d+(?:\.\d+)?\s*$", stripped):
        return True
    if re.match(r"^\d+\s+[A-Z][A-Za-z0-9 \"'(),/-]+$", stripped):
        return True
    compact = re.sub(r"[^A-Za-z0-9. ]+", "", stripped).strip()
    section_titles = {title for title in SECTIONS.values()}
    natural_title = bool(re.fullmatch(r"[A-Z][A-Za-z0-9 \"'(),/-]+", compact))
    if compact in section_titles:
        return True
    for title in section_titles:
        if title in compact and re.search(r"\d", compact) and len(compact) < len(title) + 10:
            return True
        if natural_title and title in compact and len(compact) < len(title) + 8:
            return True
    if re.fullmatch(r"[A-Za-z\]\[]+\s+(?:CRITIC|COMBAT|The Assembler)", stripped):
        return True
    return False


def normalize_section_number(num: str, title: str) -> tuple[str, str] | None:
    num = num.rstrip(".")
    title = basic_cleanup(title).rstrip(".")
    title = re.sub(r"\s+", " ", title)

    title_fixes = {
        "Simple Editina": "Simple Editing",
        "Unconditional breakpoints": "Unconditional Breakpoints",
        "Conditional Breakpoints": "Conditional Breakpoints",
        "Function calling errors": "Function Calling Errors",
        "Paramever list problems": "Parameter List Problems",
        "SPECIAL/UNSPECIAL problems": "SPECIAL/UNSPECIAL Problems",
        "DECLing problems": "DECLing Problems",
        "User interface": "User Interface",
        "Symbolic input": "Symbolic Input",
        "Tailor files": "Tailor Files",
        "Create type": "Create Type",
        "Print type": "Print Type",
        "Delete type": "Delete Type",
        "Alter type": "Alter Type",
        "Load tailor, Replace tailor": "Load Tailor, Replace Tailor",
        "Xerox tailor": "Xerox Tailor",
        "How it Works": "How It Works",
        "Instriction Assembly": "Instruction Assembly",
        "Macro Writing": "Macro Writing",
        "The MDL-IPC Device Interface MUDINO": "The MDL-IPC Device Interface MUDINQ",
        "The MDL-IPC Device Interface MUDINQ": "The MDL-IPC Device Interface MUDINQ",
        "The MDL Listing Program MAT": "The MDL Listing Program MAT",
    }
    title = title_fixes.get(title, title)

    if title.lower() in TITLE_BY_LOWER:
        expected_num, expected_title = TITLE_BY_LOWER[title.lower()]
        return expected_num, expected_title
    if num in SECTIONS:
        return num, SECTIONS[num]
    return None


def heading_for(line: str) -> str | None:
    candidate = re.sub(r"^[|&=;:_.,\-\s]+", "", line)
    if not re.match(r"^\d", candidate):
        candidate = re.sub(r"^[^0-9]{1,6}(?=\d)", "", candidate)
    match = re.match(r"^(\d+(?:\.\d+)*)(?:[.,])?\s+(.+?)\s*$", candidate)
    if not match:
        return None
    normalized = normalize_section_number(match.group(1), match.group(2))
    if not normalized:
        return None
    num, title = normalized
    level = min(num.count(".") + 1, 6)
    return f"{'#' * level} {num}. {title}"


def is_chapter_title(line: str, chapter_num: int) -> bool:
    candidate = re.sub(r"^[|&=;:_.,\-\s]+", "", basic_cleanup(line))
    return bool(re.match(rf"^{chapter_num}\.\s+", candidate))


def strip_page_furniture(lines: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in lines:
        line = basic_cleanup(raw)
        if heading_for(line):
            cleaned.append(line)
            continue
        if is_noise(line):
            continue
        cleaned.append(line)
    return cleaned


def coalesce_blank_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    previous_blank = True
    for line in lines:
        blank = not line.strip()
        if blank and previous_blank:
            continue
        out.append(line.rstrip())
        previous_blank = blank
    while out and not out[-1].strip():
        out.pop()
    return out


def looks_like_code(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if stripped.startswith(("#", ";")):
        return True
    if stripped.startswith('"') and stripped.endswith('"'):
        return True
    if stripped.startswith("<") and not re.match(r"^<https?://", stripped):
        return True
    if re.search(r">\$$", stripped):
        return True
    if re.match(r"^[.,][A-Z0-9?!&*:+./-]+(?:\s|$)", stripped):
        return True
    if re.match(r"^[A-Z0-9?!&*:+./-]+>\$$", stripped):
        return True
    return False


def format_body(lines: list[str]) -> list[str]:
    out: list[str] = []
    seen_headings: set[str] = set()
    for line in lines:
        if not line:
            out.append("")
            continue
        heading = heading_for(line)
        if heading:
            if heading in seen_headings:
                continue
            seen_headings.add(heading)
            if out and out[-1] != "":
                out.append("")
            out.append(heading)
            out.append("")
            continue
        if line.startswith("-- "):
            line = "- " + line[3:]
        elif line.startswith("- "):
            pass
        elif line.startswith("= "):
            line = "- " + line[2:]
        elif re.match(r"^[0-9][.,]\s", line):
            line = re.sub(r"^([0-9])[,]\s", r"\1. ", line)
        if looks_like_code(line):
            out.append("    " + line)
        else:
            out.append(line)
    return coalesce_blank_lines(out)


def lines_for_pages(pages: dict[int, list[str]], nums: range) -> list[str]:
    lines: list[str] = []
    for num in nums:
        lines.extend(pages.get(num, []))
        lines.append("")
    return lines


def write(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(coalesce_blank_lines(lines)) + "\n", encoding="utf-8")


def front_matter(pages: dict[int, list[str]]) -> list[str]:
    intro = format_body(strip_page_furniture(pages[6]))
    acknowledgments = format_body(strip_page_furniture(pages[8]))
    notation = format_body(strip_page_furniture(pages[10]))

    # These few pages are short enough to repair more directly than by piling
    # on global OCR rules.
    intro = [
        line.replace(
            'The MDL language is described in "The MDL Programming |_anguage" [3]',
            'The MDL language is described in "The MDL Programming Language" [3]',
        )
        .replace(
            "The MDL language is described in \"The MDL Programming |_anguage' [3]",
            'The MDL language is described in "The MDL Programming Language" [3]',
        )
        .replace("in addition w the language", "in addition to the language")
        .replace(
            "software written in the language which facilitates",
            "software written in the language which facilitates",
        )
        .replace('"Ihe MDL Programming language."', '"The MDL Programming Language,"')
        .replace('Programming language."', 'Programming Language,"')
        .replace('"Nhe MDL Programming |.anguage,"', '"The MDL Programming Language,"')
        .replace("'The imagined reader", "The imagined reader")
        .replace("programs in MDL 'The", "programs in MDL. The")
        .replace("(at least to some degree).and", "(at least to some degree), and")
        .replace("'TOPS-20", "TOPS-20")
        .replace("MDL. users", "MDL users")
        .replace("now propuses", "now proposes")
        .replace("programs in MDL, possibly even", "programs in MDL, possibly even")
        .replace("MD packages", "MDL packages")
        .replace("with the I'S", "with the ITS")
        for line in intro
    ]
    acknowledgments = [
        line.replace('Must have been "touched"', 'Most have been "touched"')
        .replace("'The programs", "The programs")
        .replace("(Must of the documentation", "(Most of the documentation")
        .replace("peuple", "people")
        .replace("Bruce Danicls", "Bruce Daniels")
        .replace("Mare Flank", "Marc Blank")
        .replace("David L.cbling", "David Lebling")
        .replace("Jocl Beres", "Joel Beres")
        .replace("Programming Vechnology Division", "Programming Technology Division")
        .replace("M.LT.", "M.I.T.")
        .replace("MI'I-19MS", "MIT-DMS")
        .replace("1D documents", "MDL documents")
        for line in acknowledgments
    ]
    notation = [
        line.replace("actwal", "actual")
        .replace("Mil. functions", "MDL functions")
        .replace("In-such", "In such")
        .replace("uppears", "appears")
        .replace("something else -+", "something else --")
        .replace("variuble", "variable")
        .replace("c/iannel", "channel")
        .replace("spe is its MDL type", "type is its MDL type")
        .replace("'type' deaalean", "'type' boolean")
        .replace("arguinent that ts only", "argument that is only")
        .replace("Mbl_are", "MDL are")
        .replace("fiml fama", "fnm1 fnm2")
        .replace("frmil ,fnm2", "fnm1 fnm2")
        .replace("frmil,fnm2", "fnm1 fnm2")
        .replace("'The analogous", "The analogous")
        .replace("faum2", "fnm2")
        .replace("acec-an", "access")
        .replace("[1S version", "ITS version")
        for line in notation
    ]

    toc = [
        "## Contents",
        "",
        *[f"- [{title}]({filename})" for filename, title in CHAPTER_LINKS],
        "",
        "## Introduction",
        "",
        *intro,
        "",
        "## Acknowledgments",
        "",
        *acknowledgments,
        "",
        "## Notation",
        "",
        *notation,
    ]
    return [
        "# The MDL Programming Environment",
        "",
        "P. David Lebling",
        "",
        "MIT Laboratory for Computer Science",
        "",
        "May 1980",
        "",
        "> Cleaned from the OCR text layer of `MDL_Programming_Environment.pdf`.",
        "> The scanned PDF remains the authority for unclear readings.",
        "",
        *toc,
    ]


def chapter_file(
    pages: dict[int, list[str]], chapter_num: int, title: str, page_range: range
) -> list[str]:
    raw_lines = strip_page_furniture(lines_for_pages(pages, page_range))
    body: list[str] = []
    skipping_chapter_heading = True
    skip_continuation = False
    for line in raw_lines:
        if skipping_chapter_heading and is_chapter_title(line, chapter_num):
            skipping_chapter_heading = False
            skip_continuation = chapter_num == 1
            continue
        if skip_continuation:
            # Chapter 1's title wraps across two OCR lines.
            skip_continuation = False
            continue
        body.append(line)
    return [
        f"# Chapter {chapter_num}. {title}",
        "",
        *format_body(body),
    ]


def index_file(pages: dict[int, list[str]]) -> list[str]:
    lines = strip_page_furniture(lines_for_pages(pages, range(140, 143)))
    out = ["# Printed Index", "", *format_body(lines)]
    return out


def landing_index() -> list[str]:
    lines = [
        "# The MDL Programming Environment",
        "",
        "P. David Lebling, MIT Laboratory for Computer Science, May 1980.",
        "",
        "This directory contains a cleaned Markdown split of the scanned manual, plus the original PDF and raw OCR layer.",  # noqa: E501
        "",
        "## Chapters",
        "",
    ]
    for filename, title in CHAPTER_LINKS:
        lines.append(f"- [{title}]({filename})")
    return lines


def readme() -> list[str]:
    return [
        "# The MDL Programming Environment (Lebling, 1980)",
        "",
        'The **second** MDL manual -- the companion to `docs/mdl/` (*The MDL Programming Language*, Galley & Pfister). It documents what the language manual omits and defers to "Lebling (1979)": the package system (`PACKAGE`/`ENTRY`/`USE`/...), the `EDIT`or, pretty-printer (`PPRINT`/`PP`), `TRACE`, monitors, `CRITIC`, the library system (`USE-DEFER`/`USE-TOTAL`/`DBMAIN`), the compiler interface (`COMBAT`/`COMPILE`), and `GLUE`/`PDUMP`/`SUBRFY`.',  # noqa: E501
        "",
        "- Start at [`index.md`](index.md) for the cleaned chapter split.",
        "- `MDL_Programming_Environment.pdf` is the original scanned PDF (P. David Lebling, MIT LCS, May 1980; 142 pp).",  # noqa: E501
        "- `MDL_Programming_Environment.md` is the raw OCR text layer (tesseract 5.3.4), one block per scanned page with `<!-- page N -->` markers.",  # noqa: E501
        "- `tools/clean_mdl_environment.py` regenerates the cleaned Markdown from the raw OCR.",
        "",
        "The cleaned files are still OCR-derived. The PDF is authoritative whenever a word, form, or page layout looks suspect.",  # noqa: E501
    ]


def main() -> None:
    pages = parse_pages(SOURCE.read_text(encoding="utf-8"))
    write(DOC_DIR / "00-front-matter.md", front_matter(pages))
    for filename, chapter_num, title, page_range in CHAPTERS:
        write(DOC_DIR / filename, chapter_file(pages, chapter_num, title, page_range))
    write(DOC_DIR / "09-print-index.md", index_file(pages))
    write(DOC_DIR / "index.md", landing_index())
    write(DOC_DIR / "README.md", readme())


if __name__ == "__main__":
    main()
