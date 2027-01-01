# Parallax

See what is open on a system and what is attacking it, lined up in one picture.

Scanners tell you what is exposed. Intrusion detection tells you what is being attacked. Parallax looks at the same system from both angles, joins them into one story, explains each conclusion in plain sentences, and shows which fix lowers the risk most before you make it.

## Start it

You need Docker. From this folder:

```bash
docker compose up -d --build --wait
```

Open [http://127.0.0.1:3300](http://127.0.0.1:3300). A recorded attack is ready to explore. To see a live one, open **Live** and choose **Run the whole attack**. It runs against a decoy on a sealed network inside Docker.

## What you can do

| Page | What it is for |
| --- | --- |
| Story | The whole picture: who did what, to which door, what is weak behind it and what could happen. Slide between the two angles. |
| Activity | Add recorded traffic (PCAP or PCAPNG). See each attack, the reasons, and what would have made it look ordinary. |
| Exposure | Check a system you own for open doors, known vulnerabilities and weak website settings. Bring in Nmap, ZAP or SARIF reports. |
| Fixes | The order that removes the most risk for the least effort. Tick a fix to see what it would change. |
| Ask | Questions about this investigation, answered from its evidence and OWASP guidance, with sources. Works offline. |
| Report | A PDF for someone who was not there. |
| Live | Watch traffic from the practice lab, this computer or a replay, judged every second. |
| Detector | How good the detector is, including what it misses. Change a value and watch its verdict. |

## How good is the detector?

It learned from simulated attacks, then faced recordings of real tools it had never met. In three blind rounds it caught 3 of 5, 3 of 5, then 5 of 5. It raised no false alarms in 572 samples of real ordinary traffic. It still misses very slow attacks. [Method, every result and the limits](docs/guides/evaluation.md).

## Project map

| Path | Contents |
| --- | --- |
| [`frontend/`](frontend/) | The interface (Next.js) |
| [`backend/`](backend/) | Packet reading, detector, scanning, story, answers and report (Python) |
| [`lab/`](lab/), [`sensor/`](sensor/) | The practice lab and the packet sensor |
| [`samples/`](samples/) | Recordings used for testing |
| [`docs/`](docs/README.md) | Requirements, architecture, guides, decisions and results |
| [`archive/`](archive/) | The original prototype and the December 2026 rework, kept for reference |

Only check systems you own or have permission to check.
