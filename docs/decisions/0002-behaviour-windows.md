# 2. Judge behaviour over ten seconds

**1 January 2027 · Accepted**

**Problem** The original model judged one connection at a time and depended on a hosted service that no longer answers. A port scan is hundreds of connections that each look harmless.

**Decision** Describe what one machine did to another over ten seconds with 16 measurements that do not need packet contents. Train LightGBM on simulated attacks and ordinary traffic. Score it only on real recordings. Use the model's exact contributions for reasons, and search for the smallest single change that flips a verdict. Below 60% confidence, say "unclear".

**Why not the alternatives** Public flow datasets are large, their labels are tied to one network, and models trained on them often learn that network. A deep model would need approximated explanations.

**Consequences** Speed and connection reuse must be simulated independently, because real tools mix them in every combination. That was learned from two blind rounds. Attacks slower than about one action a second look like a person and are missed.
