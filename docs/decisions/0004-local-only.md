# 4. This computer only, no accounts

**1 January 2027 · Accepted**

**Problem** The prototype let any website on the internet ask the local server to scan things.

**Decision** Publish one port, on 127.0.0.1. The web server passes requests on only when the host name is its own and, for changes, when they come from its own pages. Scans need confirmation and refuse public, loopback and reserved addresses. Packet contents are never stored.

**Consequences** Anyone using this computer can open Parallax. Sharing it needs a proxy with a sign-in. Accounts are out of scope for version 1.
