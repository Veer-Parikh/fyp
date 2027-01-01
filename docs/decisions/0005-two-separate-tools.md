# 5. Two separate tools

**1 January 2027 · Accepted · Replaces [decision 1](0001-one-investigation.md)**

**Problem** Version 1 joined scans and traffic into one investigation with one picture and one score. The owner tried it and saw no value in having them together.

**Decision** The vulnerability scanner and intrusion detection are separate tools in one app. Each has its own pages, records, answers, report and colour. Neither imports the other, and a test enforces that. Risk in the scanner now comes from the weak points alone. The start page shows both side by side and combines nothing.

**Why not the alternatives** Two apps would mean two installs, two practice labs and two copies of the assistant. A switch to turn the joining on and off would keep all of its complexity for something nobody asked for.

**Consequences** Parallax no longer says that an attack is arriving at a weak service. A person who wants that compares the two reports. Old investigations are split on first start: each recording becomes a recording, and the checks become one system per address. The joined version is in the git history at `d407e12`.
