# Parallax

Two security tools and an assistant, in one app on your own computer.

- **Vulnerability scanner** checks a system for open doors and known flaws, and tells you what to fix first.
- **Intrusion detection** reads network traffic, names the attacks in it, and explains how it can tell.
- **Assistant** answers security questions from a library of guidance and 151,849 known flaws, and shows its sources.

The two tools are separate. Each has its own pages, records and reports.

## Start it

You need Docker. From this folder:

```bash
docker compose up -d --build --wait
```

Open [http://127.0.0.1:3300](http://127.0.0.1:3300). A checked system and a recorded attack are ready to explore. To see a live attack, open **Intrusion detection**, then **Live**, and choose **Run the whole attack**. It runs against a decoy on a sealed network inside Docker.

## What you can do

| Vulnerability scanner | |
| --- | --- |
| Overview | Which doors are open, what is weak behind each, and what could come of it |
| Findings | Every weak point with its evidence. Check again to see what changed |
| Fixes | The order that lowers the risk most for the least effort. Tick one to see what it would change |
| Report | A PDF for someone who was not there |

It can check a system you own, or read Nmap XML, ZAP JSON and SARIF reports.

| Intrusion detection | |
| --- | --- |
| What happened | Who did what, where it landed, why it was flagged and what to do |
| Traffic | Who talked to whom. Replay a recording as if it were live |
| Live | The practice lab, this computer or a replay, judged every second |
| Detector | How good it is, including what it misses. Change a value and watch its verdict |
| Report | A PDF for someone who was not there |

It reads PCAP and PCAPNG recordings. Only packet headers are kept.

**The assistant** opens beside any page. It can read the system or recording you have open, and you can leave that out. It works without the internet. With a Gemini key you can switch on written answers; it then says what is sent to Google.

## How good is the detector?

It learned from simulated attacks, then faced recordings of real tools it had never met. In three blind rounds it caught 3 of 5, 3 of 5, then 5 of 5. It raised no false alarms in 572 samples of real ordinary traffic. It still misses very slow attacks. [Method, every result and the limits](docs/guides/evaluation.md).

## Project map

| Path | Contents |
| --- | --- |
| [`frontend/`](frontend/) | The interface (Next.js) |
| [`backend/`](backend/) | Scanner, intrusion detection and assistant (Python) |
| [`lab/`](lab/), [`sensor/`](sensor/) | The practice lab and the packet sensor |
| [`samples/`](samples/) | Recordings used for testing |
| [`docs/`](docs/README.md) | Requirements, architecture, guides, decisions and results |
| [`archive/`](archive/) | The original prototype and the December 2026 rework, kept for reference |

Only check systems you own or have permission to check.
