# Frontend redesign and ranked retrieval — 2026-12-04 IST

The active frontend uses a responsive navigation shell and shared workspace layout for overview, IDS, SARIF findings and a full-page assistant. The IDS and findings screens retain upload, recent jobs, evidence and export. The original assistant drawer is archived.

Chrome at 390 and 1440 px completed PCAP upload, SARIF upload and triage, report download, a two-source answer, abstention and clearing the conversation. The tested screens had no horizontal overflow or page errors. Captures show the running Docker frontend with synthetic evidence.

| Retrieval check | Keyword baseline | Ranked retrieval |
| --- | ---: | ---: |
| Exact reference sets, same ten-source library | 8/11 | 11/11 |
| Citation recall | 60% | 100% |
| Citation precision | 100% | 100% |
| False coverage on three unsupported cases | 0 | 0 |

The existing 16-case regression also passed. These are curated fixture results. The implementation uses extractive composition from approved excerpts. Generalization and model-backed generation remain separate validation work.

New material was checked against the reference sources. [Session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [secrets management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html), [file upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html), [server-side request forgery prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).
