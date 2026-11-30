# DEVFLOW — Detailed Setup Guide

## Prerequisites

| Requirement | Minimum Version | Check |
|---|---|---|
| Python | 3.10+ | `python --version` |
| Node.js | 18+ | `node --version` |
| npm | 9+ | `npm --version` |
| Git | Any recent | `git --version` |

---

## 1. Clone & Configure

```bash
# Clone the repository
git clone https://github.com/your-org/devflow.git
cd devflow

# Copy the environment template
cp .env.example .env
```

Open `.env` in your editor and fill in at minimum:
```
GEMINI_API_KEY=<your key from aistudio.google.com>
GROQ_API_KEY=<your key from console.groq.com>
```

---

## 2. Backend Setup

```bash
cd backend

# Create a virtual environment (recommended)
python -m venv .venv

# Activate it
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the development server
uvicorn main:app --reload --port 8000
```

The backend API will be available at **http://localhost:8000**

Verify it's running:
```bash
curl http://localhost:8000/health
# → {"status": "ok", "version": "1.0.0"}
```

---

## 3. Frontend Setup

Open a **new terminal** (keep the backend running):

```bash
cd frontend

# Install dependencies
npm install

# Start the development server
npm run dev
```

The frontend will be available at **http://localhost:5173**

---

## 4. Testing the Installation

1. Navigate to `http://localhost:5173`
2. Click **"New Analysis"**
3. Select the **Paste** tab
4. Enter `Test Project` as the project name
5. Paste any code snippet (e.g., a small Python function)
6. Click **"Analyze"**
7. You should see the AI analysis report appear within 15–30 seconds

If the analysis completes successfully, your installation is working correctly.

---

## 5. Supabase Setup (Optional — Enables Persistent History)

> Without Supabase, DEVFLOW runs in **local mode**: analyses are stored in memory and lost on server restart. Everything else works identically.

### 5a. Create a Supabase Project

1. Go to [supabase.com](https://supabase.com) and sign up / log in
2. Click **"New project"**, choose a name and region
3. Wait for provisioning (~1 minute)

### 5b. Apply the Database Schema

1. In your project dashboard, go to **SQL Editor**
2. Click **"New query"**
3. Paste the entire contents of `database/schema.sql`
4. Click **"Run"** (or press `Ctrl+Enter`)
5. You should see `Success. No rows returned.`

### 5c. Get Your API Keys

1. Go to **Settings → API** in your Supabase dashboard
2. Copy the **Project URL** and **anon public** key
3. Also copy the **service_role** key (keep this secret!)

### 5d. Update Your .env

```
SUPABASE_URL=https://xxxxxxxxxxxx.supabase.co
SUPABASE_ANON_KEY=eyJhbGci...
SUPABASE_SERVICE_ROLE_KEY=eyJhbGci...
```

Restart the backend server after updating `.env`.

---

## 6. GitHub OAuth Setup (Optional — Enables Private Repo Access)

### 6a. Create a GitHub OAuth App

1. Go to GitHub → **Settings → Developer settings → OAuth Apps**
2. Click **"New OAuth App"**
3. Fill in:
   - **Application name:** DEVFLOW (Local)
   - **Homepage URL:** `http://localhost:5173`
   - **Authorization callback URL:** `http://localhost:8000/auth/callback`
4. Click **"Register application"**
5. Copy the **Client ID** and generate a **Client Secret**

### 6b. Update Your .env

```
GITHUB_CLIENT_ID=your_client_id
GITHUB_CLIENT_SECRET=your_client_secret
```

### 6c. Configure Supabase Auth (if using Supabase)

1. In your Supabase dashboard go to **Authentication → Providers → GitHub**
2. Enable GitHub provider and paste your Client ID and Secret
3. Add `http://localhost:8000/auth/callback` to the allowed redirect URLs

> **Alternative:** For public repository analysis, you can use a GitHub Personal Access Token instead of OAuth:
> ```
> GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxx
> ```

---

## 7. Analyzing Your First Repository

1. Open `http://localhost:5173`
2. Click **"New Analysis"**
3. Select the **GitHub** tab
4. Paste a repository URL: `https://github.com/owner/repo`
5. (Optional) Specify a branch name or leave as `main`
6. Click **"Analyze"**
7. The AI pipeline will:
   - Clone/fetch the repository
   - Parse all source files
   - Run the Gemini analysis agent
   - Generate structured findings
8. The report appears with an overall health score and severity-ranked issues
9. Use the **Chat** panel to ask follow-up questions
10. Click **"Export PDF"** to download the full report

---

## 8. Troubleshooting

### Backend won't start

**Symptom:** `ModuleNotFoundError` or import errors
```bash
# Ensure your virtual environment is activated and reinstall
pip install --upgrade pip
pip install -r requirements.txt
```

**Symptom:** `Address already in use` on port 8000
```bash
# Use a different port
uvicorn main:app --reload --port 8001
# Then update VITE_API_URL in frontend/.env.local
```

### Frontend won't start

**Symptom:** `npm ERR!` during install
```bash
# Clear cache and retry
npm cache clean --force
rm -rf node_modules package-lock.json
npm install
```

### Analysis fails immediately

**Symptom:** `Error: GEMINI_API_KEY not set`
- Ensure your `.env` file is in the **project root** (not `backend/`)
- Check there are no extra spaces around the `=` sign
- Restart the backend after editing `.env`

**Symptom:** `Error: 429 Resource Exhausted`
- You've hit the Gemini or Groq rate limit
- Wait 60 seconds and retry, or check your API quota in the respective console

### GitHub analysis fails

**Symptom:** `Repository not found` for a public repo
- Verify the URL is correct and the repo is public
- Try adding a `GITHUB_TOKEN` to avoid anonymous rate limits (60 req/hr)

**Symptom:** `403 Forbidden` for a private repo
- You must set `GITHUB_TOKEN` or complete the GitHub OAuth flow

### Supabase connection errors

**Symptom:** `Invalid API key` or `connection refused`
- Double-check `SUPABASE_URL` and `SUPABASE_ANON_KEY` in `.env`
- Ensure the schema SQL was applied successfully in the SQL Editor
- The app will fall back to local mode automatically; check backend logs for details

### PDF export fails

**Symptom:** `WeasyPrint` or `ReportLab` import error
```bash
pip install reportlab weasyprint
```
On Windows, WeasyPrint may require GTK libraries — use ReportLab as the fallback (already configured by default).

---

## 9. Production Deployment

### Backend (Railway / Render)
1. Push your code to GitHub
2. Create a new service pointing to your repo
3. Set all environment variables from `.env` in the platform's secrets manager
4. Set the start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### Frontend (Vercel)
1. Import your GitHub repo in Vercel
2. Set `VITE_API_URL` to your backend's production URL
3. Deploy — Vercel handles the Vite build automatically

### Supabase Auth Redirect URLs
Remember to add your production domain to:
- Supabase → Authentication → URL Configuration → Redirect URLs
- GitHub OAuth App → Authorization callback URL
