# Import saved security analysis

Open **Findings** and upload a report of up to 8 MiB.

| Format | Output |
| --- | --- |
| Nmap XML | Open service inventory with host, port, protocol, and reported service or product |
| OWASP ZAP traditional JSON or XML | Deduplicated alerts with severity, location, remediation and review state |
| Earlier IDS XAI combined JSON | Nmap and ZAP portions of the old combined result |
| SARIF 2.1.0 | Static analysis findings, locations and review state |

The imported summary can be downloaded as JSON. Nmap open services are inventory observations. ZAP request and response bodies and URL credentials, query strings and fragments are excluded.

The earlier implementation remains in `backend/app/nmap_scanner.py`, `backend/app/zap_client.py`, `backend/app/main.py` and `frontend/legacy/security-page.tsx`. The old view kept results in page state and offered PDF downloads. Those PDFs remain readable as documents. Use XML or JSON to populate the new workspace.

[Nmap XML reference](https://nmap.org/book/output-formats-xml-output.html), [ZAP report generation](https://www.zaproxy.org/docs/desktop/addons/report-generation/), [SARIF 2.1.0 standard](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html).
