# Architecture

```mermaid
flowchart LR
  subgraph browser[Browser]
    ui[Next.js interface]
  end
  ui -->|same origin /api| web[Next.js server]
  web --> api[FastAPI]
  api --> db[(SQLite)]
  api --> kb[(Vulnerability and OWASP archive)]
  api -->|confirmed targets| scan[Nmap and web check]
  api -. optional .-> zap[OWASP ZAP]
  api -. optional .-> gem[Gemini]
  subgraph lab[Isolated lab network, no route out]
    runner[Drill runner] --> target[Decoy target]
    sensor[Sensor] --- target
  end
  sensor -->|packet headers| api
  api -->|start drill| runner
```

## One pipeline

Uploads, replays and live traffic all go through the same code, so a live detection and an uploaded one mean the same thing.

```
packets ─▶ 10-second behaviour windows ─▶ detector ─▶ explanation ─▶ detections ─┐
                                                                                 ├─▶ story ─▶ risk ─▶ fixes ─▶ report
scans ───▶ services ─▶ known vulnerabilities and web weaknesses ─────────────────┘
```

**Why windows, not flows.** A port scan is hundreds of connections that each look harmless. Judging one flow at a time misses it. Parallax describes how one machine behaved toward another over ten seconds.

## Modules

| Path | Owns |
| --- | --- |
| `backend/parallax/packets.py` | Reading PCAP, PCAPNG and raw frames into header-only records |
| `backend/parallax/behaviour.py` | Windows and the features that describe them |
| `backend/parallax/detector.py` | Model loading, scoring, contributions, counterfactuals |
| `backend/parallax/detections.py` | Joining windows into detections and wording them |
| `backend/parallax/exposure/` | Nmap, web check, ZAP and report import |
| `backend/parallax/knowledge.py` | Vulnerability lookup and text search |
| `backend/parallax/story.py` | Doors, attack paths, risk, fixes and simulation |
| `backend/parallax/ask.py` | Question routing, grounding and optional Gemini |
| `backend/parallax/live.py` | Rolling feeds, replay and drills |
| `backend/parallax/report.py` | PDF |
| `backend/parallax/store.py`, `api.py` | Persistence, jobs and HTTP |
| `backend/training/` | Traffic simulator, training and evaluation |
| `lab/`, `sensor/` | Practice lab and packet sensor |
| `frontend/` | Interface |
| `archive/` | The original prototype and the December 2026 rework, kept for reference |

## Boundaries

- Only the web container is published, on `127.0.0.1`. The web server passes on only requests for its own name, and changes only from its own pages.
- Machines on the lab network, and ZAP, can reach the API only to deliver packets, which needs the sensor key.
- Scans refuse Parallax's own containers, except the decoy.
- The scanner runs as an ordinary user with no raw-socket privilege.
- The lab network is `internal`. The runner's target is fixed in code.
- The sensor sends addresses, ports, flags, sizes and times. It never sends payloads.
