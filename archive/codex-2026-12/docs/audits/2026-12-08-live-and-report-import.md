# Saved analysis and live packet verification — 2026-12-08 IST

The legacy Nmap and ZAP modules and browser source remain in the workspace. There was no export matching the old default PDF filenames in the checked Downloads folder, and no matching scan export was found in the project. The old page source contains response-state and PDF-download paths.

| Check | Result |
| --- | --- |
| Linux backend | 24 tests passed. New cases exercise Nmap service inventory, ZAP XML and JSON, combined legacy JSON, XML entity rejection, live ownership, expiry and stop. |
| Docker | Next.js production build, full HTTP smoke and the isolated HTTPS rehearsal passed. The recovery profile recovered four fixture jobs. |
| Browser | Chrome at 390 px and 1440 px imported and rendered Nmap and ZAP reports, updated a finding, paired the synthetic collector, filtered and paused packets, and cleared the session. |
| Real capture tools | Dumpcap and TShark piped and decoded 10 TCP packets from a local fixture in a network-isolated Linux container. No raw packet file was created by the pipe. |
| Windows adapter | TShark, Dumpcap and Npcap were unavailable at the checked host locations. A physical Windows adapter capture still needs the capture tools installed and the intended interface selected. |

See the [import runbook](../runbooks/import-analysis.md), [live capture runbook](../runbooks/live-capture.md) and [ADR](../decisions/0007-live-metadata-and-saved-reports.md).
