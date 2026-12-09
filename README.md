# KnowBase AI

**Your documents. Your knowledge. One intelligent workspace.**

KnowBase AI is a full-stack, multi-user **Retrieval-Augmented Generation (RAG)** application that lets users upload private PDF, DOCX, and TXT documents, ask natural-language questions, and receive AI-generated answers grounded strictly in their own uploaded content with verifiable source citations.

![Next.js](https://img.shields.io/badge/Next.js-16-black?logo=next.js)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-4-06B6D4?logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/Neon_PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google_Gemini-GenAI_SDK-8E75B2?logo=google&logoColor=white)

---

## Table of Contents

- [Project Overview](#project-overview)
- [Screenshots](#screenshots)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [How RAG Works in KnowBase AI](#how-rag-works-in-knowbase-ai)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Local Installation and Setup](#local-installation-and-setup)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [Database Design](#database-design)
- [Security and Privacy](#security-and-privacy)
- [Deployment](#deployment)
- [Testing and Troubleshooting](#testing-and-troubleshooting)
- [Limitations and Future Improvements](#limitations-and-future-improvements)
- [Author](#author)

---

## Project Overview

Searching through large collections of personal or organizational documents with traditional keyword search often fails when users ask contextual questions, use different phrasing than the source text, or need synthesized answers across multiple sections.

**KnowBase AI** solves this with a user-isolated **Retrieval-Augmented Generation (RAG)** pipeline:
1. Uploaded documents are extracted, split into overlapping chunks with source metadata, and embedded into vector representations.
2. When a user asks a question, the system performs semantic similarity search over **only that user's** stored chunks.
3. The top matching excerpts are passed to Google Gemini as untrusted reference context to generate a grounded answer.
4. The backend constructs verifiable citations (document name, page or logical section, and evidence snippet) directly from database metadata so users can audit every claim.

---

## Screenshots

Screenshots are not yet included in the repository. To add them, place PNG/WebP captures in `docs/screenshots/` with the following suggested names:

- `docs/screenshots/home.png` — Authenticated Claude-inspired Home workspace
- `docs/screenshots/dashboard.png` — Knowledge base dashboard (Light & Dark modes)
- `docs/screenshots/documents.png` — Document library with upload progress & status badges
- `docs/screenshots/chat-citations.png` — AI chat workspace with expandable source citations
- `docs/screenshots/auth.png` — Login and registration screens

---

## Key Features

### Authentication
- Email and password registration and login (`POST /api/v1/auth/register`, `POST /api/v1/auth/login`).
- **Argon2id** password hashing via `argon2-cffi`.
- Signed, expiring **Bearer JWTs** (`HS256`) with `get_current_user` dependency on all private endpoints.

### Document Management
- Upload `.pdf`, `.docx`, and `.txt` files up to **10 MB**.
- Server-side validation of file extensions, non-empty content, size limits, and magic bytes / UTF-8 encoding.
- Asynchronous background processing (`pending` → `processing` → `completed` / `failed`) with smart 3-second frontend status polling.
- Document listing, inspection, and deletion (removes both stored object and database records).

### AI-Powered RAG
- **Extraction:** `pymupdf` for page-by-page PDF extraction (rejects scanned/image-only PDFs), `python-docx` with a pure-Python OOXML fallback for DOCX headings/paragraphs/tables, and UTF-8 decoding for TXT.
- **Chunking:** Overlapping character-based chunks (`1800` chars, `300` overlap) snapping to paragraph, sentence, and word boundaries while preserving PDF page numbers and DOCX section labels.
- **Embeddings & Search:** `gemini-embedding-001` (`768` dimensions via Matryoshka Representation Learning) stored in Neon PostgreSQL (`pgvector`) with an HNSW cosine index.
- **Grounded Answers & Citations:** `gemini-3.5-flash-lite` with strict system instructions treating excerpts as untrusted reference material; citations are built deterministically by the backend from chunk metadata.

### Conversations & User Interface
- Persistent multi-turn conversations with auto-generated titles from the first question.
- Midnight Indigo design system with **Light Mode** and **Dark Mode** (persisted in `localStorage` with no-flash initialization).
- Responsive `AppShell` with collapsible mobile sidebar, independent scrolling chat panel, and deduplicated expandable citation badges.

---

## Technology Stack

| Category | Technologies | Responsibility |
| :--- | :--- | :--- |
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4 | UI, routing, theme system, upload progress, and chat workspace |
| **Backend** | Python, FastAPI, SQLAlchemy 2.0, Pydantic | REST API, JWT auth, file validation, RAG orchestration |
| **Database** | Neon PostgreSQL, `pgvector`, Alembic | Relational data, vector storage (`vector(768)`), HNSW search, migrations |
| **AI** | Google Gemini API (`google-genai` SDK) | `gemini-embedding-001` embeddings and `gemini-3.5-flash-lite` answers |
| **File Storage** | Local private filesystem (dev) / Supabase Storage S3-compatible (`boto3`) | Private storage of original uploaded documents |
| **Deployment** | Vercel (Frontend), Render (Backend), Neon (DB), Supabase (Storage) | Cloud hosting and managed infrastructure |

---

## System Architecture

```mermaid
flowchart LR
    Browser[User Browser] -->|Next.js App Router| FE[Vercel Frontend]
    FE -->|REST + Bearer JWT| BE[Render FastAPI Backend]
    BE -->|Argon2id + HS256 JWT| Auth[Auth Dependency]
    BE -->|SQL + HNSW Cosine Search| DB[(Neon PostgreSQL + pgvector)]
    BE -->|boto3 S3 / Local| ST[(Private Object Storage)]
    BE -->|embed_content & generate_content| AI[Google Gemini API]
```

- **Frontend (Next.js):** Handles authentication state (`localStorage` Bearer token), document uploads with `XMLHttpRequest` progress, status polling, and rendering answers with backend citations.
- **Backend (FastAPI):** Enforces authentication and tenant isolation, validates uploads, runs background ingestion, performs `pgvector` similarity search, and calls Gemini.
- **Database (Neon + `pgvector`):** Stores users, document metadata, 768-dim chunk vectors, conversations, and messages in a single database.
- **Private Storage:** Stores raw uploaded files under server-generated keys (`users/{user_id}/{document_id}/original`).

---

## How RAG Works in KnowBase AI

### Document Ingestion
1. User uploads a `.pdf`, `.docx`, or `.txt` file via `POST /api/v1/documents/upload`.
2. Backend validates extension, size (≤ 10 MB), and magic bytes/UTF-8 encoding.
3. Original file is saved privately to local storage or Supabase S3 storage.
4. A `documents` record is created with `status="pending"` and a FastAPI `BackgroundTask` is scheduled (`202 Accepted` returned immediately).
5. The background task extracts text with source metadata (PDF page numbers or DOCX sections), splits it into overlapping chunks, generates `768`-dim `RETRIEVAL_DOCUMENT` embeddings, and bulk-saves `document_chunks` before marking the document `completed` (or `failed` with a safe error message).

### Question Answering
1. User submits a question to `POST /api/v1/conversations/{id}/ask`.
2. Backend verifies conversation ownership and embeds the question using `RETRIEVAL_QUERY` (`gemini-embedding-001`, `768` dims).
3. `pgvector` cosine distance search (`<=>`) retrieves the top-$k$ chunks **strictly filtered by `user_id = current_user.id`** and `status = 'completed'` (preventing cross-user data leakage).
4. If no chunks meet the relevance threshold (`rag_max_cosine_distance = 0.65`), the backend returns an insufficient-information response without calling Gemini generation.
5. Otherwise, retrieved excerpts are passed to `gemini-3.5-flash-lite` as untrusted reference material, and the backend constructs citation objects directly from chunk metadata before persisting both messages.

---

## Project Structure

```text
KnowBase AI/
├── backend/
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/              # 0001–0005 migrations
│   ├── app/
│   │   ├── api/v1/                # auth.py, documents.py, conversations.py, dashboard.py
│   │   ├── core/                  # config.py, database.py, security.py
│   │   ├── db/                    # models.py, session.py
│   │   ├── schemas/               # auth.py, documents.py, conversations.py, dashboard.py
│   │   ├── services/              # storage.py, extractor.py, chunker.py, embeddings.py, ingestion.py, rag.py
│   │   └── main.py
│   ├── tests/                     # pytest suite
│   ├── .env.example
│   ├── alembic.ini
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── app/                   # /, /login, /register, /home, /dashboard, /documents, /chat
    │   ├── components/            # AppShell.tsx, Logo.tsx, ThemeProvider.tsx, DocumentUpload.tsx, DocumentList.tsx, ui/*
    │   └── lib/                   # api.ts, auth.ts
    ├── .env.example
    └── package.json
```

---

## Prerequisites

- **Python** 3.11+ (tested on Python 3.15)
- **Node.js** 20+ and **npm**
- **Neon PostgreSQL** database with `pgvector` support
- **Google Gemini API Key** ([Google AI Studio](https://aistudio.google.com/))
- **Supabase Storage** S3 credentials (for production; local filesystem storage is supported in development)

---

## Local Installation and Setup

### 1. Clone the Repository
```powershell
git clone https://github.com/<your-username>/knowbase-ai.git
cd "knowbase-ai"
```

### 2. Backend Setup (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```
*(Linux/macOS: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && cp .env.example .env`)*

Generate a `JWT_SECRET_KEY`:
```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```
Update `backend/.env` with your `DATABASE_URL`, `JWT_SECRET_KEY`, and `GEMINI_API_KEY`, then run migrations and start the server:
```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup (Windows PowerShell)
```powershell
cd ..\frontend
npm.cmd install
Copy-Item .env.example .env.local
npm.cmd run dev
```
*(Linux/macOS: `npm install && cp .env.example .env.local && npm run dev`)*

Open `http://localhost:3000`.

---

## Environment Variables

Never commit `.env` or `.env.local` files to Git.

### Backend (`backend/.env`)
| Variable | Purpose | Example Placeholder |
| :--- | :--- | :--- |
| `APP_NAME` | Application title | `KnowBase AI` |
| `ENVIRONMENT` | `development` or `production` | `development` |
| `FRONTEND_URL` | Allowed CORS origin | `http://localhost:3000` |
| `DATABASE_URL` | Neon PostgreSQL connection string | `postgresql+psycopg://user:pass@host/db?sslmode=require` |
| `JWT_SECRET_KEY` | Secret key for signing JWTs | `<64-char-random-hex>` |
| `JWT_ALGORITHM` | JWT signing algorithm | `HS256` |
| `JWT_EXPIRE_MINUTES` | Access token lifetime (minutes) | `60` |
| `STORAGE_BACKEND` | `local` (dev) or `s3` (prod) | `local` |
| `LOCAL_STORAGE_DIR` | Local dev storage folder | `.local_storage` |
| `S3_ENDPOINT_URL` | Supabase S3 endpoint | `https://<ref>.supabase.co/storage/v1/s3` |
| `S3_BUCKET_NAME` | Private bucket name | `knowbase-private-docs` |
| `S3_ACCESS_KEY_ID` | S3 access key ID | `<s3-access-key-id>` |
| `S3_SECRET_ACCESS_KEY` | S3 secret access key | `<s3-secret-access-key>` |
| `S3_REGION` | S3 region | `us-east-1` |
| `GEMINI_API_KEY` | Google Gemini API key | `<gemini-api-key>` |
| `EMBEDDING_MODEL` | Gemini embedding model | `gemini-embedding-001` |
| `EMBEDDING_DIMENSIONS` | Vector dimensions | `768` |
| `GENERATION_MODEL` | Gemini answer generation model | `gemini-3.5-flash-lite` |

### Frontend (`frontend/.env.local`)
| Variable | Purpose | Example Placeholder |
| :--- | :--- | :--- |
| `NEXT_PUBLIC_API_URL` | Base URL of the FastAPI backend | `http://localhost:8000` |

---

## API Documentation

Interactive Swagger UI is available at `http://127.0.0.1:8000/docs` when the backend is running.

| Category | Method | Endpoint | Purpose | Auth |
| :--- | :--- | :--- | :--- | :--- |
| **Health** | `GET` | `/health` | API and database connectivity status | Public |
| **Auth** | `POST` | `/api/v1/auth/register` | Register a new user | Public |
| **Auth** | `POST` | `/api/v1/auth/login` | Authenticate and receive Bearer JWT | Public |
| **Auth** | `GET` | `/api/v1/auth/me` | Get current authenticated user | Bearer JWT |
| **Documents** | `POST` | `/api/v1/documents/upload` | Validate, store, and queue ingestion | Bearer JWT |
| **Documents** | `GET` | `/api/v1/documents` | List current user's documents | Bearer JWT |
| **Documents** | `GET` | `/api/v1/documents/{id}` | Get one owned document | Bearer JWT |
| **Documents** | `DELETE` | `/api/v1/documents/{id}` | Delete owned document & storage object | Bearer JWT |
| **Conversations** | `POST` | `/api/v1/conversations` | Create a new conversation | Bearer JWT |
| **Conversations** | `GET` | `/api/v1/conversations` | List user's conversations | Bearer JWT |
| **Conversations** | `GET` | `/api/v1/conversations/{id}` | Get one owned conversation | Bearer JWT |
| **Conversations** | `DELETE` | `/api/v1/conversations/{id}` | Delete owned conversation & messages | Bearer JWT |
| **Conversations** | `GET` | `/api/v1/conversations/{id}/messages` | List messages in chronological order | Bearer JWT |
| **RAG Q&A** | `POST` | `/api/v1/conversations/{id}/ask` | Retrieve chunks, generate answer & citations | Bearer JWT |
| **Dashboard** | `GET` | `/api/v1/dashboard/stats` | User-scoped document & chat summary | Bearer JWT |

---

## Database Design

```mermaid
erDiagram
    users ||--o{ documents : owns
    users ||--o{ document_chunks : owns
    users ||--o{ conversations : owns
    documents ||--o{ document_chunks : contains
    conversations ||--o{ messages : contains

    users {
        uuid id PK
        string email UK
        string password_hash
        string full_name
        datetime created_at
    }
    documents {
        uuid id PK
        uuid user_id FK
        string filename
        string file_type
        int file_size
        string storage_key
        string status
        int page_count
    }
    document_chunks {
        uuid id PK
        uuid document_id FK
        uuid user_id FK
        int chunk_index
        text content
        int page_number
        string location_label
        vector_768 embedding
    }
    conversations {
        uuid id PK
        uuid user_id FK
        string title
        datetime updated_at
    }
    messages {
        uuid id PK
        uuid conversation_id FK
        string role
        text content
        jsonb sources
    }
```

---

## Security and Privacy

- **Password Hashing:** Argon2id (`argon2-cffi`).
- **Authentication:** Signed `HS256` JWTs with expiration; secret loaded strictly from `JWT_SECRET_KEY`.
- **Tenant Isolation:** Every query on `documents`, `document_chunks`, `conversations`, `messages`, and dashboard stats filters by `current_user.id`.
- **File Validation:** Server-side extension, 10 MB size limit, and magic-byte/UTF-8 signature checks; server-generated object keys (`users/{user_id}/{document_id}/original`).
- **Prompt Injection Defense:** System prompt explicitly marks retrieved excerpts as untrusted reference material and instructs Gemini to ignore embedded commands.
- **CORS:** Restricted to `FRONTEND_URL` in production.

---

## Deployment

1. **Neon PostgreSQL:** Enable `pgvector` and run `alembic upgrade head`.
2. **Supabase Storage:** Create a private bucket (`knowbase-private-docs`) and generate S3 access keys.
3. **Render (Backend):**
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Set all backend environment variables (`ENVIRONMENT=production`, `STORAGE_BACKEND=s3`, `FRONTEND_URL=https://<your-vercel-app>.vercel.app`).
4. **Vercel (Frontend):**
   - Root Directory: `frontend`
   - Set `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com` and deploy.

---

## Testing and Troubleshooting

- **Backend Tests (`backend/`):**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend Checks (`frontend/`):**
  ```powershell
  npm.cmd run lint
  npm.cmd run build
  ```
- **Common Issues:**
  - *CORS / "Unable to reach the server":* Ensure `FRONTEND_URL` on Render matches your exact Vercel URL (no trailing slash) and `NEXT_PUBLIC_API_URL` on Vercel has no trailing slash (redeploy Vercel after changing `NEXT_PUBLIC_*`).
  - *Render Cold Starts:* Free-tier Render services sleep after inactivity; hit `/health` to wake the service.

---

## Limitations and Future Improvements

- **Durable Job Queue:** Replace in-process FastAPI `BackgroundTasks` with a persistent worker queue (e.g., ARQ/Celery + Redis) so in-flight ingestion survives server restarts.
- **Scanned PDF OCR:** Add optional OCR or multimodal extraction for image-only PDFs.
- **HTTP Rate Limiting:** Add per-user rate limiting on `/auth/*`, `/upload`, and `/ask`.
- **Streaming Responses:** Stream Gemini answers over Server-Sent Events (SSE).
- **Document Filtering in UI:** Expose `document_ids` selection in the `/chat` UI.

---

## Author

**Roy Hamlin**  
- LinkedIn: [linkedin.com/in/royhamlin](https://linkedin.com/in/royhamlin)  
- GitHub: [github.com/royhamlinjr](https://github.com/royhamlinjr)  

*Built as a full-stack AI knowledge management application demonstrating practical RAG, vector search, document processing, and modern web application architecture.*
