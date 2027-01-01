# Testing

```bash
bash scripts/check.sh stack
```

This runs every automated check, independent parts side by side, then starts the stack and catches a real drill. Without `stack` it stops after building the images. It needs Docker and Node.

| Part | Covers |
| --- | --- |
| `test_packets` | Capture formats, cut-off files, captures that start mid-conversation, every file in `samples/captures` when present |
| `test_analysis` | Windows, every attack type, "unclear", contributions adding up to the score, two attacks in the same ten seconds |
| `test_exposure` | Refused targets, scanner output, exact version matching, the web check, ZAP, report imports, websites and reports built to overload it |
| `test_story` | Joining both angles, risk arithmetic, fix order, floods with no known door, cited answers, the PDF |
| `test_api` | Uploads, limits, jobs, live feeds, sensor key, what the lab may reach, the seeded example |
| Frontend | The map layout, the checks that keep other websites out, types |
| `scripts/smoke.py` | The running stack from outside: refusals, a live port scan caught, and saving it as an investigation |

To measure the detector again after changing the simulator or features, see [evaluation](evaluation.md).

## Checks a person should do

Look at Story, Live, Fixes and Detector at desktop and phone widths. Tab through the story map, open an explanation and close it with Escape. Read the PDF.
