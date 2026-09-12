# Appendix I. Topic and name indexes

Use the topic index to find the vocabulary for a subject, then the name
index to reach its explanation. All links lead to material in this book.
Bold links in the language name index identify primary descriptions; other
links identify additional discussions. Section numbers are the identifiers
used in those chapters.

## I.1 Topics

Parenthesized words refer to other topics in this table.

|                  |                                                                                                                                                                   |
| ---              | ---                                                                                                                                                               |
| arguments        | `"OPTIONAL"` `"TUPLE"` `"ARGS"` (parameter)                                                                                                                       |
| arithmetic       | `+` `-` `*` `/` `ABS` `EXP` `LOG` `SIN` `COS` `ATAN` `MIN` `MAX` `RANDOM` `0?` `1?` `==?` `L?` `G?` `L=?` `G=?` `N==?`                                            |
| array            | `VECTOR` `UVECTOR` `TUPLE` `STRING` `BYTES` `TEMPLATE`                                                                                                            |
| assignment       | `SET` `SETG` `DEFINE` `DEFMAC` `ENVIRONMENT` (value parameter binding)                                                                                            |
| binding          | `BOUND?` `GBOUND?` `ASSIGNED?` `GASSIGNED?` `LEGAL?` (assignment value parameter)                                                                                 |
| bits             | `WORD` `BITS` `PUTBITS` `GETBITS` `BYTES` `ANDB` `ORB` `XORB` `EQVB` `LSH` `ROT`                                                                                  |
| block            | `BIND` `PROG` `REPEAT` `BLOCK` `ENDBLOCK` `OBLIST` `MOBLIST` `OBLIST?` `!-`                                                                                       |
| boolean          | `FALSE` `COND` `AND` `AND?` `OR` `OR?` `NOT` (comparison)                                                                                                         |
| bugs             | (errors)                                                                                                                                                          |
| call             | `FORM` `APPLY` `APPLICABLE?` `EVAL` `SEGMENT`                                                                                                                     |
| change           | `PUT-DECL` `PUTPROP` `SET` `SETG` (side effect)                                                                                                                   |
| character        | `CHARACTER` `STRING` `ASCII` `PRINC` `READCHR` `NEXTCHR` `FLATSIZE` `LISTEN` `PARSE` `LPARSE` `UNPARSE`                                                           |
| circular         | `PUTREST` `PUT` `LENGTH?` `FLATSIZE`                                                                                                                              |
| comma            | `GVAL` `SETG`                                                                                                                                                     |
| comments         | `;` `FUNCTION` `ASSOCIATION`                                                                                                                                      |
| comparison       | `==?` `N==?` `=?` `N=?` `G?` `L=?` `L?` `G=?` `0?` `1?` `MAX` `MIN` `STRCOMP` `FLATSIZE` `LENGTH?` (boolean)                                                      |
| conditional      | `COND` `AND` `OR` (boolean)                                                                                                                                       |
| concatenation    | `SEGMENT` `STRING` `CONS`                                                                                                                                         |
| coroutine        | `PROCESS` `STATE` `RESUME` `SUICIDE` `RESUMER` `ME` `MAIN` `BREAK-SEQ` `1STEP` `FREE-RUN`                                                                         |
| data type        | `TYPE` `TYPE?` `PRIMTYPE` `TYPEPRIM` `CHTYPE` `UTYPE` `CHUTYPE` `NEWTYPE` `PRINTTYPE` `APPLYTYPE` `EVALTYPE` `ALLTYPES` `VALID-TYPE?`                             |
| decimal          | `.`                                                                                                                                                               |
| do               | (loops execute call)                                                                                                                                              |
| dump             | `SAVE` (output)                                                                                                                                                   |
| errors           | `FRAME` `ARGS` `FUNCT` `ERROR` `ERRORS` `ERRET` `RETRY` `UNWIND`                                                                                                  |
| escape           | `\` `^G` `^S` `^O`                                                                                                                                                |
| execute          | `EVAL` `APPLY` `QUOTE` `FSUBR` `"ARGS"` (call)                                                                                                                    |
| exit             | `RETURN` `ACTIVATION` (goto)                                                                                                                                      |
| file system      | `FILECOPY` `FILE-LENGTH` `RENAME` `OPEN` `OPEN-NR` `CHANNEL` `FILE-EXISTS?` `NM1` `NM2` `DEV` `SNM` `SNAME`                                                       |
| goto             | `GO` `TAG` `UNWIND` `PROG` `REPEAT` `AGAIN` `RETURN` `ACTIVATION` `"ACT"` (loops)                                                                                 |
| graphics         | `STORAGE` `IMAGE`                                                                                                                                                 |
| identifier       | `ATOM` `PNAME` `SPNAME` `LINK` `LOOKUP` `INSERT` `REMOVE` `OBLIST` `SPECIAL` (parameter value)                                                                    |
| if               | (conditional)                                                                                                                                                     |
| indexing         | `NTH` `OFFSET` `GET` `PUT` `BACK` `TOP` (loops)                                                                                                                   |
| input            | `READ` `READCHR` `NEXTCHR` `READB` `READSTRING` `READ-TABLE` `GC-READ` `ECHOPAIR` `OPEN` `ACCESS` `LOAD` `FLOAD` `RESTORE` `RESET`                                |
| integer          | `FIX` (arithmetic)                                                                                                                                                |
| interrupts       | `EVENT` `HANDLER` `ON` `OFF` `ENABLE` `DISABLE` `INT-LEVEL` `DISMISS` `INTERRUPT`                                                                                 |
| iteration        | (loops)                                                                                                                                                           |
| leave            | (quit)                                                                                                                                                            |
| loading          | `FLOAD` `SAVE` `RESTORE` `LOAD`                                                                                                                                   |
| location         | (pointer)                                                                                                                                                         |
| loops            | `REPEAT` `PROG` `RETURN` `GO` `ACTIVATION` `AGAIN` `MAPF` `MAPR` `ILIST` `IVECTOR` `IUVECTOR` `ISTRING` `IBYTES` `IFORM`                                          |
| macro            | `%` `%%` `LINK` `READ-TABLE` `PARSE-TABLE` `DEFMAC` `EXPAND` `MACRO`                                                                                              |
| monitor          | `"READ"` `"WRITE"`                                                                                                                                                |
| multi-processing | (coroutine)                                                                                                                                                       |
| octal            | `*`                                                                                                                                                               |
| output           | `PRINT` `PRIN1` `PRINC` `PRINTB` `PRINTSTRING` `IMAGE` `GC-DUMP` `ECHOPAIR` `FLATSIZE` `SAVE` `TERPRI` `CRLF` `OPEN` `ACCESS` `RESET` `BUFOUT` `NETS`             |
| parameter        | `FUNCTION` `ATOM` `LVAL` `SET` `SPECIAL` `UNSPECIAL` (identifier value)                                                                                           |
| parentheses      | `LIST`                                                                                                                                                            |
| parse            | `PARSE` `LPARSE` `PARSE-TABLE` `UNPARSE`                                                                                                                          |
| period           | `LVAL` `SET` `READ`                                                                                                                                               |
| pointer          | `LOCATIVE` `AT` `IN` `SETLOC` `LIST`                                                                                                                              |
| predicate        | (boolean)                                                                                                                                                         |
| primitives       | `SUBR` `FSUBR` `ROOT` `GVAL` `SETG`                                                                                                                               |
| procedure        | `FUNCTION` `DEFINE` `DEFMAC` `GVAL` `CLOSURE`                                                                                                                     |
| quit             | `^G` `^S` `^O` `QUIT` `VALRET` `LOGOUT` `RETURN` (loops)                                                                                                          |
| real             | `FLOAT` (arithmetic)                                                                                                                                              |
| recursion        | (always assumed and built in)                                                                                                                                     |
| search           | `MEMQ` `MEMBER` `=?` `==?` (comparison)                                                                                                                           |
| sharing          | `SEGMENT` `GROW` `SUBSTRUC`                                                                                                                                       |
| side effect      | `PUT` `PUTREST` `SETLOC` `SUBSTRUC` (change)                                                                                                                      |
| sixbit           | `JNAME` `XJNAME` `SEND` `SEND-WAIT` `IPC-ON`                                                                                                                      |
| storage          | `GC` `BLOAT` `BLOAT-STAT` `FREEZE` `TUPLE` `"GC"` (structure)                                                                                                     |
| structure        | `LIST` `VECTOR` `UVECTOR` `STRING` `BYTES` `TEMPLATE` `STRUCTURED?` `EMPTY?` `MONAD?` `LENGTH` `LENGTH?` (concatenation)                                          |
| subroutine       | (procedure primitive)                                                                                                                                             |
| temporary        | `"AUX"` `BIND` `PROG` `REPEAT`                                                                                                                                    |
| terminal         | (tty)                                                                                                                                                             |
| text             | (character)                                                                                                                                                       |
| trailer          | `!-` `OBLIST`                                                                                                                                                     |
| true             | (boolean)                                                                                                                                                         |
| tty              | `LISTEN` `^L` `^G` `^@` `^D` `rubout` `ECHOPAIR` `TTYECHO` `TYI` `"BLOCKED"` `"UNBLOCKED"` `ACTIVATE-CHARS` (character)                                           |
| unbinding        | (binding)                                                                                                                                                         |
| value            | `LVAL` `GVAL` `VALUE` `IN` `SET` `SETG` `ENVIRONMENT` `ASSIGNED?` `GASSIGNED?` `BOUND?` `GBOUND?` `"BIND"` `ACTIVATION` `"ACT"` (parameter) `RETURN` (quit loops) |

## I.2 Language names and notation

|     |     |
| --- | --- |
| `!"`                | [7.6.6](10-structured-objects.md#766-string-the-primtype-and-character)
| `!$`                | **[1.2](04-basic-introduction.md#12-typing)**
| `!,`                | **[7.7.1](10-structured-objects.md#771-representation)**
| `!-`                | **[15.3](18-lexical-blocking.md#153-read-and-oblists)**
| `!-#FALSE ()`       | **[15.7.4](18-lexical-blocking.md#1574-atom)**
| `!.`                | **[7.7.1](10-structured-objects.md#771-representation)** [24.1.1](26-efficiency-and-tastefulness.md#2411-example)
| `!<`                | **[7.7.1](10-structured-objects.md#771-representation)** [24.1.1](26-efficiency-and-tastefulness.md#2411-example)
| `!>`                | **[7.7.1](10-structured-objects.md#771-representation)**
| `![`                | **[7.2.3](10-structured-objects.md#723-uvector)**
| `!\`                | **[7.6.6](10-structured-objects.md#766-string-the-primtype-and-character)** [11.1.2.3](14-input-output.md#11123-princ)
| `!]`                | **[7.2.3](10-structured-objects.md#723-uvector)**
|                     | |
| `"`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[7.2.4](10-structured-objects.md#724-string)** [11.1.2.3](14-input-output.md#11123-princ)
| `">"`               | **[11.2.1](14-input-output.md#1121-open)**
| `"ACT"`             | **[9.8](12-functions.md#98-activation-name-act-again-and-return)** [9.9](12-functions.md#99-argument-list-summary)
| `"ARGS"`            | **[9.5](12-functions.md#95-args)** [9.9](12-functions.md#99-argument-list-summary)
| `"AUX"`             | **[9.3](12-functions.md#93-aux)** [9.9](12-functions.md#99-argument-list-summary) [11.2.7](14-input-output.md#1127-inchan-and-outchan) [11.3](14-input-output.md#113-end-of-file-routine)
| `"BIND"`            | **[9.7](12-functions.md#97-eval-and-bind)** [9.9](12-functions.md#99-argument-list-summary)
| `"BLOCKED"`         | [21.7.1](23-interrupts.md#2171-interrupt-processing) **[21.8.7](23-interrupts.md#2187-blocked)**
| `"CALL"`            | **[9.6](12-functions.md#96-call)** [9.9](12-functions.md#99-argument-list-summary)
| `"CHAR"`            | **[21.8](23-interrupts.md#218-specific-interrupts)**
| `"CLOCK"`           | **[21.8.6](23-interrupts.md#2186-clock)**
| `"DIVERT-AGC"`      | **[21.8.5](23-interrupts.md#2185-divert-agc)** [22.4](24-storage-management.md#224-garbage-collection-details)
| `"DSK"`             | **[11.2.1](14-input-output.md#1121-open)** [11.6.1](14-input-output.md#1161-save)
| `"ERROR"`           | **[21.8.11](23-interrupts.md#21811-error)**
| `"EXTRA"`           | **[9.3](12-functions.md#93-aux)** [9.9](12-functions.md#99-argument-list-summary)
| `"GC"`              | **[21.8.4](23-interrupts.md#2184-gc)**
| `"ILOPR"`           | **[21.8.15](23-interrupts.md#21815-dangerous-interrupts)**
| `"INFERIOR"`        | **[21.8.13](23-interrupts.md#21813-inferior)**
| `"INPUT"`           | **[11.2.1](14-input-output.md#1121-open)**
| `"INT"`             | **[11.9](14-input-output.md#119-internal-channels)**
| `"IOC"`             | **[21.8.15](23-interrupts.md#21815-dangerous-interrupts)**
| `"IPC"`             | [21.8.12](23-interrupts.md#21812-ipc) **[23.4.2](25-mdl-as-a-system-process.md#2342-the-ipc-interrupt)**
| `"MPV"`             | **[21.8.15](23-interrupts.md#21815-dangerous-interrupts)**
| `"MUD"`             | **[11.2.1](14-input-output.md#1121-open)**
| `"MUDDLE"`          | **[11.6.1](14-input-output.md#1161-save)**
| `"NAME"`            | **[9.8](12-functions.md#98-activation-name-act-again-and-return)** [9.9](12-functions.md#99-argument-list-summary)
| `"NET"`             | **[11.10](14-input-output.md#1110-the-net-device-the-arpa-network)**
| `"OPT"`             | **[9.1](12-functions.md#91-optional)** [9.9](12-functions.md#99-argument-list-summary) [14.9](17-data-type-declarations.md#149-the-rsubr-decl)
| `"OPTIONAL"`        | **[9.1](12-functions.md#91-optional)** [9.3](12-functions.md#93-aux) [9.9](12-functions.md#99-argument-list-summary) [14.9](17-data-type-declarations.md#149-the-rsubr-decl)
| `"PARITY"`          | **[21.8.15](23-interrupts.md#21815-dangerous-interrupts)**
| `"PRINT"`           | **[11.2.1](14-input-output.md#1121-open)**
| `"PRINTB"`          | **[11.2.1](14-input-output.md#1121-open)**
| `"PRINTO*`          | **[11.2.1](14-input-output.md#1121-open)**
| `"PURE"`            | **[21.8.15](23-interrupts.md#21815-dangerous-interrupts)**
| `"QUOTE"`           | **[14.9](17-data-type-declarations.md#149-the-rsubr-decl)**
| `"READ"`            | **[11.2.1](14-input-output.md#1121-open)** [11.3](14-input-output.md#113-end-of-file-routine) [21.8.1](23-interrupts.md#2181-char-received) **[21.8.9](23-interrupts.md#2189-read-and-write)** [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `"READB"`           | [11.2.1](14-input-output.md#1121-open)
| `"REALT"`           | **[21.8.14](23-interrupts.md#21814-runt-and-realt)**
| `"RUNT"`            | **[21.8.14](23-interrupts.md#21814-runt-and-realt)**
| `"SAVE"`            | **[11.6.1](14-input-output.md#1161-save)**
| `"STY"`             | **[11.8](14-input-output.md#118-terminal-channels)**
| `"SYSDOWN"`         | **[21.8.10](23-interrupts.md#21810-sysdown)**
| `"TUPLE"`           | **[9.2.1](12-functions.md#921-tuple-and-tuple-the-type)** [9.9](12-functions.md#99-argument-list-summary) [11.3](14-input-output.md#113-end-of-file-routine) [14.9](17-data-type-declarations.md#149-the-rsubr-decl)
| `"UNBLOCKED"`       | **[21.8.8](23-interrupts.md#2188-unblocked)**
| `"VALUE"`           | **[14.9](17-data-type-declarations.md#149-the-rsubr-decl)**
| `"WRITE"`           | **[21.8.9](23-interrupts.md#2189-read-and-write)** [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
|                     | |
| `#`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[6.2](09-data-types.md#62-printed-representation)** [6.3.4](09-data-types.md#634-chtype) [11.1.2.3](14-input-output.md#11123-princ)
|                     | |
| `$`                 | **[Notation](index.md#notation)** **[1.2](04-basic-introduction.md#12-typing)** [11.1.1](14-input-output.md#1111-input) [11.8.3](14-input-output.md#1183-tyi) **[21.8.1](23-interrupts.md#2181-char-received)** [21.8.8](23-interrupts.md#2188-unblocked)
|                     | |
| `%`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[17.1.1](20-macro-operations.md#1711--and-)**
| `%%`                | **[17.1.1](20-macro-operations.md#1711--and-)**
|                     | |
| `'`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[7.5.2](10-structured-objects.md#752-quote)**
|                     | |
| `(`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[7.2.1](10-structured-objects.md#721-list)**
|                     | |
| `)`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[7.2.1](10-structured-objects.md#721-list)**
|                     | |
| `*`                 | **[2.6.1](05-read-evaluate-print.md#261-read-and-fixed-point-numbers)** **[3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)** [16.9](19-errors-frames-etc.md#169-overflow) [18.1](21-machine-words-and-bits.md#181-words)
|                     | |
| `+`                 | **[3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)** [16.9](19-errors-frames-etc.md#169-overflow)
|                     | |
| `,`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[4.2.2](07-values-of-atoms.md#422-gval)**
|                     | |
| `-`                 | **[3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)** [16.9](19-errors-frames-etc.md#169-overflow)
|                     | |
| `.`                 | **[2.6.1](05-read-evaluate-print.md#261-read-and-fixed-point-numbers)** [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[4.3.2](07-values-of-atoms.md#432-lval)**
|                     | |
| `/`                 | **[3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)** [16.9](19-errors-frames-etc.md#169-overflow)
|                     | |
| `0?`                | **[8.2.1](11-truth.md#821-arithmetic)**
|                     | |
| `1?`                | **[8.2.1](11-truth.md#821-arithmetic)**
| `1STEP`             | **[20.7.6](22-coroutines.md#2076-1step)**
|                     | |
| `;`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[5.5](08-simple-functions.md#55-examples-comments)**
|                     | |
| `<`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames)
|                     | |
| `==?`               | **[8.2.2](11-truth.md#822-equality-and-membership)** [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `=?`                | **[8.2.2](11-truth.md#822-equality-and-membership)** [10.2.3](13-looping.md#1023-examples)
|                     | |
| `>`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames)
|                     | |
| `ABS`               | [3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)
| `ACCESS`            | [11.2.1](14-input-output.md#1121-open) **[11.7.4](14-input-output.md#1174-access)**
| `ACTIVATE-CHARS`    | **[21.8.1](23-interrupts.md#2181-char-received)**
| `ACTIVATION`        | **[9.8](12-functions.md#98-activation-name-act-again-and-return)** [16.5](19-errors-frames-etc.md#165-retry) [21.7.3](23-interrupts.md#2173-dismiss) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [24.1](26-efficiency-and-tastefulness.md#241-efficiency)
| `AGAIN`             | **[9.8](12-functions.md#98-activation-name-act-again-and-return)** **[10.1.2](13-looping.md#1012-again-and-return-in-prog-and-repeat)** [16.5](19-errors-frames-etc.md#165-retry) [20.8](22-coroutines.md#208-sneakiness-with-processes)
| `AGC-FLAG`          | **[21.8.5](23-interrupts.md#2185-divert-agc)**
| `ALLTYPES`          | **[6.4.1](09-data-types.md#641-alltypes)**
| `AND`               | **[8.2.3](11-truth.md#823-boolean-operators)** [8.4.1](11-truth.md#841-and-and-or-as-short-conds) [21.8.1](23-interrupts.md#2181-char-received)
| `AND?`              | **[8.2.3](11-truth.md#823-boolean-operators)** [10.2.3](13-looping.md#1023-examples)
| `ANDB`              | [7.6.7](10-structured-objects.md#767-bytes) **[18.5](21-machine-words-and-bits.md#185-bitwise-boolean-operations)**
| `ANY`               | **[14.1](17-data-type-declarations.md#141-patterns)**
| `APPLICABLE`        | **[14.1](17-data-type-declarations.md#141-patterns)**
| `APPLICABLE?`       | **[8.2.4](11-truth.md#824-object-properties)**
| `APPLY`             | [6.4.4](09-data-types.md#644-printtype-evaltype-and-applytype) **[9.10](12-functions.md#910-apply)**
| `APPLYTYPE`         | **[6.4.4](09-data-types.md#644-printtype-evaltype-and-applytype)**
| `ARGS`              | **[16.3.1](19-errors-frames-etc.md#1631-args)** [20.8](22-coroutines.md#208-sneakiness-with-processes)
| `ASCII`             | **[7.6.6.1](10-structured-objects.md#7661-ascii)**
| `ASOC`              | **[13.4](16-association-properties.md#134-examining-associations)** [20.1](22-coroutines.md#201-process-the-type) [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `ASSIGNED?`         | [8.4.1](11-truth.md#841-and-and-or-as-short-conds) **[9.1](12-functions.md#91-optional)** [20.8](22-coroutines.md#208-sneakiness-with-processes) [21.8.9](23-interrupts.md#2189-read-and-write)
| `ASSOCIATIONS`      | **[13.4](16-association-properties.md#134-examining-associations)**
| `AT`                | **[12.1.3](15-locatives.md#1213-at)**
| `ATAN`              | **[5.5](08-simple-functions.md#55-examples-comments)**
| `ATOM`              | [2.5](05-read-evaluate-print.md#25-example-type-atom-pname) [11.1.2.3](14-input-output.md#11123-princ) **[15.7.4](18-lexical-blocking.md#1574-atom)** [22.3](24-storage-management.md#223-other-storage) [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `AVALUE`            | **[13.4](16-association-properties.md#134-examining-associations)**
|                     | |
| `BACK`              | **[7.6.2.1](10-structured-objects.md#7621-back)** [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `BINARY`            | **[19.8](33-compiled-programs.md#198-rsubrs-in-files)**
| `BIND`              | [9.8](12-functions.md#98-activation-name-act-again-and-return) **[10.1.2](13-looping.md#1012-again-and-return-in-prog-and-repeat)**
| `BITS`              | **[18.2](21-machine-words-and-bits.md#182-bits)**
| `BLOAT`             | [21.8.4](23-interrupts.md#2184-gc) **[22.6](24-storage-management.md#226-bloat)**
| `BLOAT-STAT`        | **[22.7](24-storage-management.md#227-bloat-stat)**
| `BLOCK`             | **[15.6](18-lexical-blocking.md#156-block-and-endblock)** [15.8](18-lexical-blocking.md#158-example-another-solution-to-the-inc-problem)
| `BLOCKED`           | [20.2](22-coroutines.md#202-state-of-a-process)
| `BOUND?`            | **[9.1](12-functions.md#91-optional)** [20.8](22-coroutines.md#208-sneakiness-with-processes) [21.8.9](23-interrupts.md#2189-read-and-write)
| `BREAK-SEQ`         | **[20.7.1](22-coroutines.md#2071-break-seq)**
| `BREAKER`           | **[20.7.1](22-coroutines.md#2071-break-seq)**
| `BUFOUT`            | [11.2.1](14-input-output.md#1121-open) **[11.7.8](14-input-output.md#1178-bufout)** [11.10.3](14-input-output.md#11103-nets)
| `BYTE-SIZE`         | **[7.6.7](10-structured-objects.md#767-bytes)**
| `BYTES`             | **[7.2.5](10-structured-objects.md#725-bytes)** **[7.6.7](10-structured-objects.md#767-bytes)** [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
|                     | |
| `CALLER`            | **[19.3](33-compiled-programs.md#193-rsubr-linking)**
| `CHANLIST`          | **[11.2.6](14-input-output.md#1126-chanlist)**
| `CHANNEL`           | [7.6.6.4](10-structured-objects.md#7664-unparse) **[11.2](14-input-output.md#112-channel-the-type)** **[11.2.3](14-input-output.md#1123-channel-the-subr)** [11.2.6](14-input-output.md#1126-chanlist) [11.2.8](14-input-output.md#1128-contents-of-channels) [13.3](16-association-properties.md#133-examples-of-association)
| `CHARACTER`         | **[7.6.6](10-structured-objects.md#766-string-the-primtype-and-character)** [11.1.2.3](14-input-output.md#11123-princ) [17.1.3.1](20-macro-operations.md#17131-read-finally)
| `CHTYPE`            | **[6.3.4](09-data-types.md#634-chtype)** [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `CHUTYPE`           | **[7.6.5.2](10-structured-objects.md#7652-chutype)** [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `CLOSE`             | [11.2.5](14-input-output.md#1125-close)
| `CLOSURE`           | **[9.11](12-functions.md#911-closure)**
| `CODE`              | **[19.4](33-compiled-programs.md#194-pure-and-impure-code)**
| `COMMENT`           | **[13.3](16-association-properties.md#133-examples-of-association)**
| `COND`              | **[8.3](11-truth.md#83-cond)**
| `CONS`              | **[7.6.1.2](10-structured-objects.md#7612-cons)**
| `COS`               | **[5.5](08-simple-functions.md#55-examples-comments)**
| `CRLF`              | **[11.1.2.5](14-input-output.md#11125-crlf)** [11.2.1](14-input-output.md#1121-open)
|                     | |
| `DEAD`              | **[20.2](22-coroutines.md#202-state-of-a-process)** [20.3](22-coroutines.md#203-process-the-subr)
| `DECL`              | **[Chapter 14](17-data-type-declarations.md#17-data-type-declarations)** [Appendix 1](appendix-h-object-representation.md#h4-variable-bindings)
| `DECL-CHECK`        | **[14.7.1](17-data-type-declarations.md#1471-decl-check)**
| `DECL?`             | **[14.7.4](17-data-type-declarations.md#1474-decl)**
| `DEFAULT`           | **[15.5](18-lexical-blocking.md#155-initial-state)**
| `DEFINE`            | **[5.4](08-simple-functions.md#54-defining-functions-function-and-define)** [16.2](19-errors-frames-etc.md#162-error)
| `DEFMAC`            | **[17.2.1](20-macro-operations.md#1721-defmac-and-expand)**
| `DEMSIG`            | **[23.4.5](25-mdl-as-a-system-process.md#2345-demsig)**
| `DEV`               | **[11.2.1](14-input-output.md#1121-open)** [Appendix 5](appendix-d-knobs.md#appendix-d-knobs-and-initial-settings)
| `DISABLE`           | **[21.6](23-interrupts.md#216-other-subrs)**
| `DISMISS`           | **[20.7.6](22-coroutines.md#2076-1step)** **[21.3](23-interrupts.md#213-handler-the-subr)** **[21.7.3](23-interrupts.md#2173-dismiss)**
|                     | |
| `ECHOPAIR`          | [11.2.1](14-input-output.md#1121-open) **[11.8.1](14-input-output.md#1181-echopair)** [16.1](19-errors-frames-etc.md#161-listen)
| `EMPTY?`            | **[8.2.4](11-truth.md#824-object-properties)**
| `ENABLE`            | **[21.6](23-interrupts.md#216-other-subrs)**
| `ENDBLOCK`          | **[15.6](18-lexical-blocking.md#156-block-and-endblock)** [15.8](18-lexical-blocking.md#158-example-another-solution-to-the-inc-problem)
| `ENTRY-LOC`         | **[19.7](33-compiled-programs.md#197-rsubr-entry)**
| `ENVIRONMENT`       | [5.3](08-simple-functions.md#53-application-of-functions-binding) **[9.7](12-functions.md#97-eval-and-bind)** [9.7.1](12-functions.md#971-local-values-versus-environments)
| `EQVB`              | **[18.5](21-machine-words-and-bits.md#185-bitwise-boolean-operations)**
| `ERRET`             | [1.4](04-basic-introduction.md#14-errors----simple-considerations) **[16.4](19-errors-frames-etc.md#164-erret)** [20.8](22-coroutines.md#208-sneakiness-with-processes) [Appendix 1](appendix-h-object-representation.md#h3-the-control-stack)
| `ERROR`             | [1.4](04-basic-introduction.md#14-errors----simple-considerations) **[16.2](19-errors-frames-etc.md#162-error)** [21.7.2](23-interrupts.md#2172-int-level) [24.1.1](26-efficiency-and-tastefulness.md#2411-example)
| `ERRORS`            | **[15.5](18-lexical-blocking.md#155-initial-state)** [16.2](19-errors-frames-etc.md#162-error) [24.1.1](26-efficiency-and-tastefulness.md#2411-example)
| `EVAL`              | **[2.1](05-read-evaluate-print.md#21-general)** [6.4.4](09-data-types.md#644-printtype-evaltype-and-applytype) **[9.7](12-functions.md#97-eval-and-bind)** [20.7.6](22-coroutines.md#2076-1step)
| `EVALTYPE`          | **[6.4.4](09-data-types.md#644-printtype-evaltype-and-applytype)**
| `EVENT`             | **[21.2](23-interrupts.md#212-event)** [21.4](23-interrupts.md#214-off) [21.5.1](23-interrupts.md#2151-iheader)
| `EVLIN`             | **[20.7.6](22-coroutines.md#2076-1step)**
| `EVLOUT`            | **[20.7.6](22-coroutines.md#2076-1step)**
| `EXP`               | **[5.5](08-simple-functions.md#55-examples-comments)**
| `EXPAND`            | **[17.2.1](20-macro-operations.md#1721-defmac-and-expand)**
|                     | |
| `FALSE`             | **[8.1](11-truth.md#81-truth-values)**
| `FBIN`              | **[19.8](33-compiled-programs.md#198-rsubrs-in-files)**
| `FILE-EXISTS?`      | **[11.2.4](14-input-output.md#1124-file-exists)**
| `FILE-LENGTH`       | [11.2.1](14-input-output.md#1121-open) **[11.7.5](14-input-output.md#1175-file-length)**
| `FILECOPY`          | [11.2.1](14-input-output.md#1121-open) **[11.7.6](14-input-output.md#1176-filecopy)**
| `FIX`               | [2.3](05-read-evaluate-print.md#23-example-type-fix) **[2.6.1](05-read-evaluate-print.md#261-read-and-fixed-point-numbers)** [2.6.2](05-read-evaluate-print.md#262-read-and-print-versus-floating-point-numbers) **[3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)** [7.1.6](10-structured-objects.md#716-applying-a-fix) [14.8](17-data-type-declarations.md#148-offset)
| `FLATSIZE`          | **[11.1.2.6](14-input-output.md#11126-flatsize)**
| `FLOAD`             | **[1.3](04-basic-introduction.md#13-loading-a-file)** [8.4.1](11-truth.md#841-and-and-or-as-short-conds) **[11.7.2](14-input-output.md#1172-fload)** [16.6](19-errors-frames-etc.md#166-unwind)
| `FLOAT`             | [2.4](05-read-evaluate-print.md#24-example-type-float) **[2.6.2](05-read-evaluate-print.md#262-read-and-print-versus-floating-point-numbers)**
| `FORM`              | **[3.1](06-built-in-functions.md#31-representation)** [4.4](07-values-of-atoms.md#44-value) **[7.5.5](10-structured-objects.md#755-form-and-iform)** [8.1](11-truth.md#81-truth-values)
| `FRAME`             | **[16.3](19-errors-frames-etc.md#163-frame-the-type)** **[16.3.3](19-errors-frames-etc.md#1633-frame-the-subr)** [20.8](22-coroutines.md#208-sneakiness-with-processes) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `FREE-RUN`          | **[20.7.7](22-coroutines.md#2077-free-run)**
| `FREEZE`            | [19.4](33-compiled-programs.md#194-pure-and-impure-code) [21.8.4](23-interrupts.md#2184-gc) **[22.2.1](24-storage-management.md#2221-garbage-collected-freeze)**
| `FSAVE`             | [11.6.1](14-input-output.md#1161-save)
| `FSUBR`             | **[3.3](06-built-in-functions.md#33-built-in-functions-type-subr-type-fsubr)** [4.2.3](07-values-of-atoms.md#423-note-on-subrs-and-fsubrs) [5.4](08-simple-functions.md#54-defining-functions-function-and-define) [7.5.2](10-structured-objects.md#752-quote) [8.2.3](11-truth.md#823-boolean-operators) [8.3](11-truth.md#83-cond) [10.1](13-looping.md#101-prog-and-repeat) [10.1.2](13-looping.md#1012-again-and-return-in-prog-and-repeat) [10.3.5](13-looping.md#1035-stackform) [14.5.1](17-data-type-declarations.md#1451-gdecl-and-manifest) [16.3](19-errors-frames-etc.md#163-frame-the-type) [16.6](19-errors-frames-etc.md#166-unwind)
| `FUNCT`             | **[16.3.2](19-errors-frames-etc.md#1632-funct)** [20.8](22-coroutines.md#208-sneakiness-with-processes)
| `function`          | **[3.1](06-built-in-functions.md#31-representation)**
| `FUNCTION`          | **[5.1](08-simple-functions.md#51-general)** **[5.4](08-simple-functions.md#54-defining-functions-function-and-define)** **[Chapter 9](12-functions.md#12-functions)** [9.7](12-functions.md#97-eval-and-bind) [9.8](12-functions.md#98-activation-name-act-again-and-return)
| `Function`          | **[9.8](12-functions.md#98-activation-name-act-again-and-return)**
|                     | |
| `G/LVAL`            | [16.3.2](19-errors-frames-etc.md#1632-funct)
| `G=?`               | **[8.2.1](11-truth.md#821-arithmetic)**
| `G?`                | **[8.2.1](11-truth.md#821-arithmetic)**
| `GASSIGNED?`        | **[9.1](12-functions.md#91-optional)** [21.8.9](23-interrupts.md#2189-read-and-write)
| `GBOUND?`           | [9.1](12-functions.md#91-optional) **[14.5.3](17-data-type-declarations.md#1453-gbound)** [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors)
| `GC`                | [21.8.4](23-interrupts.md#2184-gc) **[22.5](24-storage-management.md#225-gc)**
| `GC-DUMP`           | [11.2.1](14-input-output.md#1121-open) **[11.5.1](14-input-output.md#1151-output-gc-dump)** [22.9](24-storage-management.md#229-related-subroutines)
| `GC-MON`            | **[22.8](24-storage-management.md#228-gc-mon)**
| `GC-READ`           | [11.2.1](14-input-output.md#1121-open) **[11.5.2](14-input-output.md#1152-input-gc-read)** [21.8.4](23-interrupts.md#2184-gc) [22.9](24-storage-management.md#229-related-subroutines)
| `GDECL`             | **[14.5.1](17-data-type-declarations.md#1451-gdecl-and-manifest)**
| `GET`               | **[7.1.5](10-structured-objects.md#715-get)** **[13.2.2](16-association-properties.md#1322-get)**
| `GET-DECL`          | **[14.7.3](17-data-type-declarations.md#1473-get-decl-and-put-decl)** [14.8](17-data-type-declarations.md#148-offset)
| `GETBITS`           | **[18.3](21-machine-words-and-bits.md#183-getbits)**
| `GETL`              | **[12.1.4](15-locatives.md#1214-getpl-and-getl)**
| `GETPL`             | **[12.1.4](15-locatives.md#1214-getpl-and-getl)**
| `GETPROP`           | **[13.2.1](16-association-properties.md#1321-getprop)**
| `GLOC`              | **[12.1.2](15-locatives.md#1212-gloc)** [19.4](33-compiled-programs.md#194-pure-and-impure-code)
| `GO`                | **[10.4](13-looping.md#104-go-and-tag)** [20.8](22-coroutines.md#208-sneakiness-with-processes) [24.1](26-efficiency-and-tastefulness.md#241-efficiency)
| `GROW`              | **[7.6.3.1](10-structured-objects.md#7631-grow)** [21.8.4](23-interrupts.md#2184-gc)
| `GUNASSIGN`         | **[4.2.4](07-values-of-atoms.md#424-gunassign)**
| `GVAL`              | **[4.2.2](07-values-of-atoms.md#422-gval)** [5.4](08-simple-functions.md#54-defining-functions-function-and-define) [5.5](08-simple-functions.md#55-examples-comments) [12.1.2](15-locatives.md#1212-gloc) [20.1](22-coroutines.md#201-process-the-type) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [22.3](24-storage-management.md#223-other-storage) [24.4](26-efficiency-and-tastefulness.md#244-global-and-local-values)
|                     | |
| `HANDLER`           | [21.1](23-interrupts.md#211-definitions-of-terms) **[21.3](23-interrupts.md#213-handler-the-subr)** [21.4](23-interrupts.md#214-off) **[21.5](23-interrupts.md#215-iheader-and-handler-the-types)** [21.8.1](23-interrupts.md#2181-char-received)
| `HANG`              | **[21.10.1](23-interrupts.md#21101-hang)**
|                     | |
| `IBYTES`            | **[7.6.7](10-structured-objects.md#767-bytes)**
| `IFORM`             | **[7.5.5](10-structured-objects.md#755-form-and-iform)**
| `IHEADER`           | [21.1](23-interrupts.md#211-definitions-of-terms) **[21.5](23-interrupts.md#215-iheader-and-handler-the-types)**
| `ILIST`             | **[7.5.4](10-structured-objects.md#754-ilist-ivector-iuvector-and-istring)** [24.1](26-efficiency-and-tastefulness.md#241-efficiency)
| `ILLEGAL`           | **[22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors)**
| `IMAGE`             | [11.2.1](14-input-output.md#1121-open) **[11.4.2.3](14-input-output.md#11423-image)** [21.8.3](23-interrupts.md#2183-char-for-new-line)
| `IN`                | [12.1.1](15-locatives.md#1211-lloc) **[12.3.1](15-locatives.md#1231-in)** [12.4](15-locatives.md#124-note-on-locatives)
| `INCHAN`            | **[11.2.7](14-input-output.md#1127-inchan-and-outchan)** [16.1](19-errors-frames-etc.md#161-listen)
| `INDEX`             | **[14.8](17-data-type-declarations.md#148-offset)**
| `INDICATOR`         | **[13.4](16-association-properties.md#134-examining-associations)**
| `INIT`              | **[1.3](04-basic-introduction.md#13-loading-a-file)**
| `INITIAL`           | **[15.5](18-lexical-blocking.md#155-initial-state)** [Appendix 5](appendix-d-knobs.md#appendix-d-knobs-and-initial-settings)
| `INSERT`            | **[15.7.6](18-lexical-blocking.md#1576-insert)** [15.8](18-lexical-blocking.md#158-example-another-solution-to-the-inc-problem)
| `INT-LEVEL`         | **[21.7.2](23-interrupts.md#2172-int-level)**
| `INTERNAL`          | [Appendix 3](appendix-b-types.md#appendix-b-the-types)
| `INTERNAL-TYPE`     | [Appendix 3](appendix-b-types.md#appendix-b-the-types)
| `INTERRUPT`         | **[21.5.1](23-interrupts.md#2151-iheader)** **[21.9](23-interrupts.md#219-user-defined-interrupts)**
| `INTERRUPT-HANDLER` | **[21.8.4](23-interrupts.md#2184-gc)**
| `INTERRUPTS`        | [15.5](18-lexical-blocking.md#155-initial-state) **[21.1](23-interrupts.md#211-definitions-of-terms)**
| `IPC-HANDLER`       | **[23.4.2](25-mdl-as-a-system-process.md#2342-the-ipc-interrupt)**
| `IPC-OFF`           | **[23.4.3](25-mdl-as-a-system-process.md#2343-ipc-off)**
| `IPC-ON`            | **[23.4.4](25-mdl-as-a-system-process.md#2344-ipc-on)**
| `ISTORAGE`          | [Appendix 2](appendix-a-subrs.md#appendix-a-the-subrs-and-fsubrs)
| `ISTRING`           | **[7.5.4](10-structured-objects.md#754-ilist-ivector-iuvector-and-istring)** [7.6.6](10-structured-objects.md#766-string-the-primtype-and-character)
| `ITEM`              | **[13.4](16-association-properties.md#134-examining-associations)**
| `ITS`               | [1.2](04-basic-introduction.md#12-typing) [1.3](04-basic-introduction.md#13-loading-a-file) [11.2.1](14-input-output.md#1121-open) [11.6.1](14-input-output.md#1161-save) [11.8](14-input-output.md#118-terminal-channels) [11.9](14-input-output.md#119-internal-channels) [11.10](14-input-output.md#1110-the-net-device-the-arpa-network) [11.10.3](14-input-output.md#11103-nets) [19.8](33-compiled-programs.md#198-rsubrs-in-files) [21.8](23-interrupts.md#218-specific-interrupts) [21.8.1](23-interrupts.md#2181-char-received) [21.8.6](23-interrupts.md#2186-clock) [21.8.10](23-interrupts.md#21810-sysdown) [21.8.12](23-interrupts.md#21812-ipc) [21.8.13](23-interrupts.md#21813-inferior) [21.8.15](23-interrupts.md#21815-dangerous-interrupts) [22.4](24-storage-management.md#224-garbage-collection-details) [23.2](25-mdl-as-a-system-process.md#232-names) [23.4](25-mdl-as-a-system-process.md#234-inter-process-communication)
| `ITUPLE`            | **[9.2.2](12-functions.md#922-tuple-the-subr-and-ituple)**
| `IUVECTOR`          | **[7.5.4](10-structured-objects.md#754-ilist-ivector-iuvector-and-istring)**
| `IVECTOR`           | **[7.5.4](10-structured-objects.md#754-ilist-ivector-iuvector-and-istring)**
|                     | |
| `JNAME`             | **[23.2](25-mdl-as-a-system-process.md#232-names)**
|                     | |
| `KEEP-FIXUPS`       | **[19.9](33-compiled-programs.md#199-fixups)** [Appendix 5](appendix-d-knobs.md#appendix-d-knobs-and-initial-settings)
|                     | |
| `L-INS`             | **[16.1](19-errors-frames-etc.md#161-listen)**
| `L-OUTS`            | **[16.1](19-errors-frames-etc.md#161-listen)**
| `L=?`               | **[8.2.1](11-truth.md#821-arithmetic)**
| `L?`                | **[8.2.1](11-truth.md#821-arithmetic)**
| `LAST-OUT`          | **[16.1](19-errors-frames-etc.md#161-listen)**
| `LEGAL?`            | [9.2.1](12-functions.md#921-tuple-and-tuple-the-type) [9.8](12-functions.md#98-activation-name-act-again-and-return) [10.4](13-looping.md#104-go-and-tag) [12.1.1](15-locatives.md#1211-lloc) [12.3.1](15-locatives.md#1231-in) [20.8](22-coroutines.md#208-sneakiness-with-processes) **[22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors)** [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `LENGTH`            | **[7.1.1](10-structured-objects.md#711-length)** [8.2.4](11-truth.md#824-object-properties)
| `LENGTH?`           | **[8.2.4](11-truth.md#824-object-properties)**
| `LERR\`             | **[16.3.3](19-errors-frames-etc.md#1633-frame-the-subr)** [16.8](19-errors-frames-etc.md#168-control-s-s)
| `LINK`              | **[17.1.2](20-macro-operations.md#1712-link)**
| `LIST`              | **[7.2.1](10-structured-objects.md#721-list)** [7.5.2](10-structured-objects.md#752-quote) **[7.5.3](10-structured-objects.md#753-list-vector-uvector-and-string-the-subrs)** **[7.6.1](10-structured-objects.md#761-list-the-primtype)** [7.7.4](10-structured-objects.md#774-note-on-efficiency) [8.2.2](11-truth.md#822-equality-and-membership) [21.8.4](23-interrupts.md#2184-gc) [24.1](26-efficiency-and-tastefulness.md#241-efficiency) [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage) [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `LISTEN`            | **[16.1](19-errors-frames-etc.md#161-listen)** [16.4](19-errors-frames-etc.md#164-erret) [20.1](22-coroutines.md#201-process-the-type) [21.7.2](23-interrupts.md#2172-int-level)
| `LLOC`              | **[12.1.1](15-locatives.md#1211-lloc)** [20.8](22-coroutines.md#208-sneakiness-with-processes) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors)
| `LMAP\`             | **[10.3.3](13-looping.md#1033-mapleave)**
| `LOAD`              | [11.2.1](14-input-output.md#1121-open) **[11.7.1](14-input-output.md#1171-load)**
| `LOCA`              | **[12.1.3](15-locatives.md#1213-at)**
| `LOCAS`             | **[12.1.4](15-locatives.md#1214-getpl-and-getl)**
| `LOCATIVE`          | **[14.1](17-data-type-declarations.md#141-patterns)** [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `LOCATIVE?`         | **[12.2](15-locatives.md#122-locative)**
| `LOCB`              | **[12.1.3](15-locatives.md#1213-at)**
| `LOCD`              | **[12.1.1](15-locatives.md#1211-lloc)** [12.1.2](15-locatives.md#1212-gloc) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `LOCL`              | **[12.1.3](15-locatives.md#1213-at)**
| `LOCR`              | **[19.4](33-compiled-programs.md#194-pure-and-impure-code)**
| `LOCS`              | **[12.1.3](15-locatives.md#1213-at)**
| `LOCT`              | **[12.1.3](15-locatives.md#1213-at)**
| `LOCU`              | **[12.1.3](15-locatives.md#1213-at)**
| `LOCV`              | **[12.1.3](15-locatives.md#1213-at)**
| `LOG`               | **[5.5](08-simple-functions.md#55-examples-comments)**
| `LOGOUT`            | **[23.3](25-mdl-as-a-system-process.md#233-exits)**
| `LOOKUP`            | **[15.7.3](18-lexical-blocking.md#1573-lookup)**
| `LOSE`              | [7.5.4](10-structured-objects.md#754-ilist-ivector-iuvector-and-istring) [7.6.3.1](10-structured-objects.md#7631-grow) [7.6.5.2](10-structured-objects.md#7652-chutype)
| `LPARSE`            | **[7.6.6.3](10-structured-objects.md#7663-lparse)** **[15.7.2](18-lexical-blocking.md#1572-parse-and-lparse-again)** [17.1.3](20-macro-operations.md#1713-program-defined-macro-characters) **[17.1.3.3](20-macro-operations.md#17133-parse-and-lparse-finally)**
| `LPROG\`            | **[10.1.2](13-looping.md#1012-again-and-return-in-prog-and-repeat)**
| `LSH`               | **[18.6](21-machine-words-and-bits.md#186-bitwise-shifting-operations)**
| `LVAL`              | **[4.3.2](07-values-of-atoms.md#432-lval)** [5.3](08-simple-functions.md#53-application-of-functions-binding) [12.1.1](15-locatives.md#1211-lloc) [12.4](15-locatives.md#124-note-on-locatives) [20.1](22-coroutines.md#201-process-the-type) [20.8](22-coroutines.md#208-sneakiness-with-processes) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [24.4](26-efficiency-and-tastefulness.md#244-global-and-local-values)
|                     | |
| `MACRO`             | [10.1.2](13-looping.md#1012-again-and-return-in-prog-and-repeat) **[17.2.1](20-macro-operations.md#1721-defmac-and-expand)**
| `MAIN`              | **[20.7.2](22-coroutines.md#2072-main)** [20.7.4](22-coroutines.md#2074-resumer) [22.4](24-storage-management.md#224-garbage-collection-details)
| `MANIFEST`          | **[14.5.1](17-data-type-declarations.md#1451-gdecl-and-manifest)**
| `MANIFEST?`         | **[14.5.2](17-data-type-declarations.md#1452-manifest-and-unmanifest)**
| `MAPF`              | **[10.2](13-looping.md#102-mapf-and-mapr-basics)** [10.2.1](13-looping.md#1021-mapf)
| `MAPLEAVE`          | **[10.3.3](13-looping.md#1033-mapleave)**
| `MAPR`              | **[10.2](13-looping.md#102-mapf-and-mapr-basics)** [10.2.2](13-looping.md#1022-mapr)
| `MAPRET`            | **[10.3.1](13-looping.md#1031-mapret)**
| `MAPSTOP`           | **[10.3.2](13-looping.md#1032-mapstop)**
| `MAX`               | [3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)
| `ME`                | **[20.7.3](22-coroutines.md#2073-me)** [22.4](24-storage-management.md#224-garbage-collection-details)
| `MEMBER`            | **[8.2.2](11-truth.md#822-equality-and-membership)**
| `MEMQ`              | **[8.2.2](11-truth.md#822-equality-and-membership)**
| `MIN`               | [3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)
| `MOBLIST`           | **[15.2.2](18-lexical-blocking.md#1522-moblist)** [15.8](18-lexical-blocking.md#158-example-another-solution-to-the-inc-problem)
| `MOD`               | [3.4](06-built-in-functions.md#34-examples--and-fix-arithmetic)
| `MONAD?`            | **[8.2.4](11-truth.md#824-object-properties)**
| `MUDDLE`            | **[1.3](04-basic-introduction.md#13-loading-a-file)** **[11.6](14-input-output.md#116-save-files)** **[15.5](18-lexical-blocking.md#155-initial-state)**
|                     | |
| `N==?`              | **[8.2.2](11-truth.md#822-equality-and-membership)**
| `N=?`               | **[8.2.2](11-truth.md#822-equality-and-membership)**
| `NBIN`              | **[19.8](33-compiled-programs.md#198-rsubrs-in-files)**
| `NETACC`            | **[11.10.2](14-input-output.md#11102-netacc)**
| `NETS`              | [11.2.1](14-input-output.md#1121-open) **[11.10.3](14-input-output.md#11103-nets)**
| `NETSTATE`          | **[11.10.1](14-input-output.md#11101-netstate)**
| `NEWTYPE`           | **[6.4.3](09-data-types.md#643-newtype)** **[14.6](17-data-type-declarations.md#146-newtype-again)** [19.5](33-compiled-programs.md#195-type-c-and-type-w) [21.8.4](23-interrupts.md#2184-gc) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors)
| `NEXT`              | **[13.4](16-association-properties.md#134-examining-associations)**
| `NEXTCHR`           | [10.3.4](13-looping.md#1034-only-two-arguments) **[11.1.1.3](14-input-output.md#11113-nextchr)** [11.2.1](14-input-output.md#1121-open) [21.8.7](23-interrupts.md#2187-blocked)
| `NM1`               | **[11.2.1](14-input-output.md#1121-open)** [Appendix 5](appendix-d-knobs.md#appendix-d-knobs-and-initial-settings)
| `NM2`               | **[11.2.1](14-input-output.md#1121-open)** [Appendix 5](appendix-d-knobs.md#appendix-d-knobs-and-initial-settings)
| `NOT`               | **[8.2.3](11-truth.md#823-boolean-operators)**
| `NTH`               | **[7.1.2](10-structured-objects.md#712-nth)** [9.10](12-functions.md#910-apply)
|                     | |
| `OBLIST`            | [11.1.2.3](14-input-output.md#11123-princ) **[15.2.1](18-lexical-blocking.md#1521-oblist-names)** **[15.5](18-lexical-blocking.md#155-initial-state)** [16.1](19-errors-frames-etc.md#161-listen) [20.1](22-coroutines.md#201-process-the-type) [22.3](24-storage-management.md#223-other-storage)
| `OBLIST?`           | **[15.2.3](18-lexical-blocking.md#1523-oblist)**
| `OFF`               | **[21.4](23-interrupts.md#214-off)**
| `OFFSET`            | **[14.8](17-data-type-declarations.md#148-offset)** [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `ON`                | **[21.6](23-interrupts.md#216-other-subrs)**
| `OPEN`              | **[11.2.1](14-input-output.md#1121-open)** [11.3](14-input-output.md#113-end-of-file-routine) [11.7.7](14-input-output.md#1177-reset) [11.9](14-input-output.md#119-internal-channels) [11.10](14-input-output.md#1110-the-net-device-the-arpa-network) [21.8.1](23-interrupts.md#2181-char-received)
| `OPEN-NR`           | **[11.2.2](14-input-output.md#1122-open-nr)**
| `OPT`               | **[14.1](17-data-type-declarations.md#141-patterns)**
| `OPTIONAL`          | **[14.1](17-data-type-declarations.md#141-patterns)**
| `OR`                | **[8.2.3](11-truth.md#823-boolean-operators)** [8.4.1](11-truth.md#841-and-and-or-as-short-conds)
| `OR?`               | **[8.2.3](11-truth.md#823-boolean-operators)** [10.2.3](13-looping.md#1023-examples)
| `ORB`               | **[18.5](21-machine-words-and-bits.md#185-bitwise-boolean-operations)**
| `OUTCHAN`           | [6.4.4](09-data-types.md#644-printtype-evaltype-and-applytype) **[11.2.7](14-input-output.md#1127-inchan-and-outchan)** [14.1](17-data-type-declarations.md#141-patterns) [16.1](19-errors-frames-etc.md#161-listen)
| `OVERFLOW`          | **[16.9](19-errors-frames-etc.md#169-overflow)**
|                     | |
| `PARSE`             | **[7.6.6.2](10-structured-objects.md#7662-parse)** **[15.7.2](18-lexical-blocking.md#1572-parse-and-lparse-again)** [15.7.3](18-lexical-blocking.md#1573-lookup) [17.1.3](20-macro-operations.md#1713-program-defined-macro-characters) **[17.1.3.3](20-macro-operations.md#17133-parse-and-lparse-finally)** [17.2.1](20-macro-operations.md#1721-defmac-and-expand)
| `PARSE-STRING`      | **[17.1.3.3](20-macro-operations.md#17133-parse-and-lparse-finally)**
| `PARSE-TABLE`       | **[17.1.3.1](20-macro-operations.md#17131-read-finally)**
| `PCODE`             | **[19.4](33-compiled-programs.md#194-pure-and-impure-code)**
| `PNAME`             | [2.5](05-read-evaluate-print.md#25-example-type-atom-pname) **[15.7.7](18-lexical-blocking.md#1577-pname)** [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `PRIMTYPE`          | **[6.3.2](09-data-types.md#632-primtype)**
| `PRIMTYPE-C`        | **[19.5](33-compiled-programs.md#195-type-c-and-type-w)**
| `PRIN1`             | **[11.1.2.2](14-input-output.md#11122-prin1)** [11.2.1](14-input-output.md#1121-open) [11.8](14-input-output.md#118-terminal-channels)
| `PRINC`             | **[11.1.2.3](14-input-output.md#11123-princ)** [11.2.1](14-input-output.md#1121-open) [11.8](14-input-output.md#118-terminal-channels)
| `PRINT`             | **[2.1](05-read-evaluate-print.md#21-general)** [2.6.2](05-read-evaluate-print.md#262-read-and-print-versus-floating-point-numbers) [6.4.4](09-data-types.md#644-printtype-evaltype-and-applytype) **[11.1.2.1](14-input-output.md#11121-print)** [11.2.1](14-input-output.md#1121-open) [11.8](14-input-output.md#118-terminal-channels) [15.4](18-lexical-blocking.md#154-print-and-oblists)
| `PRINTB`            | [11.2.1](14-input-output.md#1121-open) **[11.4.2.1](14-input-output.md#11421-printb)**
| `PRINTSTRING`       | [11.2.1](14-input-output.md#1121-open) **[11.4.2.2](14-input-output.md#11422-printstring)**
| `PRINTTYPE`         | **[6.4.4](09-data-types.md#644-printtype-evaltype-and-applytype)**
| `PROCESS`           | [16.1](19-errors-frames-etc.md#161-listen) **[20.1](22-coroutines.md#201-process-the-type)** [20.3](22-coroutines.md#203-process-the-subr) [21.9](23-interrupts.md#219-user-defined-interrupts) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `PROG`              | [9.8](12-functions.md#98-activation-name-act-again-and-return) **[10.1](13-looping.md#101-prog-and-repeat)** [24.1](26-efficiency-and-tastefulness.md#241-efficiency)
| `PURE-PAGE-LOADER`  | **[21.8.4](23-interrupts.md#2184-gc)**
| `PURIFY`            | [11.6](14-input-output.md#116-save-files) [21.8.4](23-interrupts.md#2184-gc) [22.3](24-storage-management.md#223-other-storage) **[22.9.2](24-storage-management.md#2292-purify)**
| `PUT`               | **[7.1.4](10-structured-objects.md#714-put)** [7.4](10-structured-objects.md#74-examples) [7.7.4](10-structured-objects.md#774-note-on-efficiency) [9.10](12-functions.md#910-apply) **[13.1.2](16-association-properties.md#1312-put)**
| `PUT-DECL`          | **[14.7.3](17-data-type-declarations.md#1473-get-decl-and-put-decl)** [14.8](17-data-type-declarations.md#148-offset)
| `PUTBITS`           | **[18.4](21-machine-words-and-bits.md#184-putbits)**
| `PUTPROP`           | **[13.1.1](16-association-properties.md#1311-putprop)**
| `PUTREST`           | **[7.6.1.1](10-structured-objects.md#7611-putrest)** [7.8.1](10-structured-objects.md#781-self-subset)
|                     | |
| `QUICK-ENTRY`       | [19.3](33-compiled-programs.md#193-rsubr-linking) [Appendix 3](appendix-b-types.md#appendix-b-the-types)
| `QUICK-RSUBR`       | [19.3](33-compiled-programs.md#193-rsubr-linking) [Appendix 3](appendix-b-types.md#appendix-b-the-types)
| `QUIT`              | **[23.3](25-mdl-as-a-system-process.md#233-exits)**
| `QUITTER`           | **[21.8.1](23-interrupts.md#2181-char-received)**
| `QUOTE`             | **[7.5.2](10-structured-objects.md#752-quote)** [9.4](12-functions.md#94-quoted-arguments) [9.7](12-functions.md#97-eval-and-bind)
|                     | |
| `RANDOM`            | **[3.5](06-built-in-functions.md#35-arithmetic-details)**
| `READ`              | [2.1](05-read-evaluate-print.md#21-general) [2.6.1](05-read-evaluate-print.md#261-read-and-fixed-point-numbers) **[11.1.1.1](14-input-output.md#11111-read)** [11.2.1](14-input-output.md#1121-open) [13.3](16-association-properties.md#133-examples-of-association) [15.3](18-lexical-blocking.md#153-read-and-oblists) **[15.7.1](18-lexical-blocking.md#1571-read-again)** **[17.1.3.1](20-macro-operations.md#17131-read-finally)** [21.8.7](23-interrupts.md#2187-blocked)
| `READ-TABLE`        | **[17.1.3.1](20-macro-operations.md#17131-read-finally)**
| `READA`             | **[17.1.3.1](20-macro-operations.md#17131-read-finally)**
| `READB`             | [11.2.1](14-input-output.md#1121-open) **[11.4.1.1](14-input-output.md#11411-readb)**
| `READCHR`           | [10.3.4](13-looping.md#1034-only-two-arguments) **[11.1.1.2](14-input-output.md#11112-readchr)** [11.2.1](14-input-output.md#1121-open) [11.3](14-input-output.md#113-end-of-file-routine) [11.8](14-input-output.md#118-terminal-channels) [11.8.3](14-input-output.md#1183-tyi) [21.8.7](23-interrupts.md#2187-blocked)
| `READSTRING`        | [11.2.1](14-input-output.md#1121-open) **[11.4.1.2](14-input-output.md#11412-readstring)** [11.8](14-input-output.md#118-terminal-channels)
| `REALTIMER`         | **[21.8.14](23-interrupts.md#21814-runt-and-realt)**
| `REDEFINE`          | **[5.4](08-simple-functions.md#54-defining-functions-function-and-define)** [Appendix 5](appendix-d-knobs.md#appendix-d-knobs-and-initial-settings)
| `REMOVE`            | **[15.7.5](18-lexical-blocking.md#1575-remove)** [15.8](18-lexical-blocking.md#158-example-another-solution-to-the-inc-problem)
| `RENAME`            | [11.2.1](14-input-output.md#1121-open) **[11.7.9](14-input-output.md#1179-rename)**
| `REP`               | **[16.1](19-errors-frames-etc.md#161-listen)**
| `REPEAT`            | [9.8](12-functions.md#98-activation-name-act-again-and-return) **[10.1](13-looping.md#101-prog-and-repeat)** [24.1](26-efficiency-and-tastefulness.md#241-efficiency)
| `RESET`             | [11.2.1](14-input-output.md#1121-open) [11.2.3](14-input-output.md#1123-channel-the-subr) **[11.7.7](14-input-output.md#1177-reset)** [11.8](14-input-output.md#118-terminal-channels)
| `REST`              | **[7.1.3](10-structured-objects.md#713-rest)** [7.4](10-structured-objects.md#74-examples) [8.2.4](11-truth.md#824-object-properties) **[14.1](17-data-type-declarations.md#141-patterns)** [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `RESTORE`           | [11.6](14-input-output.md#116-save-files) **[11.6.2](14-input-output.md#1162-restore)**
| `RESUMABLE`         | **[20.2](22-coroutines.md#202-state-of-a-process)**
| `RESUME`            | **[20.4](22-coroutines.md#204-resume)** [20.6](22-coroutines.md#206-example) [20.7.1](22-coroutines.md#2071-break-seq) [21.9](23-interrupts.md#219-user-defined-interrupts)
| `RESUMER`           | **[20.7.4](22-coroutines.md#2074-resumer)**
| `RETRY`             | **[16.5](19-errors-frames-etc.md#165-retry)** [Appendix 1](appendix-h-object-representation.md#h3-the-control-stack)
| `RETURN`            | **[9.8](12-functions.md#98-activation-name-act-again-and-return)** **[10.1.2](13-looping.md#1012-again-and-return-in-prog-and-repeat)** [20.8](22-coroutines.md#208-sneakiness-with-processes)
| `RGLOC`             | **[19.4](33-compiled-programs.md#194-pure-and-impure-code)**
| `ROOT`              | **[15.5](18-lexical-blocking.md#155-initial-state)** [15.8](18-lexical-blocking.md#158-example-another-solution-to-the-inc-problem)
| `ROT`               | **[18.6](21-machine-words-and-bits.md#186-bitwise-shifting-operations)**
| `RSUBR`             | [16.3](19-errors-frames-etc.md#163-frame-the-type) **[19.1](33-compiled-programs.md#191-rsubr-the-type)** **[19.6](33-compiled-programs.md#196-rsubr-the-subr)** [22.3](24-storage-management.md#223-other-storage)
| `RSUBR-ENTRY`       | [16.3](19-errors-frames-etc.md#163-frame-the-type) **[19.7](33-compiled-programs.md#197-rsubr-entry)**
| `RSUBR-LINK`        | **[19.3](33-compiled-programs.md#193-rsubr-linking)** [Appendix 5](appendix-d-knobs.md#appendix-d-knobs-and-initial-settings)
| `rubout`            | **[1.2](04-basic-introduction.md#12-typing)** [11.1.1](14-input-output.md#1111-input) [11.8.1](14-input-output.md#1181-echopair)
| `RUNABLE`           | **[20.2](22-coroutines.md#202-state-of-a-process)**
| `RUNINT`            | **[21.5.2](23-interrupts.md#2152-handler)**
| `RUNNING`           | **[20.2](22-coroutines.md#202-state-of-a-process)**
| `RUNTIMER`          | **[21.8.14](23-interrupts.md#21814-runt-and-realt)**
|                     | |
| `SAVE`              | [11.6](14-input-output.md#116-save-files) **[11.6.1](14-input-output.md#1161-save)** [19.4](33-compiled-programs.md#194-pure-and-impure-code) [22.9.2](24-storage-management.md#2292-purify)
| `SEGMENT`           | **[7.7](10-structured-objects.md#77-segments)** [8.2.2](11-truth.md#822-equality-and-membership) [17.1.3.1](20-macro-operations.md#17131-read-finally)
| `SEND`              | **[23.4.1](25-mdl-as-a-system-process.md#2341-send-and-send-wait)**
| `SEND-WAIT`         | **[23.4.1](25-mdl-as-a-system-process.md#2341-send-and-send-wait)**
| `SET`               | **[4.3.1](07-values-of-atoms.md#431-set)** [5.3](08-simple-functions.md#53-application-of-functions-binding) [20.8](22-coroutines.md#208-sneakiness-with-processes) [21.8.4](23-interrupts.md#2184-gc) [22.3](24-storage-management.md#223-other-storage)
| `SETG`              | **[4.2.1](07-values-of-atoms.md#421-setg)** [5.3](08-simple-functions.md#53-application-of-functions-binding) [21.8.4](23-interrupts.md#2184-gc) [22.3](24-storage-management.md#223-other-storage)
| `SETLOC`            | [12.1.1](15-locatives.md#1211-lloc) **[12.3.2](15-locatives.md#1232-setloc)** [12.4](15-locatives.md#124-note-on-locatives)
| `SIN`               | **[5.5](08-simple-functions.md#55-examples-comments)**
| `SLEEP`             | **[21.10.2](23-interrupts.md#21102-sleep)**
| `SNAME`             | **[11.7.3](14-input-output.md#1173-sname)**
| `SNM`               | **[11.2.1](14-input-output.md#1121-open)** [11.6.1](14-input-output.md#1161-save) [11.7.3](14-input-output.md#1173-sname) [Appendix 5](appendix-d-knobs.md#appendix-d-knobs-and-initial-settings)
| `SORT`              | **[7.6.3.2](10-structured-objects.md#7632-sort)** [8.2.2](11-truth.md#822-equality-and-membership)
| `SORTX`             | [7.6.3.2](10-structured-objects.md#7632-sort)
| `SPECIAL`           | **[14.1](17-data-type-declarations.md#141-patterns)** [17.2](20-macro-operations.md#172-eval-macros) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [Appendix 1](appendix-h-object-representation.md#h4-variable-bindings)
| `SPECIAL-CHECK`     | **[14.7.2](17-data-type-declarations.md#1472-special-check-and-special-mode)**
| `SPECIAL-MODE`      | [14.1](17-data-type-declarations.md#141-patterns) **[14.7.2](17-data-type-declarations.md#1472-special-check-and-special-mode)**
| `SPLICE`            | **[17.1.3.1](20-macro-operations.md#17131-read-finally)**
| `SPNAME`            | **[15.7.8](18-lexical-blocking.md#1578-spname)**
| `SQRT`              | **[5.5](08-simple-functions.md#55-examples-comments)**
| `SQUOTA`            | [Appendix 2](appendix-a-subrs.md#appendix-a-the-subrs-and-fsubrs)
| `STACKFORM`         | [10.3.5](13-looping.md#1035-stackform)
| `STATE`             | **[20.2](22-coroutines.md#202-state-of-a-process)**
| `STORAGE`           | **[22.2.2](24-storage-management.md#2222-non-garbage-collected-storage-the-primtype)**
| `STRCOMP`           | **[8.2.2](11-truth.md#822-equality-and-membership)**
| `STRING`            | **[7.2.4](10-structured-objects.md#724-string)** **[7.5.3](10-structured-objects.md#753-list-vector-uvector-and-string-the-subrs)** **[7.6.6](10-structured-objects.md#766-string-the-primtype-and-character)** [7.6.7](10-structured-objects.md#767-bytes) [11.1.2.3](14-input-output.md#11123-princ) [17.1.3.1](20-macro-operations.md#17131-read-finally) [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `STRUCTURED`        | **[14.1](17-data-type-declarations.md#141-patterns)**
| `STRUCTURED?`       | **[8.2.4](11-truth.md#824-object-properties)**
| `SUBR`              | **[3.3](06-built-in-functions.md#33-built-in-functions-type-subr-type-fsubr)** [4.2.3](07-values-of-atoms.md#423-note-on-subrs-and-fsubrs) [16.3](19-errors-frames-etc.md#163-frame-the-type)
| `Subroutine`        | [3.3](06-built-in-functions.md#33-built-in-functions-type-subr-type-fsubr) **[16.3](19-errors-frames-etc.md#163-frame-the-type)**
| `SUBSTITUTE`        | **[22.9.1](24-storage-management.md#2291-substitute)**
| `SUBSTRUC`          | **[7.1.7](10-structured-objects.md#717-substruc)** [7.4](10-structured-objects.md#74-examples)
| `SUICIDE`           | **[20.7.5](22-coroutines.md#2075-suicide)**
|                     | |
| `T`                 | **[8.2](11-truth.md#82-predicates)**
| `TAG`               | **[10.4](13-looping.md#104-go-and-tag)** [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors)
| `TEMPLATE`          | **[7.2.6](10-structured-objects.md#726-template)** **[7.6.8](10-structured-objects.md#768-template)** [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `Tenex`             | [1.2](04-basic-introduction.md#12-typing) [1.3](04-basic-introduction.md#13-loading-a-file) [11.2.1](14-input-output.md#1121-open) [11.6.1](14-input-output.md#1161-save) [11.9](14-input-output.md#119-internal-channels) [11.10](14-input-output.md#1110-the-net-device-the-arpa-network) [11.10.3](14-input-output.md#11103-nets) [16.8](19-errors-frames-etc.md#168-control-s-s) [19.8](33-compiled-programs.md#198-rsubrs-in-files) [21.2](23-interrupts.md#212-event) [21.8.1](23-interrupts.md#2181-char-received) [21.8.6](23-interrupts.md#2186-clock) [21.8.10](23-interrupts.md#21810-sysdown) [21.8.12](23-interrupts.md#21812-ipc) [21.8.13](23-interrupts.md#21813-inferior) [21.8.14](23-interrupts.md#21814-runt-and-realt) [21.8.15](23-interrupts.md#21815-dangerous-interrupts) [Appendix 2](appendix-a-subrs.md#appendix-a-the-subrs-and-fsubrs)
| `TERPRI`            | [8.4.1](11-truth.md#841-and-and-or-as-short-conds) **[11.1.2.4](14-input-output.md#11124-terpri)** [11.2.1](14-input-output.md#1121-open)
| `THIS-PROCESS`      | **[20.7.2](22-coroutines.md#2072-main)** **[20.7.3](22-coroutines.md#2073-me)**
| `TIME`              | **[23.1](25-mdl-as-a-system-process.md#231-time)**
| `TO`                | **[11.7.9](14-input-output.md#1179-rename)**
| `TOP`               | **[7.6.2.2](10-structured-objects.md#7622-top)** [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `TOPLEVEL`          | **[16.3.3](19-errors-frames-etc.md#1633-frame-the-subr)**
| `Tops-20`           | [1.2](04-basic-introduction.md#12-typing) [1.3](04-basic-introduction.md#13-loading-a-file) [11.2.1](14-input-output.md#1121-open) [11.6.1](14-input-output.md#1161-save) [11.9](14-input-output.md#119-internal-channels) [11.10](14-input-output.md#1110-the-net-device-the-arpa-network) [11.10.3](14-input-output.md#11103-nets) [16.8](19-errors-frames-etc.md#168-control-s-s) [19.8](33-compiled-programs.md#198-rsubrs-in-files) [21.2](23-interrupts.md#212-event) [21.8.1](23-interrupts.md#2181-char-received) [21.8.6](23-interrupts.md#2186-clock) [21.8.10](23-interrupts.md#21810-sysdown) [21.8.12](23-interrupts.md#21812-ipc) [21.8.13](23-interrupts.md#21813-inferior) [21.8.14](23-interrupts.md#21814-runt-and-realt) [21.8.15](23-interrupts.md#21815-dangerous-interrupts) [Appendix 2](appendix-a-subrs.md#appendix-a-the-subrs-and-fsubrs)
| `TTYECHO`           | [11.2.1](14-input-output.md#1121-open) **[11.8.2](14-input-output.md#1182-ttyecho)** [16.1](19-errors-frames-etc.md#161-listen)
| `TUPLE`             | **[9.2.1](12-functions.md#921-tuple-and-tuple-the-type)** **[9.2.2](12-functions.md#922-tuple-the-subr-and-ituple)** [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage)
| `TYI`               | [11.2.1](14-input-output.md#1121-open) **[11.8.3](14-input-output.md#1183-tyi)** [21.8.7](23-interrupts.md#2187-blocked) [21.8.8](23-interrupts.md#2188-unblocked)
| `TYPE`              | **[2.2](05-read-evaluate-print.md#22-philosophy-types)** **[6.3.1](09-data-types.md#631-type)** [8.2.4](11-truth.md#824-object-properties) [10.2.3](13-looping.md#1023-examples) [22.1.1](24-storage-management.md#2211-stacks-and-other-internal-vectors) [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage) [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
| `TYPE-C`            | **[19.5](33-compiled-programs.md#195-type-c-and-type-w)**
| `TYPE-W`            | **[19.5](33-compiled-programs.md#195-type-c-and-type-w)**
| `TYPE?`             | **[8.2.4](11-truth.md#824-object-properties)**
| `TYPEPRIM`          | **[6.3.3](09-data-types.md#633-typeprim)**
|                     | |
| `UNAME`             | **[23.2](25-mdl-as-a-system-process.md#232-names)**
| `UNASSIGN`          | **[4.3.3](07-values-of-atoms.md#433-unassign)** [20.8](22-coroutines.md#208-sneakiness-with-processes)
| `UNBOUND`           | [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures) [Appendix 3](appendix-b-types.md#appendix-b-the-types)
| `UNMANIFEST`        | **[14.5.2](17-data-type-declarations.md#1452-manifest-and-unmanifest)**
| `UNPARSE`           | **[7.6.6.4](10-structured-objects.md#7664-unparse)** [15.7.7](18-lexical-blocking.md#1577-pname)
| `UNSPECIAL`         | **[14.1](17-data-type-declarations.md#141-patterns)** [Appendix 1](appendix-h-object-representation.md#h3-the-control-stack) [Appendix 1](appendix-h-object-representation.md#h4-variable-bindings)
| `UNWIND`            | **[16.6](19-errors-frames-etc.md#166-unwind)** [Appendix 1](appendix-h-object-representation.md#h4-variable-bindings)
| `UTYPE`             | **[7.6.5.1](10-structured-objects.md#7651-utype)**
| `UVECTOR`           | **[7.2.3](10-structured-objects.md#723-uvector)** [7.5.2](10-structured-objects.md#752-quote) **[7.5.3](10-structured-objects.md#753-list-vector-uvector-and-string-the-subrs)** **[7.6.4](10-structured-objects.md#764-vector-the-primtype)** [7.6.7](10-structured-objects.md#767-bytes) [24.1](26-efficiency-and-tastefulness.md#241-efficiency) [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage) [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
|                     | |
| `VALID-TYPE?`       | **[6.4.2](09-data-types.md#642-valid-type)**
| `VALRET`            | **[23.3](25-mdl-as-a-system-process.md#233-exits)**
| `VALUE`             | **[4.4](07-values-of-atoms.md#44-value)** **[Chapter 14](17-data-type-declarations.md#17-data-type-declarations)** [20.8](22-coroutines.md#208-sneakiness-with-processes)
| `VECTOR`            | **[7.2.2](10-structured-objects.md#722-vector)** [7.5.2](10-structured-objects.md#752-quote) **[7.5.3](10-structured-objects.md#753-list-vector-uvector-and-string-the-subrs)** **[7.6.5](10-structured-objects.md#765-uvector-the-primtype)** [21.8.4](23-interrupts.md#2184-gc) [24.1](26-efficiency-and-tastefulness.md#241-efficiency) [Appendix 1](appendix-h-object-representation.md#appendix-h-object-representation-and-storage) [Appendix 1](appendix-h-object-representation.md#h2-basic-data-structures)
|                     | |
| `XJNAME`            | **[23.2](25-mdl-as-a-system-process.md#232-names)**
| `XORB`              | **[18.5](21-machine-words-and-bits.md#185-bitwise-boolean-operations)**
| `XUNAME`            | **[23.2](25-mdl-as-a-system-process.md#232-names)**
|                     | |
| `[`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[7.2.2](10-structured-objects.md#722-vector)**
|                     | |
| `\`                 | **[2.6.3.3](05-read-evaluate-print.md#2633--backslash-in-atoms)** **[7.2.4](10-structured-objects.md#724-string)** [11.1.2.3](14-input-output.md#11123-princ) [17.1.3.1](20-macro-operations.md#17131-read-finally)
|                     | |
| `]`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[7.2.2](10-structured-objects.md#722-vector)**
|                     | |
| `^`                 | **[Notation](index.md#notation)** **[11.4.2.3](14-input-output.md#11423-image)**
| `^@`                | **[1.2](04-basic-introduction.md#12-typing)** [7.5.4](10-structured-objects.md#754-ilist-ivector-iuvector-and-istring) [11.1.1](14-input-output.md#1111-input) [11.8.1](14-input-output.md#1181-echopair)
| `^D`                | **[1.2](04-basic-introduction.md#12-typing)** [11.1.1](14-input-output.md#1111-input) [11.8.1](14-input-output.md#1181-echopair)
| `^G`                | **[1.2](04-basic-introduction.md#12-typing)** **[16.7](19-errors-frames-etc.md#167-control-g-g)** [21.8.1](23-interrupts.md#2181-char-received)
| `^L`                | **[1.2](04-basic-introduction.md#12-typing)** [11.1.1](14-input-output.md#1111-input) [11.8.1](14-input-output.md#1181-echopair)
| `^O`                | **[1.2](04-basic-introduction.md#12-typing)** **[16.8](19-errors-frames-etc.md#168-control-s-s)**
| `^S`                | **[1.2](04-basic-introduction.md#12-typing)** [16.1](19-errors-frames-etc.md#161-listen) **[16.8](19-errors-frames-etc.md#168-control-s-s)** [21.8.1](23-interrupts.md#2181-char-received)
|                     | |
| `{`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[7.2.6](10-structured-objects.md#726-template)**
|                     | |
| `}`                 | [2.6.3.1](05-read-evaluate-print.md#2631-non-pnames) **[7.2.6](10-structured-objects.md#726-template)**

## I.3 Environment names, packages, and files

This index carries the recoverable terms from the environment book's
printed index, with links to this book in place of the original page numbers.
The source transcription could not recover some punctuation and control-key
entries; the editing commands themselves are covered in chapter 29.

| name | where to read |
|---|---|
| `"%COMBT TAILOR"` | [discussion](34-the-compilers.md) |
| `"<MDL>SAV FILE"` | [discussion](30-library-system.md#42-the-pure-mapping-library) |
| `"<MDL>FIXUP FILE"` | [discussion](30-library-system.md#42-the-pure-mapping-library) |
| `"ADDED FILES"` | [discussion](30-library-system.md) |
| `"CLEAN"` | [discussion](27-overview.md#27-overview) |
| `"CRITIC"` | [discussion](29-program-writing-debugging.md#311-critic) |
| `"DEBUGR"` | [discussion](27-overview.md#27-overview) |
| `"DELETE FIXUPS"` | [discussion](30-library-system.md) |
| `"DELETE SAVS"` | [discussion](30-library-system.md) |
| `"EDIT"` | [discussion](27-overview.md#27-overview) |
| `"FINDATOM"` | [discussion](29-program-writing-debugging.md#38-findatom) |
| `"FRMSP"` | [discussion](27-overview.md#27-overview) |
| `"GLUE"` | [discussion](31-making-it-run-faster.md#61-glue) |
| `"GRLOAD"` | [discussion](27-overview.md#27-overview) |
| `"L"` | [discussion](28-package-system.md#21-the-theory-of-lexical-blocking-in-mdl) |
| `"LUP"` | [discussion](27-overview.md#27-overview) |
| `"MONITOR"` | [discussion](29-program-writing-debugging.md#372-creating-monitors) |
| `"MUDMAN"` | [discussion](27-overview.md#27-overview) |
| `"MUDSAV;FIXUP FILE"` | [discussion](30-library-system.md#42-the-pure-mapping-library) |
| `"MUDSAV;SAV FILE"` | [discussion](30-library-system.md#42-the-pure-mapping-library) |
| `"MUDTMP"` | [discussion](31-making-it-run-faster.md#611-how-to-glue) |
| `"PDUMP"` | [discussion](31-making-it-run-faster.md#63-pdump) |
| `"PKG"` | [discussion](27-overview.md#27-overview) |
| `"PP"` | [discussion](27-overview.md#27-overview) |
| `"PRELOD"` | [discussion](31-making-it-run-faster.md) |
| `"PURITY"` | [discussion](27-overview.md#27-overview) |
| `"RDB"` | [discussion](27-overview.md#27-overview) |
| `"RECORD"` | [discussion](34-the-compilers.md) |
| `"SUBRFY"` | [discussion](31-making-it-run-faster.md#64-subrfy) |
| `"TEMHAK"` | [discussion](30-library-system.md#303-pymdls-library) |
| `"TEMHLP"` | [discussion](30-library-system.md#303-pymdls-library) |
| `"TEMPLATE"` | [discussion](31-making-it-run-faster.md#66-templates) |
| `"TRACE"` | [discussion](29-program-writing-debugging.md#361-using-trace) |
| `"UNASSM"` | [discussion](27-overview.md#27-overview) |
| `"UNLINK"` | [discussion](29-program-writing-debugging.md#3104-unlink) |
| `*INSERT` | [discussion](35-the-assembler.md#717-pseudo-operations) |
| `ASSIGNED?` | [discussion](29-program-writing-debugging.md#3229-edit-monitors) |
| `BLOCK` | [discussion](28-package-system.md#21-the-theory-of-lexical-blocking-in-mdl) |
| `BOOLEAN` | [discussion](31-making-it-run-faster.md#66-templates) |
| `BOUND?` | [discussion](29-program-writing-debugging.md#376-what-you-cant-do-with-monitors) |
| `BREAKR` | [discussion](29-program-writing-debugging.md#3228-breakpoints) |
| `BUILD-TEMPLATE` | [discussion](31-making-it-run-faster.md#662-assembly-of-templates) |
| `BYTE` | [discussion](29-program-writing-debugging.md) |
| `CAN-NOT-BE-DUMPED` | [discussion](29-program-writing-debugging.md#31-pretty-printing) |
| `CAREFUL` | [discussion](34-the-compilers.md#512-compiler-switches) |
| `CHANNEL` | [discussion](29-program-writing-debugging.md#313-ampersand-printing) |
| `CLEAN-MONITORS` | [discussion](29-program-writing-debugging.md) |
| `CLEANUP` | [discussion](31-making-it-run-faster.md#652-purifying-an-environment) |
| `CLISTF` | [discussion](30-library-system.md#4221-listing-functions) |
| `COMBAT` | [discussion](34-the-compilers.md#52-combat) |
| `COMMENT` | [discussion](29-program-writing-debugging.md#31-pretty-printing) |
| `COMPILE` | [discussion](34-the-compilers.md#3451-compile) |
| `COMPILE-FUNCTION` | [discussion](34-the-compilers.md#531-how-it-works) |
| `CRITIC` | [discussion](29-program-writing-debugging.md#311-critic) |
| `CRITIC-NOTES` | [discussion](29-program-writing-debugging.md#311-critic) |
| `DBMAIN` | [discussion](30-library-system.md#423-using-dbmain) |
| `DEBUG` | [discussion](29-program-writing-debugging.md#35-the-one-step-debugger) |
| `DEBUG-COMPILE` | [discussion](34-the-compilers.md#512-compiler-switches) |
| `DEBUGR` | [discussion](27-overview.md#27-overview) |
| `DECLARE` | [discussion](35-the-assembler.md#711-general-organization) |
| `DEFER-FIND` | [discussion](28-package-system.md#284-where-a-use-finds-a-package) |
| `DEFINE` | [discussion](28-package-system.md#221-sample-package) |
| `DELETE` | [discussion](30-library-system.md#423-using-dbmain) |
| `DMOVE` | [discussion](35-the-assembler.md) |
| `DMOVEM` | [discussion](35-the-assembler.md) |
| `DPOP` | [discussion](35-the-assembler.md) |
| `DPUSH` | [discussion](35-the-assembler.md) |
| `DROP` | [discussion](28-package-system.md#234-drop-and-l-unuse) |
| `DUMP-RSUBRS` | [discussion](31-making-it-run-faster.md#662-assembly-of-templates) |
| `DUMP-TEMPLATES` | [discussion](31-making-it-run-faster.md#662-assembly-of-templates) |
| `E-VERBOSE` | [discussion](29-program-writing-debugging.md#3224-printing-commands) |
| `EDIT` | [discussion](27-overview.md#27-overview) |
| `ENDBLOCK` | [discussion](28-package-system.md#21-the-theory-of-lexical-blocking-in-mdl) |
| `ENDPACKAGE` | [discussion](28-package-system.md#235-endpackage) |
| `EVAL-WHEN` | [discussion](29-program-writing-debugging.md) |
| `EXPFLOAD` | [discussion](29-program-writing-debugging.md#34-loading-and-dumping) |
| `EXPSPLICE` | [discussion](29-program-writing-debugging.md#34-loading-and-dumping) |
| `EXTERNAL` | [discussion](28-package-system.md#232-use) |
| `FEATURE?` | [discussion](29-program-writing-debugging.md#312-program-environments) |
| `FEATURES` | [discussion](29-program-writing-debugging.md#312-program-environments) |
| `FILE-ASSEMBLE` | [discussion](35-the-assembler.md#711-general-organization) |
| `FR&` | [discussion](27-overview.md#27-overview) |
| `FRAMES` | [discussion](29-program-writing-debugging.md#314-examining-the-stack) |
| `FRM` | [discussion](29-program-writing-debugging.md#314-examining-the-stack) |
| `HAIRY-ANALYSIS` | [discussion](34-the-compilers.md#512-compiler-switches) |
| `IN-BREAK` | [discussion](29-program-writing-debugging.md#361-using-trace) |
| `INDENT-MOD` | [discussion](29-program-writing-debugging.md) |
| `INTERNAL-ENTRY` | [discussion](31-making-it-run-faster.md#62-glue-bits) |
| `KILL-PURITY` | [discussion](31-making-it-run-faster.md#651-purifying-rsubrs) |
| `L-COUNTP` | [discussion](30-library-system.md#418-library-utility-functions) |
| `L-FILE` | [discussion](30-library-system.md#418-library-utility-functions) |
| `L-FIND` | [discussion](30-library-system.md#418-library-utility-functions) |
| `L-SEARCH-PATH` | [discussion](28-package-system.md#284-where-a-use-finds-a-package) |
| `L-UNUSE` | [discussion](28-package-system.md#234-drop-and-l-unuse) |
| `LUP-ACT` | [discussion](30-library-system.md) |
| `MACRO-COMPILE` | [discussion](34-the-compilers.md) |
| `MACRO-FLUSH` | [discussion](34-the-compilers.md) |
| `MAGIC-RSUBR` | [discussion](29-program-writing-debugging.md#34-loading-and-dumping) |
| `MANIFEST` | [discussion](29-program-writing-debugging.md#3111-global-problems-with-the-group) |
| `MAT` | [discussion](32-informational-aids.md#82-the-mdl-listing-program-mat) |
| `MAX-SPACE` | [discussion](34-the-compilers.md) |
| `MONSPEC` | [discussion](29-program-writing-debugging.md) |
| `MUDCHK` | [discussion](32-informational-aids.md#81-file-comparison-and-checking-with-mudcom) |
| `MUDDLE` | [discussion](35-the-assembler.md#715-initial-symbols) |
| `MUDINQ` | [discussion](32-informational-aids.md#83-the-mdl-ipc-device-interface-mudinq) |
| `OBLIST` | [discussion](27-overview.md#27-overview) |
| `OUT-FAST` | [discussion](29-program-writing-debugging.md) |
| `OUTCHAN` | [discussion](29-program-writing-debugging.md#312-lower-level-pretty-printing) |
| `PACKAGE` | [discussion](28-package-system.md#221-sample-package) |
| `PACKAGE-FIND` | [discussion](30-library-system.md#411-library-searching) |
| `PACKAGE-MODE` | [discussion](34-the-compilers.md#512-compiler-switches) |
| `PNAME` | [discussion](28-package-system.md#237-entry-name-conflicts) |
| `PPRINT` | [discussion](29-program-writing-debugging.md#311-pprint-control-switches) |
| `PRECOMPILED` | [discussion](34-the-compilers.md#512-compiler-switches) |
| `PRIN1` | [discussion](29-program-writing-debugging.md#31-pretty-printing) |
| `PRINT-CLEANUP` | [discussion](31-making-it-run-faster.md) |
| `PSEUDO` | [discussion](35-the-assembler.md) |
| `PURE?` | [discussion](28-package-system.md#231-entry) |
| `READ!-INTERRUPTS` | [discussion](29-program-writing-debugging.md#371-monitor-internals) |
| `REASONABLE` | [discussion](34-the-compilers.md#512-compiler-switches) |
| `REDO` | [discussion](34-the-compilers.md#512-compiler-switches) |
| `REPAIR` | [discussion](29-program-writing-debugging.md#35-the-one-step-debugger) |
| `ROOT` | [discussion](27-overview.md#27-overview) |
| `RUNBREAK` | [discussion](35-the-assembler.md) |
| `RVECTOR` | [discussion](31-making-it-run-faster.md#62-glue-bits) |
| `SAV` | [discussion](29-program-writing-debugging.md#3104-unlink) |
| `SAVE` | [discussion](30-library-system.md#424-garbage-collection) |
| `SELF-FAST` | [discussion](29-program-writing-debugging.md) |
| `SPECIAL` | [discussion](29-program-writing-debugging.md#3115-specialunspecial-problems) |
| `SQUOZE` | [discussion](28-package-system.md#236-package-restrictions) |
| `STATUS` | [discussion](30-library-system.md#4223-other-functions) |
| `SURV` | [discussion](31-making-it-run-faster.md#611-how-to-glue) |
| `TEMPLATE-DUMP` | [discussion](31-making-it-run-faster.md) |
| `TEMPNAME` | [discussion](34-the-compilers.md) |
| `TITLE` | [discussion](28-package-system.md#235-endpackage) |
| `TYPE-WORD` | [discussion](35-the-assembler.md#717-pseudo-operations) |
| `UNASSEMBLE` | [discussion](35-the-assembler.md#73-unassembling-binary-code) |
| `UNDEF?` | [discussion](35-the-assembler.md) |
| `UNLINK` | [discussion](29-program-writing-debugging.md#3104-unlink) |
| `UNTRACE` | [discussion](29-program-writing-debugging.md#361-using-trace) |
| `USE` | [discussion](28-package-system.md#232-use) |
| `USE-DATUM` | [discussion](28-package-system.md#233-use-datum) |
| `USE-TOTAL` | [discussion](30-library-system.md#414-use-total) |
| `VALUE` | [discussion](29-program-writing-debugging.md#31-pretty-printing) |
| `VERTICAL` | [discussion](29-program-writing-debugging.md#311-pprint-control-switches) |
| `WRITE!-INTERRUPTS` | [discussion](29-program-writing-debugging.md#371-monitor-internals) |
