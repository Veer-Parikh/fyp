# Parallax: business requirements

**Version 2.0 · 1 January 2027** · [Architecture](../architecture.md) · [Decisions](../decisions/README.md)

## 1. The idea

Parallax is two security tools and one assistant, in one app that runs on your own computer.

| Part | The question it answers |
| --- | --- |
| **Vulnerability scanner** | What is weak on this system, and what should be fixed first? |
| **Intrusion detection** | Who is attacking, how can you tell, and what should be done? |
| **Assistant** | What does this mean? It answers from a library of security guidance and known flaws, and can read the record you have open. |

The two tools are separate. Each has its own pages, records, reports and colour. Nothing one finds changes what the other says. Version 1 merged them into one picture. The owner did not find that useful, so version 2 takes them apart.

## 2. The problem

| Today | What it costs |
| --- | --- |
| A scan lists dozens of findings with equal weight. | The one that matters is buried. |
| An intrusion alert gives a label and a score. | Nobody can check why, so it is ignored or blindly trusted. |
| A security chatbot answers from memory. | It can invent a vulnerability, and nobody can tell. |

## 3. Who it is for

| Person | Job to be done |
| --- | --- |
| **System owner** | "Check my server and give me the shortest list of changes that lowers the risk." |
| **Analyst** | "Something hit our network. Tell me what it was and what to do." |
| **Examiner or learner** | "Show me how it decided, let me try to break it, and explain the words." |

It is built to be demonstrated and judged: it runs on one machine, with a recorded example and a safe practice lab.

## 4. What makes it different

1. **Explanations you can push on.** Each detection shows exact contributions, a plain sentence and what would have made it look ordinary. A what-if panel re-runs the detector.
2. **Fixes tested before they are made.** Tick a fix and watch the risk fall. The order is computed, not guessed.
3. **Trained on simulation, judged on reality.** The detector never learns from the real attack recordings used to score it. Misses are published in the product.
4. **An assistant that shows its evidence.** It looks things up on this computer, quotes what it used and says so when it has nothing.

## 5. Scope

### Vulnerability scanner

| ID | Requirement | Accepted when |
| --- | --- | --- |
| S1 | Check a system for open ports, versions and weak website settings | Runs only after the person confirms they may test it |
| S2 | Match services to known vulnerabilities from the local archive | Only exact version matches count toward risk |
| S3 | Show which door leads to which weak point and what could come of it | Every step opens its evidence |
| S4 | Put fixes in order and simulate them | Ticking a fix updates the score |
| S5 | Import Nmap XML, ZAP JSON and SARIF | Imported and own checks are read the same way |
| S6 | Check again and say what changed | New and gone weak points are named |
| S7 | Export a PDF | Contains evidence, method and limits |

### Intrusion detection

| ID | Requirement | Accepted when |
| --- | --- | --- |
| D1 | Read a recording (PCAP or PCAPNG; IPv4 and IPv6; TCP, UDP and ICMP) | Every sample in `samples/captures` is read |
| D2 | Name the attack: port scan, password guessing, SYN flood, UDP flood, web flood, or ordinary | Scored on real recordings not used in training |
| D3 | Explain each detection | Contributions add up exactly to the model's score |
| D4 | Say "unclear" when confidence is low | Shown as its own state |
| D5 | Watch live traffic on a rolling window | Names a lab attack while it happens |
| D6 | Offer a practice lab with bounded attacks | The attacker cannot reach anything but the decoy |
| D7 | Publish detector quality inside the product | Includes the failures |
| D8 | Export a PDF | Contains evidence, method and limits |

### Assistant

| ID | Requirement | Accepted when |
| --- | --- | --- |
| A1 | Answer questions about attacks, weaknesses and defences | Works with no cloud key and no internet |
| A2 | Look up a CVE by its number | An unknown number is reported as unknown, never guessed |
| A3 | Read the open recording or system when asked about it | Each claim opens its evidence; the person can leave the record out |
| A4 | Let Gemini write the answer, if the person switches it on | Off by default; says what is sent; unsupported names are thrown out |
| A5 | Mark anything that does not come from the evidence | Labelled "General knowledge" |

### Not in this release

- Joining the two tools' results into one picture or one score.
- User accounts, teams and multi-host deployment. The app listens on this machine only.
- Blocking traffic or changing systems. Parallax recommends; people act.
- Exploiting weaknesses, and reading packet contents.

## 6. How we will know it worked

| Measure | Target |
| --- | --- |
| Choosing the right tool from the start page | At once, without help |
| Port scans and floods in unseen real recordings | Named correctly |
| False alarms on unseen ordinary traffic | Under 2% of samples |
| Library search on topic-labelled questions | The right topic is among the first five results at least 80% of the time |
| Separation | A test fails if either tool imports the other |

Measured results are in [evaluation](../guides/evaluation.md) and the [version 2 verification](../audits/2027-01-01-two-tools.md).

## 7. Rules

- **Permission.** Checks refuse public addresses unless the operator enables them, and always need confirmation.
- **Privacy.** Packet contents are never stored. Nothing leaves the machine unless a key is set *and* the person switches Gemini on. Then the question, the conversation and short evidence summaries do.
- **Honesty.** A failed step says it failed. Sample and lab data are labelled.

## 8. Risks

| Risk | Response |
| --- | --- |
| Slow attacks look like a person | Report the misses; show "unclear" rather than guessing |
| A version match does not prove a system is exploitable | Call it a known flaw in that version, never a confirmed breach |
| The vulnerability archive stops in 2025 | Say so where it is used |
| Library answers without Gemini can miss the point of an unusual question | Show the sources, and say when nothing fits |
