# 3. A sealed practice lab

**1 January 2027 · Accepted**

**Problem** Seeing a detection live needs an attack, and attacks must never reach anything real.

**Decision** Compose starts a decoy, a visitor that makes ordinary traffic, a runner with four bounded drills and a sensor. They share an `internal` network with no route out. The runner's target and limits are constants in its code, and it accepts only a drill name. The decoy announces old software versions but runs none of them.

**Consequences** The lab uses 10.77.0.0/24. There is no SYN or UDP flood drill. Those exist only as simulated packet records for training, and as public recordings for testing.
