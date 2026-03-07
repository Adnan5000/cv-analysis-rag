# CV Analysis RAG

RAG (Retrieval-Augmented Generation) over a CV PDF: chunk and embed the document with Chroma + Hugging Face embeddings, then answer questions using a local T5 model.

---

## Prerequisites

- **Python 3.10+** (3.11 or 3.12 recommended)
- **Node.js 18+** and **npm** (for the frontend)
- A few GB free RAM (for embeddings and optional T5 model)

---

## Start the backend and frontend

Use two terminals: one for the backend, one for the frontend.

### 1. Backend (Terminal 1)

From the **project root** (`cv-analysis-rag/`):

```bash
# Create and activate a virtual environment (first time only)
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install Python dependencies (first time only)
pip install -r requirements.txt
```

If `pip install` fails with an SSL certificate error, use:

```bash
pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -r requirements.txt
```

Start the API server:

```bash
# From project root, with .venv activated
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

You should see:

- `Uvicorn running on http://127.0.0.1:8000`
- `Application startup complete.`

Leave this terminal open. The backend serves:

- **Port:** `8000`
- **Root:** [http://localhost:8000](http://localhost:8000) — API info
- **Health:** [http://localhost:8000/health](http://localhost:8000/health) — should return `{"status":"ok"}`
- **Docs:** [http://localhost:8000/docs](http://localhost:8000/docs) — interactive API docs

### 2. Frontend (Terminal 2)

Open a **second terminal**, then:

```bash
# Go to the frontend folder
cd frontend

# Install Node dependencies (first time only)
npm install

# Start the dev server
npm run dev
```

You should see something like:

- `VITE ready`
- `Local: http://localhost:3000/`

Leave this terminal open. The frontend runs on **port 3000** and proxies `/api` requests to the backend on port 8000.

### 3. Use the app

1. Open **[http://localhost:3000](http://localhost:3000)** in your browser.
2. Upload a CV (PDF).
3. After “CV indexed”, type a question (e.g. “What are my skills?”) and click **Ask**.

**Summary**

| Component | Port | URL |
|-----------|------|-----|
| Backend (API) | 8000 | http://localhost:8000 |
| Frontend (UI) | 3000 | http://localhost:3000 |

Both must be running. If the frontend shows errors when uploading or asking questions, check that the backend is up (e.g. open http://localhost:8000/health).

---

## Check backend health

- **Browser:** [http://localhost:8000/health](http://localhost:8000/health) → expect `{"status":"ok"}`.
- **Terminal:** `curl http://localhost:8000/health`
- **Script:** `./scripts/check_backend.sh` (from project root)

If the health URL does not load, the backend is not running. Start it from the project root with `.venv` activated: `uvicorn app:app --reload --host 127.0.0.1 --port 8000`.

---

## CLI (no frontend)

Load a CV PDF and ask questions from the command line:

```bash
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Interactive: prompt for questions after loading
python run.py path/to/cv.pdf

# Single question
python run.py path/to/cv.pdf -q "What are my skills?"

# Persist Chroma DB on disk
python run.py path/to/cv.pdf --persist ./chroma_db
```

## HTTP API

- **POST /ingest** — upload a CV PDF (form field: `cv`). Indexes it for RAG.
- **POST /query** — body: `{"question": "What are my skills?"}`. Returns `{"answer": "..."}`.
- **GET /health** — liveness check.

Example:

```bash
curl -X POST -F "cv=@/path/to/cv.pdf" http://localhost:8000/ingest
curl -X POST -H "Content-Type: application/json" -d '{"question":"What are my skills?"}' http://localhost:8000/query
```

## Library

Use the service from Python:

```python
from cv_rag import CVRAGService

svc = CVRAGService("path/to/cv.pdf")
svc.load()
print(svc.query("What are my skills?"))
```

## Dependencies

- **LangChain** — PDF loading, text splitting, Chroma integration  
- **Chroma** — vector store  
- **Hugging Face** — embeddings (`sentence-transformers`), generator (`google/flan-t5-base`)  
- **PyPDF** / **PyMuPDF** — PDF parsing (PyMuPDF used as fallback for some PDFs)  
- **FastAPI** + **uvicorn** — backend API  
- **python-multipart** — required for file upload (ingest)  

First run will download the embedding model; the T5 model is loaded on the first question (lazy).

---

## Troubleshooting

- **Port 8000 already in use:** Stop any other app using 8000, or kill the process (e.g. `lsof -ti :8000 | xargs kill -9` on macOS/Linux), then start the backend again.
- **Port 3000 already in use:** Another app is using 3000. Stop it or change the frontend port in `frontend/vite.config.js` (`server.port`).
- **Backend “Address already in use”:** Another uvicorn or process is bound to 8000. Close that terminal or kill the process, then run `uvicorn app:app --reload --host 127.0.0.1 --port 8000` again.
- **pip SSL error:** Use the trusted-host install: `pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org -r requirements.txt`
