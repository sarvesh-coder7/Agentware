# DEVFLOW — AI Developer Workflow Platform

> **Now Chartered ID Hackathon — Track 5**

DEVFLOW is an AI-powered developer workflow platform that performs deep, multi-dimensional analysis of codebases. Connect a GitHub repository, upload a zip archive, or paste code snippets directly — DEVFLOW's AI pipeline (powered by Gemini and Groq) scans for security vulnerabilities, architecture issues, code quality problems, and performance bottlenecks, then generates a structured report with actionable recommendations. An integrated AI chat assistant lets you ask follow-up questions about the codebase, and one-click PDF export makes it easy to share findings with your team.

---

## ✨ Features

- **Multi-source code ingestion** — GitHub repos (public & private), ZIP uploads, or direct code paste
- **AI-powered deep analysis** — Security vulnerabilities, architecture patterns, code quality, performance & scalability issues
- **Severity-ranked findings** — Critical / High / Medium / Low with file & line references
- **Executive summary + scores** — Overall health score with per-dimension ratings
- **Interactive AI chat** — Ask follow-up questions about any finding, function, or design decision
- **PDF report export** — Professionally formatted report downloadable in one click
- **Analysis history** — Persistent history of all past analyses (with Supabase)
- **Local mode** — Fully functional without a Supabase account; data stored in-memory
- **GitHub OAuth** — Optional login for private repository access
- **Row-Level Security** — All data scoped per user via Supabase RLS policies

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18, Vite, Tailwind CSS, shadcn/ui |
| **Backend** | Python 3.10+, FastAPI, Uvicorn |
| **AI — Analysis** | Google Gemini API (`gemini-2.0-flash`) |
| **AI — Chat** | Groq API (`openai/gpt-oss-120b` via OpenAI-compatible endpoint) |
| **Database** | Supabase (PostgreSQL) with Row-Level Security |
| **Auth** | Supabase Auth + GitHub OAuth |
| **PDF Generation** | ReportLab / WeasyPrint |
| **Code Parsing** | tree-sitter, language-specific parsers |
| **Deployment** | Vercel (frontend) + Railway / Render (backend) |

---

## 🚀 Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/your-org/devflow.git
cd devflow

# 2. Copy and configure environment variables
cp .env.example .env
# Edit .env and add your GEMINI_API_KEY and GROQ_API_KEY

# 3. Start the backend
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# 4. Start the frontend (new terminal)
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

---

## 🔑 Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | ✅ Yes | Google Gemini API key for code analysis |
| `GROQ_API_KEY` | ✅ Yes | Groq API key for the AI chat assistant |
| `AI_MODEL` | No | Model name (default: `openai/gpt-oss-120b`) |
| `AI_BASE_URL` | No | AI endpoint (default: Groq OpenAI-compat URL) |
| `SUPABASE_URL` | No | Supabase project URL (enables persistence) |
| `SUPABASE_ANON_KEY` | No | Supabase anon/public key |
| `SUPABASE_SERVICE_ROLE_KEY` | No | Supabase service role key (server-side ops) |
| `GITHUB_CLIENT_ID` | No | GitHub OAuth App client ID |
| `GITHUB_CLIENT_SECRET` | No | GitHub OAuth App client secret |
| `GITHUB_TOKEN` | No | Personal access token for private repo access |
| `MAX_UPLOAD_MB` | No | Maximum upload file size in MB (default: 50) |
| `ENABLE_CODE_EXECUTION` | No | Allow sandboxed code execution (default: false) |

---

## 📡 API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/api/analyze/github` | Analyze a GitHub repository |
| `POST` | `/api/analyze/upload` | Analyze an uploaded ZIP file |
| `POST` | `/api/analyze/paste` | Analyze pasted code snippet |
| `GET` | `/api/analyses` | List all analyses for the current user |
| `GET` | `/api/analyses/{id}` | Get a specific analysis with full report |
| `GET` | `/api/analyses/{id}/findings` | Get findings for an analysis |
| `POST` | `/api/chat/{analysis_id}` | Send a message to the AI chat assistant |
| `GET` | `/api/chat/{analysis_id}/history` | Get chat message history |
| `POST` | `/api/export/{analysis_id}/pdf` | Generate and download PDF report |
| `DELETE` | `/api/analyses/{id}` | Delete an analysis |

---

## 📁 Project Structure

```
devflow/
├── backend/
│   ├── main.py                  # FastAPI application entry point
│   ├── requirements.txt         # Python dependencies
│   ├── agents/
│   │   ├── analyzer.py          # Main Gemini analysis agent
│   │   ├── chat_agent.py        # Groq chat agent
│   │   └── pdf_agent.py         # PDF report generator
│   ├── services/
│   │   ├── github_service.py    # GitHub API integration
│   │   ├── supabase_service.py  # Supabase DB client
│   │   └── file_service.py      # Upload & zip handling
│   ├── models/
│   │   └── schemas.py           # Pydantic request/response models
│   └── routers/
│       ├── analyze.py           # /api/analyze routes
│       ├── chat.py              # /api/chat routes
│       └── export.py            # /api/export routes
├── frontend/
│   ├── src/
│   │   ├── components/          # React UI components
│   │   ├── pages/               # Page-level components
│   │   ├── hooks/               # Custom React hooks
│   │   ├── lib/                 # API client, utilities
│   │   └── main.tsx             # App entry point
│   ├── package.json
│   └── vite.config.ts
├── database/
│   └── schema.sql               # Supabase PostgreSQL schema
├── docs/
│   └── SETUP.md                 # Detailed setup guide
├── .env.example                 # Environment variable template
├── .gitignore
└── README.md
```

---

## 🗄 Database Setup

1. Create a free project at [supabase.com](https://supabase.com)
2. Navigate to **SQL Editor** in your project dashboard
3. Paste the contents of [`database/schema.sql`](database/schema.sql) and click **Run**
4. Copy your project URL and anon key from **Settings → API**
5. Add them to your `.env` file

> **Note:** The app works fully in **local mode** without Supabase — analyses are stored in memory for the session. Supabase is only required for persistent history across sessions and multi-user support.

---

## 🧑‍💻 Usage

### Analyze a GitHub Repository
1. Open the app at `http://localhost:5173`
2. Click **"New Analysis"**
3. Select **GitHub** tab, paste the repository URL (e.g. `https://github.com/owner/repo`)
4. Optionally specify a branch or commit SHA
5. Click **"Analyze"** — the AI pipeline will clone and scan the codebase
6. View the structured report with severity-ranked findings

### Upload a ZIP Archive
1. Click **"New Analysis"** → **Upload** tab
2. Drag & drop or browse for a `.zip` file (max 50 MB)
3. Click **"Analyze"**

### Paste Code
1. Click **"New Analysis"** → **Paste** tab
2. Enter a project name and paste your code into the editor
3. Click **"Analyze"**

### Chat with the AI
- After analysis completes, open the **Chat** panel on the right
- Ask questions like _"Explain the SQL injection risk on line 42"_ or _"How should I refactor the auth module?"_

### Export PDF Report
- Click **"Export PDF"** on any completed analysis
- A professionally formatted report is generated and downloaded automatically

---

## 🔧 API Key Configuration

| Key | Where to get it |
|---|---|
| **Gemini API Key** | [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey) |
| **Groq API Key** | [console.groq.com/keys](https://console.groq.com/keys) |
| **GitHub Token** | GitHub → Settings → Developer settings → Personal access tokens |

---

## 📄 License

MIT — built for the Now Chartered ID Hackathon.
