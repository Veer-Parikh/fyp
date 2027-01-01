# Evaluate capture scoring and knowledge retrieval

From `backend/`, use the same Python 3.12 version as the Docker backend.

```bash
python -m app.evaluate knowledge tests/fixtures/knowledge-eval.json
python -m app.evaluate ranking tests/fixtures/knowledge-ranking-eval.json
python -m app.evaluate ids /path/to/approved-captures/labels.json
```

The knowledge evaluation reports exact citation-ID accuracy and false coverage on unsupported questions. The in-repository suite checks expected behavior. Broader generalization requires questions that were written independently of the curated search aliases.

The ranking comparison runs the original keyword scorer and the current ranker against the same ten-source manifest. It checks exact source sets, citation recall and precision, and false coverage. Compound cases can require multiple citations.

The IDS manifest is an array of objects with `file` relative to the manifest, `sha256` for the bytes and Boolean `review` from an independent label. Each capture is counted once. The evaluator rejects duplicate digests and files above the upload limit. A capture with zero decoded TCP packets increments `unsupported`. Precision, recall and false-positive rate are `null` when the required denominator is zero.

Keep evaluation captures away from the training and threshold-tuning set and group splits by original capture or collection interval. Use the same input feature definitions for training, evaluation and serving. The current engine emits `ethernet-ipv4-ipv6-tcp/v2` and rules-based scoring `syn-ratio/v1`. It supports classic Ethernet PCAP with IPv4/TCP or IPv6/TCP, optional VLAN tags, and bounded parsing of common IPv6 extension headers. Fragmented traffic, PCAPNG and other link types are outside this format.

## Existing data

The local `Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv` has SHA-256 `ca1824c51bfbb7b3c72290a11be04366ba8815878c6a1cc5c44cb1cee269e99b`. Its filename and columns are consistent with a CIC-IDS2017 export. The checked-in workspace has no download receipt or canonical checksum. Separate aggregate SYN and ACK counts cannot reconstruct the jointly observed SYN-only count used by this engine. Evaluate compatible packet captures and preserve the data citation. [Canadian Institute for Cybersecurity dataset](https://www.unb.ca/cic/datasets/ids-2017.html), [dataset terms](https://www.unb.ca/cic/datasets/).
