# Evaluation

How well the detector works, how that was measured, and where it fails. The same results are on the Detector page.

## Method

1. Attacks are **simulated** as packet records. Ordinary training traffic is simulated too, plus the first 40% of one public recording of normal traffic.
2. The detector is scored on **real** recordings: public captures, and real tools recorded on the sealed lab network.
3. In a **blind round**, the model file is frozen and its fingerprint noted before the recordings are scored. The tools are ones it has not met. The result is published either way.
4. After a miss, the simulator is improved. That round is then design evidence, and only a new round with new tools counts.

## Blind rounds

| Round | Model | Caught | Caught tools | Missed tools |
| --- | --- | --- | --- | --- |
| 1 | `b8b0e6e6` | 3 of 5 | Masscan, 10,000 ports; Nmap FIN scan, 500 ports; Siege, 15 visitors at full speed | Ncrack guessing FTP passwords; Hydra, one guess a second |
| 2 | `f05df3ac` | 3 of 5 | hping3 scan, 2,000 ports; Netcat scan, 1,500 ports; Nmap guessing FTP passwords | Medusa guessing FTP passwords; wrk, 20 visitors at full speed |
| 3 | `c4a7ab0b` | 5 of 5 | Patator guessing FTP passwords; Home-made password script; Home-made port scan script; httperf, 200 connections a second; h2load, 9,000 requests | None |

Five tools a round is a small sample. Read 5 of 5 as encouraging, not as 100%.

**What the misses taught.** The simulator assumed each password guess or web request opened a new connection, and had a speed limit that real tools exceed. Speed and connection reuse are now drawn independently for every attack that repeats an action. Nothing was tuned to a tool's name.

## Every attack recording, with the final model

"Samples" are ten-second windows. "Design" recordings shaped the detector, so they show it did not regress. They are not blind.

| Recording | Attack | Set | Samples caught | What was learned |
| --- | --- | --- | --- | --- |
| CIC-DDoS-2019-SynFlood | SYN flood | Design | 1 of 1 | First called a port scan, because it sprays 8,450 ports. Repeated, scattered floods were added to the simulator. |
| CIC-DDoS-2019-DNS | UDP flood | Design | 1 of 1 |  |
| CIC-DDoS-2019-WebDDoS | Web flood | Design | 0 of 83 | Missed. At about one connection a second it looks like a person browsing. Known limit. |
| Nmap connect scan, 1,000 ports | Port scan | Design | 1 of 1 |  |
| Nmap SYN scan, 20,000 ports | Port scan | Design | 1 of 1 | Unclear in one version, because 20,000 ports in a second resembles a flood. Faster scans were added to the simulator. |
| Nmap slow scan, 2.5 ports a second | Port scan | Design | 4 of 4 |  |
| Nmap UDP scan, 60 ports | Port scan | Design | 1 of 1 | First called a UDP flood. Slow, mostly unanswered UDP scans were added to the simulator. |
| Nmap version scan, 200 ports | Port scan | Design | 1 of 1 |  |
| Hydra guessing FTP passwords | Password guessing | Design | 3 of 3 | First missed, because Hydra sends many passwords over one connection. A sign-in estimate was added. |
| ApacheBench, 4,000 requests | Web flood | Design | 1 of 1 | Unclear in one version, because the simulator stopped at 900 requests a second. The range was widened. |
| Masscan, 10,000 ports | Port scan | Round 1 | 2 of 2 |  |
| Nmap FIN scan, 500 ports | Port scan | Round 1 | 1 of 1 |  |
| Ncrack guessing FTP passwords | Password guessing | Round 1 | 1 of 1 | Missed in the first blind round. It made 93 guesses a second over one connection and the simulator stopped at 40. The range was widened. |
| Hydra, one guess a second | Password guessing | Round 1 | 0 of 4 | Missed in the first blind round. Without reading the contents, this looks like a mail program. Known limit. |
| Siege, 15 visitors at full speed | Web flood | Round 1 | 1 of 1 |  |
| hping3 scan, 2,000 ports | Port scan | Round 2 | 1 of 1 |  |
| Netcat scan, 1,500 ports | Port scan | Round 2 | 1 of 1 |  |
| Medusa guessing FTP passwords | Password guessing | Round 2 | 1 of 1 | Unclear in the second blind round. Speed and connection reuse are now simulated independently for every sign-in and web attack. |
| Nmap guessing FTP passwords | Password guessing | Round 2 | 1 of 1 |  |
| wrk, 20 visitors at full speed | Web flood | Round 2 | 1 of 1 | Missed in the second blind round. It sent 11,000 requests a second over 20 connections, and no simulated flood reused connections. |
| Patator guessing FTP passwords | Password guessing | Round 3 | 1 of 1 |  |
| Home-made password script | Password guessing | Round 3 | 1 of 1 |  |
| Home-made port scan script | Port scan | Round 3 | 1 of 1 |  |
| httperf, 200 connections a second | Web flood | Round 3 | 1 of 1 |  |
| h2load, 9,000 requests | Web flood | Round 3 | 1 of 1 |  |

## Ordinary traffic

| Recording | Samples | False alarms |
| --- | --- | --- |
| CIC-DDoS-2019-Benign (last 60%) | 355 | 0 |
| tcp | 93 | 0 |
| new | 91 | 0 |
| ftp | 1 | 0 |
| capture_flood | 21 | 0 |
| Practice lab visitors | 11 | 0 |
| **Total** | **572** | **0** |

None in 572 is a good sign, not a guarantee. Most of these samples come from one recording, so they are not independent, and another network can differ, especially one with backup jobs or monitoring tools.

## Are the reasons real?

Resetting the three strongest reasons to ordinary values lowers confidence by 98 points on average. Resetting three others at random lowers it by 21. Measured on 200 attacks.

## Simulated traffic held back from training

| Kind | Recognised |
| --- | --- |
| Ordinary | 99.9% |
| Port scan | 99.3% |
| Password guessing | 99.2% |
| SYN flood | 100.0% |
| UDP flood | 100.0% |
| Web flood | 100.0% |

These are high because they come from the same simulator. They are not evidence of real performance.

## Known limits

- **Slow attacks are missed.** One public web attack at about one connection a second was missed in all 83 samples, and Hydra at about one guess a second in all 4. Without contents, they look like a person or a mail program.
- **Contents are never read,** so a harmful request that looks like a normal one is not seen.
- Only five kinds of attack have names. Anything else may show as unclear or ordinary.
- SYN and UDP floods were each checked on one public recording, and the SYN one shaped the design.

## Run it again

```bash
docker build --target dev -t parallax-dev backend
docker run --rm -v "$PWD/backend:/srv/parallax" -v "$PWD/samples:/samples:ro" -w /srv/parallax -e PYTHONPATH=/srv/parallax parallax-dev python -m training.train
docker run --rm -v "$PWD/backend:/srv/parallax" -v "$PWD/samples:/samples:ro" -w /srv/parallax -e PYTHONPATH=/srv/parallax parallax-dev python -m training.evaluate
```

The public captures are not in the repository. `samples/lab/` holds our own recordings, `labels.json` says what each contains, and `blind-rounds.json` keeps the original blind results.
