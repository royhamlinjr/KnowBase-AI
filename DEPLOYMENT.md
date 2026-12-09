# KnowBase AI — Production Deployment Guide

Deploy in this exact order: **GitHub → Neon PostgreSQL → Supabase Storage → Render (Backend) → Vercel (Frontend)**.

---

## 1. Push Code to GitHub
1. Create a new **private** repository on [github.com](https://github.com/new) (e.g., `knowbase-ai`).
2. Push your local `main` branch:
   ```powershell
   cd "c:\Users\ADMIN\Desktop\KnowBase AI"
   git remote add origin https://github.com/<your-username>/knowbase-ai.git
   git branch -M main
   git push -u origin main
   ```

---

## 2. Neon PostgreSQL + `pgvector`
1. Your Neon database already has `pgvector` enabled and migrations `0001`–`0005` applied.
2. Confirm anytime from `backend/`:
   ```powershell
   .\.venv\Scripts\python.exe -m alembic current
   ```

---

## 3. Private Supabase Storage (Free Tier, No Credit Card)
> **Why:** Render's local disk is **ephemeral**—files saved to `.local_storage` are wiped on every redeploy/restart.

1. Go to [supabase.com](https://supabase.com), sign in, and create a free project (e.g., `knowbase-ai`).
2. In the left sidebar, open **Storage** → **New bucket**:
   - Name: `knowbase-private-docs`
   - Leave **Public bucket** **OFF** (private).
3. Go to **Project Settings → Storage** → **S3 Access Keys** → **New access key**:
   - Copy the **Access Key ID**, **Secret Access Key**, **S3 Endpoint URL** (`https://<project_ref>.supabase.co/storage/v1/s3`), and **Region** (e.g., `us-east-1`).

---

## 4. Render (FastAPI Backend)
1. Go to [render.com](https://render.com) → **New + → Web Service** → connect your `knowbase-ai` GitHub repo.
2. Configure:
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Add **Environment Variables** in Render:
   - `ENVIRONMENT=production`
   - `DATABASE_URL=<your-neon-postgresql-url>`
   - `JWT_SECRET_KEY=<generate-new-64-char-hex-secret>`
   - `JWT_ALGORITHM=HS256`
   - `JWT_EXPIRE_MINUTES=60`
   - `GEMINI_API_KEY=<your-gemini-api-key>`
   - `EMBEDDING_MODEL=gemini-embedding-001`
   - `EMBEDDING_DIMENSIONS=768`
   - `GENERATION_MODEL=gemini-3.5-flash-lite`
   - `STORAGE_BACKEND=s3`
   - `S3_ENDPOINT_URL=https://<project_ref>.supabase.co/storage/v1/s3`
   - `S3_BUCKET_NAME=knowbase-private-docs`
   - `S3_ACCESS_KEY_ID=<your-supabase-s3-access-key-id>`
   - `S3_SECRET_ACCESS_KEY=<your-supabase-s3-secret-access-key>`
   - `S3_REGION=us-east-1`
   - `FRONTEND_URL=https://<your-vercel-app>.vercel.app` *(update after Step 5)*
4. Deploy and verify `https://<your-render-service>.onrender.com/health` returns `{"status":"ok","service":"KnowBase AI","database":"connected"}`.

---

## 5. Vercel (Next.js Frontend)
1. Go to [vercel.com](https://vercel.com) → **Add New → Project** → import `knowbase-ai`.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** Next.js
3. Add **Environment Variable**:
   - `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com` *(no trailing slash)*
4. Deploy, then copy your `https://<your-vercel-app>.vercel.app` URL back into Render's `FRONTEND_URL` environment variable.
