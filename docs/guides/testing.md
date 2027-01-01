# Testing

```bash
bash scripts/check.sh stack
```

This runs every automated check, independent parts side by side, then starts the stack and tries both tools and the assistant from outside. Without `stack` it stops after building the images. It needs Docker and Node.

| Part | Covers |
| --- | --- |
| `test_separate` | The scanner and intrusion detection never import each other, and the assistant imports neither |
| `test_packets` | Capture formats, cut-off files, captures that start mid-conversation, every file in `samples/captures` when present |
| `test_detection` | Windows, every attack type, "unclear", contributions adding up to the score, two attacks in the same ten seconds |
| `test_incident` | The account of a recording, floods with no known service, answers that cite it, the PDF |
| `test_scanner` | Refused targets, scanner output, exact version matching, the web check, ZAP, report imports, websites and reports built to overload it |
| `test_assessment` | Risk arithmetic, fix order, simulation, answers that cite it, the PDF |
| `test_chat` | The search model against the original, exact CVE lookup, off-topic questions, follow-ups, Gemini held to the evidence, nothing sent when it is off |
| `test_store` | Saving, deleting, and splitting records of version 1 without losing any |
| `test_api` | Uploads, limits, jobs, live feeds, sensor key, what the lab may reach, the seeded examples |
| Frontend | The map layouts, showing answers as text, the checks that keep other websites out, types |
| `scripts/smoke.py` | The running stack from outside: refusals, a live port scan caught and saved, the decoy checked, an answer from the library |

To measure the detector again after changing the simulator or features, see [evaluation](evaluation.md).

## Checks a person should do

Look at the start page, both tools and Live at desktop and phone widths, with the assistant open and closed. Tab through a map, open an explanation and close it with Escape. Upload a recording and a report with the buttons. Read both PDFs.
