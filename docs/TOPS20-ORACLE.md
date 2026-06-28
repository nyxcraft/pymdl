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
  ANSI-ASCII transport encoding** (same as decoded in `tools/save_decode.py`) and
  must be unpacked to real 36-bit PDP-10 words before a PDP-10 can use them.

## Progress (2026-06-27)
**Fully automated the TOPS-20 V4.1 install up to the monitor booting.** The
script `tools/oracle/tops20-install.ini` drives, non-interactively via
EXPECT/SEND, the entire dialog:

- the **V4.1 boot workaround** (`break 7` → `boot tu` → `dep 40127
  770000000000` → continue) → reaches `MTBOOT>`,
- `MTBOOT>/L`, `/G143`,
- the structure dialog (replace FS, define PS, 1 pack, channel/unit 0,0, default
  swapping/front-end/bootstrap, prototype BAT blocks) → `[STRUCTURE "PS"
  SUCCESSFULLY DEFINED]` `[PS MOUNTED]`,
- date/time + confirm, `WHY RELOAD? INSTALLATION`,
- → the monitor comes up: `RUNNING DDMP`, `NO SYSJOB`.

That is TOPS-20 booting under full automation. Verified reproducible.

## Open items (next session)
1. **Wake the operator EXEC.** After `NO SYSJOB` the monitor idles; a `^C` should
   give the `@` EXEC. `send after=2000000,"\003"` hasn't yielded `@` yet — try a
   larger delay, a CR after, or sending to the FE line explicitly.
2. **Restore the full system from tape** (DUMPER) so `<SUBSYS>` programs exist;
   then `SAVE` a bootable monitor and reboot from `t20.dsk`.
3. **Get MDL + save into TOPS-20.** Unpack `mdl104.exe`/`madadv.save` from the
   5-byte transport format to real 36-bit words (reuse the `tools/save_decode.py`
   word codec), wrap them in a SIMH `.tap`, and DUMPER-restore into the FS.
4. **Run.** `@RUN MDL104` then `<RESTORE "madadv.save">` → authentic game →
   diff transcripts against pymdl (`tools/playthrough.py`).

## Note
`~/tops20-oracle/` (tape, disk, logs) is outside the repo. Only the recipe
(`tools/oracle/tops20-install.ini`) and this doc are committed.
