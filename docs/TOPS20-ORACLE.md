# Route C (oracle): run the authentic MDL-104 Zork under TOPS-20

**Why this path.** The lcml `madadv.save` is **MUDDLE version 104**, and the lcml
`mdl104.exe` is the matching **version-104 interpreter**. Running that EXE under a
PDP-10 monitor and `RESTORE`-ing the save reproduces the *exact* authentic game —
the gold-standard oracle to diff pymdl against. (The ITS system we built earlier
has MUDDLE **347**, which would not RESTORE a v104 save — version must match.)

`mdl104.exe` is a TOPS-20/PDP-10 executable, so it needs a TOPS-20 monitor.
The gunkies recipe (Running TOPS-20 V4.1 under SIMH) is the route.

## Assets in hand
- **Emulator:** `its/tools/simh/BIN/pdp10` — Open SIMH V4.1-0 (KS10; has
  EXPECT/SEND for non-interactive driving). `set cpu tops-20` works.
- **Install tape:** `~/tops20-oracle/i.tap` — `bb-d867e-bm_tops20_v41_2020_instl`
  from pdp-10.trailing-edge.com (downloaded, bunzip2'd).
- **Disk:** `~/tops20-oracle/t20.dsk` — RP06, created on first attach.
- **MDL + game:** `~/muddle/lcml/mdl104.exe` (v104 interpreter), `madadv.save`
  (the game), `madadv.help/.info`. NOTE: the lcml files are in the **5-byte/word
  ANSI-ASCII transport encoding** (same as decoded in `~/zork-archive/tools/save_decode.py`) and
  must be unpacked to real 36-bit PDP-10 words before a PDP-10 can use them.

## Progress (2026-06-27)
**TOPS-20 V4.1 is fully installed under automation.** `tools/oracle/tops20-install.ini`
drives the ENTIRE install non-interactively via EXPECT/SEND and restores all
three savesets to `t20.dsk` (now ~317 MB):

- V4.1 boot workaround (`break 7` → `boot tu` → `dep 40127 770000000000` →
  continue) → `MTBOOT>` → `/L`, `/G143`,
- structure dialog → `[STRUCTURE "PS" SUCCESSFULLY DEFINED]`, date, `WHY RELOAD?
  INSTALLATION` → monitor up (`NO SYSJOB`),
- `^C` (sent on `NO SYSJOB`, after a delay) → `NO EXEC` → `MX>`,
- `MX>` `GMTA0:` ×2, `S` → the EXEC banner `TOPS-20 Command processor 5.1(1354)`,
- `@ENABLE`, `$RUN MTA0:` → DLUSER `LOAD`/`EXIT`, `$RUN MTA0:` → DUMPER,
- DUMPER `TAPE MTA0:` then `RESTORE PS:<*>*.*.* PS:<SYSTEM>*.*.*` (and `<SUBSYS>`,
  `<UETP.LIB>`) → three "End of saveset", `EXIT`, `UNLOAD MTA0:`.

**Two non-obvious tricks** that unblocked it: (a) the V4.1 boot bug deposit;
(b) the mini-exec `MX>` recognises commands on the **first character**, so full
words spill extra letters as commands (`START` → START + the `R` fires RESET) —
send only the recognition char + arg (`GMTA0:`, `S`).  The TOPS-20 EXEC ($/@)
takes full words fine.

## Open items (next session)
1. **Boot the installed disk.** `boot rp` currently HALTs at PC 377033 — the disk
   isn't booting via the plain command. Likely a missing post-restore config step
   (make-bootable / write the boot block / SETSPD) before shutdown, or the KS10
   needs a different disk-boot sequence. The full stock install does system
   config after `UNLOAD` (the gunkies transcript's "disk usage / config before
   ^F"); we stopped at `UNLOAD`. Add those steps, then boot from `t20.dsk` to a
   real `@` EXEC (no `MX>`).
2. **Get MDL + save into TOPS-20.** Unpack `mdl104.exe`/`madadv.save` from the
   5-byte transport format to real 36-bit words (reuse the `~/zork-archive/tools/save_decode.py`
   word codec), wrap in a SIMH `.tap`, DUMPER-restore into the FS.
3. **Run.** `@RUN MDL104`, then `<RESTORE "madadv.save">` → authentic game →
   diff transcripts against pymdl (`~/zork-archive/tools/playthrough.py`).

`tools/oracle/tops20-install.ini` is the verified installer (uses relative
`i.tap`/`t20.dsk`; run it from `~/tops20-oracle/`).

## Note
`~/tops20-oracle/` (tape, disk, logs) is outside the repo. Only the recipe
(`tools/oracle/tops20-install.ini`) and this doc are committed.
