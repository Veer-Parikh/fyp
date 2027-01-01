# Architecture

```mermaid
flowchart LR
  ui[Browser] -->|same origin /api| web[Next.js server]
  web --> api
  subgraph api[FastAPI]
    scanner[Vulnerability scanner]
    ids[Intrusion detection]
    chat[Assistant]
  end
  scanner --> nmap[Nmap and web check]
  scanner -. optional .-> zap[OWASP ZAP]
  chat --> lib[(Library: guidance and known flaws)]
  scanner --> lib
  chat -. if switched on .-> gem[Gemini]
  scanner --> sys[(Systems)]
  ids --> rec[(Recordings)]
  subgraph lab[Sealed lab network, no route out]
    runner[Attack runner] --> target[Decoy]
    sensor[Sensor] --- target
  end
  sensor -->|packet headers| ids
  ids -->|start an attack| runner
```

## Two tools that do not know each other

`scanner/` and `ids/` never import each other, and their records are in separate tables with no link. `test_separate.py` fails if that changes. Only `api.py` knows both, to attach their routes and to hand the assistant the one record that is open.

```
recording or live packets ─▶ 10-second windows ─▶ detector ─▶ explanation ─▶ what happened ─▶ PDF
checks and imported reports ─▶ doors ─▶ known flaws and weak settings ─▶ risk and fixes ─▶ PDF
question ─▶ CVE lookup + word search + meaning search ─▶ cited passages ─▶ answer (library or Gemini)
```

Uploads, replays and live traffic go through the same code, so a live detection and an uploaded one mean the same thing. A port scan is hundreds of connections that each look harmless, so Parallax judges what one machine did to another over ten seconds.

## Modules

| Path in `backend/parallax/` | Owns |
| --- | --- |
| `ids/packets.py`, `behaviour.py` | Reading PCAP, PCAPNG and raw frames into header-only records; windows and their measurements |
| `ids/detector.py`, `detections.py` | Scoring, contributions, what would flip a verdict; joining windows into detections |
| `ids/incident.py`, `wording.py` | The account of one recording, and every attack sentence |
| `ids/live.py` | Rolling feeds, replay and lab attacks |
| `scanner/scope.py`, `ports.py`, `web.py`, `zap.py`, `imports.py` | What may be checked, the checks, and reading other tools' reports |
| `scanner/assessment.py` | Doors, risk, fixes and simulation |
| `*/answers.py`, `*/report.py`, `*/routes.py` | What the assistant may say about a record, its PDF, and its HTTP routes |
| `chat/library.py`, `chat/encoder.py` | Search by CVE number, by words and by meaning |
| `chat/assistant.py` | Follow-ups, grounding, and optional Gemini |
| `knowledge.py` | Building and reading the archive of guidance and known flaws |
| `store.py`, `service.py`, `pdf.py`, `wording.py`, `api.py` | Records on disk, jobs, shared PDF parts and words, start-up |

| Elsewhere | Owns |
| --- | --- |
| `backend/training/` | Traffic simulator, training, evaluation, and converting the search model |
| `lab/`, `sensor/` | Practice lab and packet sensor |
| `frontend/app/scanner`, `frontend/app/ids` | One folder of pages per tool, with matching folders in `components/` |
| `archive/` | The original prototype and the December 2026 rework, for reference |

## Boundaries

- Only the web container is published, on `127.0.0.1`. The web server passes on only requests for its own name, and changes only from its own pages.
- Machines on the lab network, and ZAP, can reach the API only to deliver packets, which needs the sensor key.
- Checks refuse Parallax's own containers, except the decoy. The scanner has no raw-socket privilege.
- The lab network is `internal`. The runner's target is fixed in code.
- The sensor sends addresses, ports, flags, sizes and times, never contents.
- The assistant sends nothing out unless a key is set and the person switches Gemini on. Answers are shown as text: no HTML, and links in them are not live.
