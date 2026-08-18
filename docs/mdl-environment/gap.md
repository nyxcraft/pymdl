# Gaps — what is still functionally different

Current differences only, one bullet each; everything else is in
`docs/reports/` (start with `2026-08-16-how-the-84-were-closed.md`).

## Witnessed

- `<IOT8 ,OUTCHAN>` after FLOADing `9006255/librm2/iot8.nbin` stops with
  "ITS .CALL IOT: no OS bridge for this call yet"; the era executes the
  transfer (reports/2026-08-18-round40-the-its-call-surface.md).

## Latent — no difference witnessed, but a place one could appear

- The other 19 ITS `.CALL` names the corpus uses are unbridged too (of 25;
  RQDATE, CORBLK, FILLEN, RFDATE, ACCESS and RFNAME are bridged); each stops
  with the call NAMED.  200 sites in 50 binaries, 43 of them LOAD-OK, so
  they are reachable by applying an entry — `tools/probes/callscan.py`,
  `tools/probes/probe_itscall.py`.
- CORBLK from a DISK CHANNEL (map the file's Nth page, core.83's NCORQD arm)
  stops with the call named; every same-job case is bridged.

## Accepted divergences — real, understood, and not going to be closed

- A SAVE taken with OPAQUE code active resumes in-boot through the parked
  world, but after a REBOOT restores the world without the program: `<SAVE>`
  never returns its second time, so a `<COND (<=? <SAVE .F> "SAVED"> ...)>`
  image comes back alive but un-started.  Both ends now say so — `SAVE: NOT
  RESUMABLE ACROSS REBOOT (why)` when written, `RESTORE: PROGRAM NOT RESUMED
  (why); AT TOP LEVEL` when it happens.  Not closed because the era has no
  such condition to imitate (ITS saved the address space, control stack
  included), erroring at save time would break callers harder than the
  degraded restore does and would break the in-boot case that works, and no
  program in the archive saves from an opaque position
  (reports/2026-08-15-save-usage-census.md,
  reports/2026-08-18-round43-the-restore-that-says-so.md).
