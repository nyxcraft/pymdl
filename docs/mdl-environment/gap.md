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
- A SAVE from an un-instrumented position says so at save time and unwinds to
  top level after a reboot.  Every archive SAVE resumes with its
  discriminator intact (reports/2026-08-15-save-usage-census.md).
