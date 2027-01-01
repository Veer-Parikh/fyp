# 1. One investigation, two angles

**1 January 2027 · Replaced by [decision 5](0005-two-separate-tools.md)**

**Problem** The prototype had an intrusion page, a scanning page and a chatbot that did not know about each other. The December rework tidied each one but kept them apart.

**Decision** An investigation holds recordings, scans, questions and the report for one system. Both angles meet at a *door* (a port). Risk is pressure on the door times the severity of the weakness behind it. Fixes are chosen one at a time by risk removed for the effort.

**Why not the alternatives** A combined dashboard would still leave the joining to the reader. A learned risk score could not be explained or checked by hand.

**Consequences** Some findings exist only when both angles are present, such as a sign-in service that never slowed down password guessing. The risk number ranks work. It does not predict an outcome, and the product says so. Two doors are not ports: source code (0) and the system as a whole (-1, used for floods).
