# Parallax — Business requirements

**Version 1.0 · 1 January 2027** · Replaces the IDS XAI Suite scope. [Architecture](../architecture.md) · [Build plan](../plans/2027-01-01-parallax.md)

## 1. The idea

Security tools answer one of two questions. Scanners say what is **exposed**. Intrusion detection says what is **being attacked**. Someone then has to hold both answers in their head to decide what matters.

Parallax looks at the same system from both angles and puts the two views in one picture. Where they line up (an attack arriving at a door that is open and weak) is what to fix first. It explains every conclusion in plain sentences and lets you test a fix before you make it.

The name is the method. Parallax is how two viewpoints give depth.

## 2. The problem

| Today | What it costs |
| --- | --- |
| A scan lists dozens of findings with equal weight. | The one that is under attack is buried. |
| An intrusion alert gives a label and a score. | Nobody can check why, so it is ignored or blindly trusted. |
| A chatbot knows security in general. | It knows nothing about the incident on screen. |
| The first version of this project had all three as separate pages. | The user did the joining by hand. |

## 3. Who it is for

| Person | Job to be done |
| --- | --- |
| **Analyst** (primary) | "Something hit our server. Tell me what it was, whether it could work, and what to do." |
| **System owner** | "Give me the shortest list of changes that actually lowers the risk." |
| **Examiner or learner** | "Show me how the decision was made, and let me try to break it." |

The first release is built to be demonstrated and judged: it runs offline on one machine, with a guided example and a safe practice lab.

## 4. What makes it different

1. **One picture, two views.** A slider separates and merges "exposed" and "under attack". Matched doors fuse.
2. **Explanations you can push on.** Each detection shows exact feature contributions, a plain sentence, and *what would have had to be different* for it to look normal. A what-if panel re-runs the detector live.
3. **Fixes tested before they are made.** Switch a fix on and watch attack paths break and the risk fall. The order is computed, not guessed.
4. **Trained on simulation, judged on reality.** The detector never sees the real attack captures used to score it. Misses are published in the product.
5. **No invented answers.** Each number traces to evidence. A failed step says it failed.

## 5. Scope

### Must have

| ID | Requirement | Accepted when |
| --- | --- | --- |
| R1 | Everything belongs to an **investigation** of one system | Captures, scans, detections, fixes, questions and the report open from one place |
| R2 | Analyse an uploaded capture (PCAP or PCAPNG; IPv4 and IPv6; TCP, UDP and ICMP) | Every sample capture in `samples/captures` is read without rejection |
| R3 | Name the attack: port scan, password guessing, SYN flood, UDP flood, web flood, or normal | Scored on real captures that were not used in training |
| R4 | Explain each detection: contributions, plain sentence, counterfactual | Contributions add up exactly to the model's score |
| R5 | Say "unclear" when confidence is low or traffic is unlike the training data | Shown as its own state, never as an attack or as normal |
| R6 | Find exposure: port and version scan, and a web check | Runs only after the person confirms they may test the target |
| R7 | Match services to known vulnerabilities from the local archive | Only exact version matches count toward risk |
| R8 | Join both views into attack paths and one risk score | Every path and the score can be opened to show the arithmetic |
| R9 | Recommend fixes in order and simulate them | Toggling a fix updates paths and score |
| R10 | Live view with detection on a rolling window | Detects a lab drill while it is happening |
| R11 | Practice lab with safe, bounded drills | The attacker container cannot reach anything but the lab target |
| R12 | Ask questions about this investigation, with sources | Works with no cloud key. Every claim carries a source link |
| R13 | Export a professional PDF report | Contains evidence references, method and limits |
| R14 | Publish detector quality inside the product | Shows results on real data, including failures |

### Should have

- OWASP ZAP as an optional deeper web scan
- Import of saved Nmap XML, ZAP JSON and SARIF reports
- Gemini for free-form answers when a key is supplied
- Live capture from the user's own network adapter through a host sensor

### Not in this release

- User accounts, teams and multi-host deployment. The app listens on this machine only.
- Blocking traffic or changing systems. Parallax recommends; people act.
- Exploiting weaknesses. Scans identify versions and settings.
- Reading packet contents. Only headers and sizes are used or stored.

## 6. How we will know it worked

| Measure | Target |
| --- | --- |
| Time from opening the app to understanding the demo attack | Under 2 minutes, without help |
| Port scans, SYN floods and UDP floods detected on unseen real captures | Every capture flagged with the right name |
| False alarms on unseen normal traffic | Under 2% of windows |
| Explanations are faithful | Neutralising the top 3 reasons lowers confidence far more than 3 random ones |
| Runs offline | Full demo with networking disabled, apart from the lab's own network |

Measured results are in [evaluation](../guides/evaluation.md).

## 7. Rules

- **Permission.** Scans refuse public addresses unless the operator enables them, and always need confirmation.
- **Privacy.** Payloads are never stored. Nothing leaves the machine unless a Gemini key is set, and then only evidence summaries do.
- **Honesty.** Sample, lab and real data are labelled as such wherever they appear.

## 8. Risks

| Risk | Response |
| --- | --- |
| Slow web attacks look like browsing | Report the miss rate; show "unclear" rather than guessing |
| Simulated training data differs from real traffic | All headline scores come from real captures |
| The vulnerability archive ends in 2025 and covers 2020 onward | Say so wherever matches are shown |
| A version match does not prove a system is exploitable | Call it a known vulnerability in that version, never a confirmed breach |
