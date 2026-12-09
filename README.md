# KnowBase AI

A full-stack, multi-user **Retrieval-Augmented Generation (RAG)** application where users register, upload private PDF/DOCX/TXT documents, and ask natural-language questions answered strictly from their own documents with verifiable source citations.

---

## Architecture

```mermaid
flowchart LR
    U[User Browser] -->|Next.js App Router| FE[Frontend - Vercel]
    FE -->|REST + Bearer JWT| BE[FastAPI Backend - Render]
    BE -->|SQL + pgvector| DB[(Neon PostgreSQL)]
    BE -->|S3-compatible| ST[(Private Storage: Local / Supabase S3)]
    BE -->|Embeddings & Answers| AI[Google Gemini API]
```

---

## Implemented Features
- **Authentication:** Email/password registration and login with **Argon2id** password hashing and signed **Bearer JWTs**.
- **Private Document Vault:** Upload `.pdf`, `.docx`, and `.txt` files (10 MB limit) with extension, size, and magic-byte/UTF-8 validation.
- **Asynchronous Ingestion:** FastAPI `BackgroundTasks` pipeline (`pending` → `processing` → `completed` / `failed`) with 3-second frontend status polling.
- **Text Extraction & Chunking:**
  - **PDF (`pymupdf`):** Extracts text page-by-page preserving exact page numbers; rejects scanned/image-only PDFs.
  - **DOCX (`python-docx` + pure-Python OOXML fallback):** Extracts headings, paragraphs, and tables with logical section/paragraph labels (no fabricated page numbers).
  - **TXT:** Safe UTF-8 decoding.
  - **Chunker:** Overlapping character-based chunks (`1800` chars, `300` overlap) snapping to word/sentence boundaries.
- **Vector Search & Grounded Q&A:**
  - `gemini-embedding-001` (`768` dimensions, `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`) stored in `pgvector` with an HNSW cosine index.
  - Strictly user-scoped retrieval (`WHERE user_id = current_user.id`).
  - `gemini-3.5-flash-lite` answer generation with prompt-injection defense (excerpts marked as untrusted reference material) and backend-constructed citations (`filename`, `location_label`, `snippet`).
- **Persistent Chat & Dashboard:** Multi-turn conversations with auto-generated titles, deduplicated source badges, real-time dashboard stats, and Midnight Indigo Light/Dark mode.

---

## Technology Stack
- **Frontend:** Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4
- **Backend:** Python, FastAPI, SQLAlchemy 2.0, Pydantic, Alembic, `google-genai`, `pymupdf`, `python-docx`, `boto3`, `argon2-cffi`, `pyjwt`
- **Database:** Neon PostgreSQL + `pgvector`
- **Storage:** Local private filesystem (dev) or Supabase Storage / S3-compatible private bucket (prod)

---

## Folder Structure

```text
KnowBase AI/
├── backend/
│   ├── alembic/               # Database migrations (0001–0005)
│   ├── app/
│   │   ├── api/v1/            # auth, documents, conversations, dashboard
│   │   ├── core/              # config, database, security
│   │   ├── db/                # SQLAlchemy models & session
│   │   ├── schemas/           # Pydantic request/response schemas
│   │   ├── services/          # storage, extractor, chunker, embeddings, ingestion, rag
│   │   └── main.py            # FastAPI entrypoint & CORS
│   ├── tests/                 # Pytest suite
│   ├── .env.example
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── app/               # /, /login, /register, /home, /dashboard, /documents, /chat
    │   ├── components/        # AppShell, Logo, ThemeProvider, DocumentUpload/List, ui/*
    │   └── lib/               # api.ts, auth.ts
    └── .env.example
```

---

## Local Setup (Windows PowerShell)

### 1. Backend
```powershell
cd "c:\Users\ADMIN\Desktop\KnowBase AI\backend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```
Edit `backend/.env` with your values (never commit `.env`):
```env
APP_NAME=KnowBase AI
ENVIRONMENT=development
FRONTEND_URL=http://localhost:3000
DATABASE_URL=postgresql+psycopg://<user>:<password>@<neon-host>/<db>?sslmode=require
JWT_SECRET_KEY=<generate-with-secrets.token_hex(32)>
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60
STORAGE_BACKEND=local
LOCAL_STORAGE_DIR=.local_storage
GEMINI_API_KEY=<your-gemini-api-key>
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIMENSIONS=768
GENERATION_MODEL=gemini-3.5-flash-lite
```

Run database migrations and start the API:
```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
- Health check: `http://127.0.0.1:8000/health`
- Interactive API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend
```powershell
cd "c:\Users\ADMIN\Desktop\KnowBase AI\frontend"
npm.cmd install
Copy-Item .env.example .env.local
npm.cmd run dev
```
Open `http://localhost:3000`.

---

## Testing
- **Backend (`backend/`):**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend (`frontend/`):**
  ```powershell
  npm.cmd run lint
  npm.cmd run build
  ```

---

## How the RAG Pipeline Works (Beginner-Friendly)
1. **Upload & Extract:** When you upload a file, the backend saves it privately and extracts raw text along with where it came from (PDF page number or DOCX section).
2. **Chunk & Embed:** Long text is split into overlapping ~1,800-character chunks so no sentence is cut in half. Each chunk is converted into a 768-number vector using `gemini-embedding-001` and saved in Neon PostgreSQL.
3. **Search & Answer:** When you ask a question, your question is converted into a 768-number vector and compared against **only your** stored chunks using cosine distance. The top matching chunks are sent to `gemini-3.5-flash-lite` with strict instructions to answer only from those excerpts, and the backend attaches citations from the database metadata.

---

## Interview Talking Points
- **Architecture:** Decoupled Next.js UI + FastAPI backend keeps Python document/AI libraries and all secrets server-side, while Neon + `pgvector` avoids operating a separate vector database.
- **Database Design & Tenant Isolation:** `user_id` is indexed directly on `documents`, `document_chunks`, and `conversations` so vector similarity queries filter by `user_id` before ranking.
- **Embeddings & Vector Search:** `gemini-embedding-001` with Matryoshka Representation Learning (`768` dims) balances retrieval quality, storage efficiency, and fast HNSW (`vector_cosine_ops`) indexing.
- **Grounding & Citations:** Retrieved text is treated as untrusted reference material in the system prompt, and citations are constructed deterministically by the backend from chunk metadata—never generated by the LLM.

---

## Known Limitations & Prioritized Next Improvements
1. **Durable Job Queue (High):** Replace FastAPI `BackgroundTasks` with a persistent worker queue (e.g., ARQ/Celery + Redis) so in-flight ingestion survives server restarts.
2. **HTTP Rate Limiting (High):** Add per-user rate limiting on `/auth/*`, `/upload`, and `/ask`.
3. **Scanned PDF OCR (Medium):** Add optional OCR or Gemini multimodal extraction for image-only PDFs.
4. **Streaming Responses (Medium):** Stream Gemini answers over Server-Sent Events (SSE) for faster perceived latency.
