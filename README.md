# IDS XAI Suite

Final-year project: an **intrusion detection** and **web security** platform with explainable AI (XAI) and NLP.

Upload network captures, run reconnaissance and OWASP-style audits, then get structured reports, attack-path graphs, and chatbot answers grounded in security knowledge.

## Features

- **IDS pipeline** — upload a `.pcap`, extract flows with CICFlowMeter, classify traffic with a remote DNN, and inspect SHAP-style feature explanations plus Gemini SOC analysis
- **Security scanning** — Nmap, OWASP ZAP, and a Selenium crawler with combined scans, risk scoring, PDF reports, and kill-chain / attack-graph output
- **Security AI chatbot** — RAG over OWASP topics (Pinecone + embeddings + Gemini)
- **Web UI** — Next.js dashboard (`/ids`, `/security`) with a chat sidebar

## Architecture

| Layer | Stack |
| --- | --- |
| Frontend | Next.js, React, Tailwind CSS |
| Backend | FastAPI (Python 3.10), uvicorn on port `9000` |
| Flow features | CICFlowMeter (Java) |
| IDS model | Deployed predict/explain API |
| LLM / reports | Google Gemini |
| Vectors | Pinecone |
| Optional Docker | Backend + ZAP (`backend/docker-compose.yml`) |

## Project layout

```
frontend/          Next.js app
backend/           FastAPI API, chatbot, scanners, reports
cicflowmeter/      Flow-meter JAR and runtime
```

## Prerequisites

- Node.js 18+ (pnpm or npm)
- Python 3.10
- Java (CICFlowMeter)
- Nmap
- OWASP ZAP (daemon on port `8090` for local scans)
- API keys: `GEMINI_API_KEY`, and for the chatbot `PINECONE_API_KEY` / `PINECONE_ENVIRONMENT`

Copy keys into `backend/.env` (that file is gitignored).

## Run locally

**Backend**

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --port 9000 --reload
```

**ZAP (example)** — start a daemon on `8090` so the backend can reach the API.

**Frontend**

```bash
cd frontend
pnpm install   # or npm install
pnpm dev       # or npm run dev
```

Open the UI (typically `http://localhost:3000`). The API health check is `GET http://localhost:9000/`.

**Docker (backend + ZAP)**

```bash
cd backend
docker compose up
```

## Responsible use

Scan and capture traffic only on systems you own or have explicit permission to test. This repo is for academic and authorized security work, not unauthorized access.

## License

Academic / FYP use. Third-party tools (CICFlowMeter, ZAP, Nmap) keep their own licenses.
