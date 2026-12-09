# KnowBase AI — Production Deployment Guide

Deploy in this exact order: **Neon PostgreSQL → Cloudflare R2 → Render (Backend) → Vercel (Frontend)**.

---

## 1. Neon PostgreSQL + `pgvector`
1. Create a Neon project at [neon.tech](https://neon.tech) and copy the connection string.
2. Ensure `pgvector` is enabled and all Alembic migrations (`0001` through `0005`) are applied:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m alembic upgrade head
   .\.venv\Scripts\python.exe -m alembic current
   ```
   Expected output: `0005_create_conversations (head)`.

---

## 2. Private Cloudflare R2 Storage
> **Important (Render Filesystem Limitation):** Render's local disk is **ephemeral**—any files saved to `.local_storage` are lost on every redeploy or restart. Production **must** use `STORAGE_BACKEND=r2` (or another S3-compatible object store).
>
> **Note:** Cloudflare R2 offers a free tier (10 GB/month, 0 egress), but Cloudflare requires a payment method on file to activate R2 and unlock **Create bucket**.

1. In Cloudflare Dashboard → **R2 Object Storage**, create a private bucket (e.g., `knowbase-private-docs`) with **Public access disabled**.
2. Go to **Manage R2 API Tokens → Create API token** with **Object Read & Write** scoped to `knowbase-private-docs`.
3. Save `R2_ENDPOINT_URL`, `R2_BUCKET_NAME`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, and `R2_REGION=auto`.

---

## 3. Render (FastAPI Backend)
1. Create a **New Web Service** connected to this GitHub repository.
2. Configure:
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Set **Environment Variables** in Render (never commit `.env`):
   - `ENVIRONMENT=production`
   - `DATABASE_URL=postgresql+psycopg://<user>:<pass>@<neon-host>/<db>?sslmode=require`
   - `JWT_SECRET_KEY=<generate-new-64-char-hex-secret>`
   - `JWT_ALGORITHM=HS256`
   - `JWT_EXPIRE_MINUTES=60`
   - `GEMINI_API_KEY=<your-gemini-api-key>`
   - `EMBEDDING_MODEL=gemini-embedding-001`
   - `EMBEDDING_DIMENSIONS=768`
   - `GENERATION_MODEL=gemini-3.5-flash-lite`
   - `STORAGE_BACKEND=r2`
   - `R2_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com`
   - `R2_BUCKET_NAME=knowbase-private-docs`
   - `R2_ACCESS_KEY_ID=<your-r2-access-key>`
   - `R2_SECRET_ACCESS_KEY=<your-r2-secret-key>`
   - `R2_REGION=auto`
   - `FRONTEND_URL=https://<your-vercel-domain>.vercel.app` *(set/update after Step 4)*
4. Verify `GET https://<your-render-service>.onrender.com/health` returns `{"status":"ok","service":"KnowBase AI","database":"connected"}`.

---

## 4. Vercel (Next.js Frontend)
1. Import the same GitHub repository in [vercel.com](https://vercel.com).
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** Next.js
3. Set **Environment Variables**:
   - `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com` *(no trailing slash; never put backend secrets in `NEXT_PUBLIC_*`)*
4. Deploy, then copy your live `https://<your-app>.vercel.app` URL into Render's `FRONTEND_URL` environment variable so CORS allows your production frontend.

---

## 5. Production Verification Checklist
- [ ] `GET /health` returns `database: "connected"`
- [ ] Register a new user & log in (redirects to `/home`)
- [ ] Upload a `.pdf` or `.txt` document on `/documents` (`pending` → `processing` → `completed`)
- [ ] Verify document listing and deletion (deletes from R2 + PostgreSQL)
- [ ] Ask a question on `/chat` and verify grounded answer + deduplicated source citations
- [ ] Verify cross-user isolation (a second account cannot see the first account's documents or conversations)

---

## 6. Rollback & Migration Considerations
- **Frontend (Vercel):** Instant 1-click rollback to any previous deployment in the Vercel Dashboard.
- **Backend (Render):** Roll back to the previous deploy in Render's **Events / Deploys** tab.
- **Database (Alembic):** Always back up Neon (or create a Neon branch) before running new migrations. To revert one migration:
  ```powershell
  .\.venv\Scripts\python.exe -m alembic downgrade -1
  ```
- **Vector Dimension Changes:** Changing `EMBEDDING_DIMENSIONS` requires a new Alembic migration and re-embedding all existing `document_chunks`.
