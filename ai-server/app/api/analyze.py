"""
Analyze API Router — provides all /api/analyze/* and /api/analyses/* endpoints
that the frontend expects, integrated with repo_analyzer.py and the LLM pipeline.

Endpoints:
  POST /api/analyze/github          — clone & analyze a GitHub repository
  POST /api/analyze/upload          — analyze a ZIP archive
  POST /api/analyze/code            — analyze a code snippet
  GET  /api/analyses                — list all stored analyses
  GET  /api/analyses/{id}           — get a specific analysis
  DELETE /api/analyses/{id}         — delete an analysis
"""

import asyncio
import io
import logging
import os
import re
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core.storage import (
    delete_analysis,
    get_analysis,
    list_analyses,
    save_analysis,
)
from app.services.analysis_service import analyze_repository
from app.services.pdf_service import generate_analysis_pdf

logger = logging.getLogger("agentware.analyze")
router = APIRouter()


# ─────────────────────────────────────────────────────────────────────────────
# Request Models
# ─────────────────────────────────────────────────────────────────────────────

class GithubAnalysisRequest(BaseModel):
    url: str
    branch: Optional[str] = None


class CodeSnippetRequest(BaseModel):
    code: str
    language: str = "python"
    filename: str = "snippet.py"


# ─────────────────────────────────────────────────────────────────────────────
# URL Validation
# ─────────────────────────────────────────────────────────────────────────────

def _validate_github_url(url: str):
    """
    Validate a GitHub repository URL.
    Returns (clone_url, owner, repo) or raises HTTPException with a clear message.

    Accepts:  https://github.com/owner/repo[.git]
              https://github.com/owner/repo/tree/branch
    Rejects:  Profile pages, issues, PRs, file blobs, non-GitHub hosts.
    """
    try:
        raw = url.strip().rstrip("/")
        parsed = urlparse(raw)

        if parsed.scheme not in ("https", "http"):
            raise HTTPException(
                status_code=400,
                detail="This is not a valid GitHub repository URL. Use: https://github.com/owner/repo"
            )

        host = parsed.netloc.lower()
        if host not in ("github.com", "www.github.com"):
            raise HTTPException(
                status_code=400,
                detail=f"Only GitHub repository URLs are supported (got: {host})."
            )

        path = parsed.path.strip("/")
        if path.endswith(".git"):
            path = path[:-4]

        parts = path.split("/")

        if len(parts) < 2:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This looks like a GitHub profile page, not a repository. "
                    "Use: https://github.com/owner/repo"
                )
            )

        owner, repo = parts[0], parts[1]

        if len(parts) > 2:
            sub = parts[2].lower()
            if sub == "tree":
                pass  # allowed — just a branch link
            elif sub in ("issues", "pull", "pulls", "blob", "releases",
                         "actions", "settings", "wiki", "discussions",
                         "commits", "compare", "tags"):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"This is a GitHub /{sub}/ link, not a repository root. "
                        f"Use: https://github.com/{owner}/{repo}"
                    )
                )
            else:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Unsupported GitHub URL path. "
                        f"Use: https://github.com/{owner}/{repo}"
                    )
                )

        if not re.fullmatch(r"[A-Za-z0-9_.\-]+", owner):
            raise HTTPException(status_code=400, detail=f"Invalid GitHub owner name: '{owner}'")
        if not re.fullmatch(r"[A-Za-z0-9_.\-]+", repo):
            raise HTTPException(status_code=400, detail=f"Invalid GitHub repository name: '{repo}'")
        if owner in (".", "..") or repo in (".", ".."):
            raise HTTPException(status_code=400, detail="Invalid GitHub URL.")

        clone_url = f"https://github.com/{owner}/{repo}.git"
        return clone_url, owner, repo

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="This is not a valid GitHub repository URL. Use: https://github.com/owner/repo"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Repository Clone & Scan (runs in thread pool — blocking I/O)
# ─────────────────────────────────────────────────────────────────────────────

CLONE_TIMEOUT = 120
MAX_FILES = 500
MAX_FILE_SIZE = 200_000      # 200 KB per file
MAX_TOTAL_CONTENT = 2_000_000  # 2 MB total AI context

IGNORED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env",
    "dist", "build", ".next", ".nuxt", ".turbo", "coverage",
    ".idea", ".vscode", "vendor", "target", ".cache", "out",
    ".tox", "eggs", ".eggs", ".mypy_cache", ".pytest_cache",
}
IGNORED_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "poetry.lock", "Cargo.lock", "composer.lock",
}
TEXT_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".htm",
    ".css", ".scss", ".sass", ".less", ".json", ".md", ".txt",
    ".rst", ".yml", ".yaml", ".toml", ".xml", ".sql", ".sh",
    ".bash", ".zsh", ".ps1", ".java", ".kt", ".c", ".cpp",
    ".cc", ".cxx", ".cs", ".go", ".rs", ".php", ".rb",
    ".swift", ".scala", ".vue", ".svelte", ".graphql", ".tf",
    ".gitignore", ".dockerignore", ".editorconfig",
}
PRIORITY_FILES = {
    "readme.md", "readme.rst", "readme.txt",
    "package.json", "requirements.txt", "pyproject.toml",
    "cargo.toml", "go.mod", "setup.py", "setup.cfg",
    "dockerfile", "docker-compose.yml", "docker-compose.yaml",
    ".env.example", "vite.config.js", "vite.config.ts",
    "tsconfig.json", "webpack.config.js",
    "main.py", "app.py", "server.py",
    "index.js", "index.ts", "server.js", "app.js",
}
SECRET_PATTERNS = [
    r"(?i)(api[_-]?key|secret|password|access[_-]?token|auth[_-]?token)"
    r"\s*[:=]\s*['\"]?([A-Za-z0-9_\-./+=]{12,})",
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"sk-[A-Za-z0-9]{20,}",
]


def _redact(content: str) -> str:
    for pat in SECRET_PATTERNS:
        def replacer(m: re.Match) -> str:
            if m.lastindex and m.lastindex >= 2:
                return m.group(0).replace(m.group(2), "[REDACTED]")
            return "[POTENTIAL SECRET REDACTED]"
        content = re.sub(pat, replacer, content)
    return content


def _has_secret(content: str) -> bool:
    return any(re.search(p, content) for p in SECRET_PATTERNS)


def _detect_todos(content: str) -> List[Dict]:
    findings = []
    for i, line in enumerate(content.splitlines(), 1):
        if re.search(r"\b(TODO|FIXME|XXX|HACK|BUG)\b", line, re.I):
            findings.append({"line": i, "type": "unfinished_work", "text": line.strip()[:200]})
    return findings


def _is_text(path: Path) -> bool:
    name = path.name.lower()
    if name in {".env.example", ".env.sample", ".gitignore", ".dockerignore", ".editorconfig"}:
        return True
    return path.suffix.lower() in TEXT_EXTENSIONS


def _clone(clone_url: str, dest: Path) -> None:
    cmd = ["git", "clone", "--depth", "1", "--single-branch", "--no-tags", "--", clone_url, str(dest)]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=CLONE_TIMEOUT, shell=False)
        if result.returncode != 0:
            stderr = result.stderr.strip().lower()
            if "not found" in stderr or "repository" in stderr or "does not exist" in stderr:
                raise RuntimeError(
                    "Repository not found or is not publicly accessible. "
                    "Verify the URL and ensure the repository is public."
                )
            raise RuntimeError(
                f"Git clone failed. Ensure git is installed and the URL is correct. "
                f"({result.stderr.strip()[:200]})"
            )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Repository clone timed out (>120s). The repository may be too large.")
    except FileNotFoundError:
        raise RuntimeError("git is not installed on the server. Cannot perform deep clone analysis.")


def _scan(root: Path) -> Dict:
    all_files: List[Path] = []
    directories: List[str] = []
    total_size = 0
    lang_counts: Dict[str, int] = {}

    LANG_MAP = {
        ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
        ".jsx": "React JSX", ".tsx": "React TSX", ".java": "Java",
        ".kt": "Kotlin", ".go": "Go", ".rs": "Rust", ".c": "C",
        ".cpp": "C++", ".cs": "C#", ".rb": "Ruby", ".php": "PHP",
        ".swift": "Swift", ".html": "HTML", ".css": "CSS",
        ".scss": "SCSS", ".sql": "SQL", ".sh": "Shell",
        ".yml": "YAML", ".yaml": "YAML", ".json": "JSON",
        ".md": "Markdown", ".toml": "TOML",
    }

    for cur_dir, subdirs, filenames in os.walk(root):
        subdirs[:] = sorted(d for d in subdirs if d not in IGNORED_DIRS)
        cur = Path(cur_dir)
        for d in subdirs:
            directories.append(str((cur / d).relative_to(root)).replace("\\", "/"))
        for fname in filenames:
            fpath = cur / fname
            if fname in IGNORED_FILES or fpath.is_symlink() or not _is_text(fpath):
                continue
            all_files.append(fpath)
            total_size += fpath.stat().st_size
            lang = LANG_MAP.get(fpath.suffix.lower(), fpath.suffix or fname)
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

    # Sort: priority files first, then by depth
    def sort_key(f: Path):
        name = f.name.lower()
        depth = len(f.relative_to(root).parts)
        tier = 0 if name in PRIORITY_FILES else (1 if depth <= 2 else 2)
        return (tier, depth, name)

    all_files.sort(key=sort_key)
    truncated = len(all_files) > MAX_FILES
    all_files = all_files[:MAX_FILES]

    inspected = []
    total_content = 0

    for fpath in all_files:
        rel = str(fpath.relative_to(root)).replace("\\", "/")
        try:
            size = fpath.stat().st_size
            if size > MAX_FILE_SIZE:
                inspected.append({"path": rel, "status": "skipped", "reason": f">{MAX_FILE_SIZE//1024}KB", "size_bytes": size})
                continue
            content = fpath.read_text(encoding="utf-8", errors="replace")
            secret = _has_secret(content)
            todos = _detect_todos(content)
            clean = _redact(content)
            content_bytes = len(clean.encode("utf-8"))
            if total_content + content_bytes > MAX_TOTAL_CONTENT:
                inspected.append({"path": rel, "status": "metadata_only",
                                   "reason": "AI context budget reached", "size_bytes": size,
                                   "lines": len(content.splitlines()),
                                   "potential_secret_detected": secret, "todos": todos})
            else:
                total_content += content_bytes
                inspected.append({"path": rel, "status": "inspected",
                                   "size_bytes": size, "lines": len(content.splitlines()),
                                   "potential_secret_detected": secret, "todos": todos,
                                   "content": clean})
        except Exception as e:
            inspected.append({"path": rel, "status": "error", "reason": str(e)})

    return {
        "directories": sorted(directories),
        "files": inspected,
        "languages": lang_counts,
        "total_files_found": len(all_files) + (1 if truncated else 0),
        "total_files_inspected": sum(1 for f in inspected if f["status"] == "inspected"),
        "total_files_skipped": sum(1 for f in inspected if f["status"] != "inspected"),
        "total_source_size_bytes": total_size,
        "truncated": truncated,
    }


def _build_files_dict(scan: Dict) -> Dict[str, str]:
    return {
        f["path"]: f["content"]
        for f in scan["files"]
        if f["status"] == "inspected" and f.get("content")
    }


def _build_repo_info(owner: str, repo: str, scan: Dict) -> Dict:
    total_todos = sum(len(f.get("todos", [])) for f in scan["files"])
    secret_files = [f["path"] for f in scan["files"] if f.get("potential_secret_detected")]
    skipped = [
        {"path": f["path"], "reason": f.get("reason", "")}
        for f in scan["files"] if f["status"] in ("skipped", "metadata_only", "error")
    ]
    primary_lang = max(scan["languages"], key=scan["languages"].get) if scan["languages"] else "Unknown"
    return {
        "full_name": f"{owner}/{repo}",
        "owner": owner,
        "repo": repo,
        "description": f"Cloned and scanned locally: {owner}/{repo}",
        "language": primary_lang,
        "stars": 0,
        "license": "",
        "size_kb": scan["total_source_size_bytes"] // 1024,
        "scan_metadata": {
            "total_files_found": scan["total_files_found"],
            "total_files_inspected": scan["total_files_inspected"],
            "total_files_skipped": scan["total_files_skipped"],
            "language_breakdown": scan["languages"],
            "directory_structure": scan["directories"][:80],
            "total_todos_found": total_todos,
            "files_with_potential_secrets": secret_files,
            "skipped_files": skipped[:30],
            "scan_truncated": scan["truncated"],
        },
    }


async def _clone_and_scan(clone_url: str, owner: str, repo: str):
    """Clone repo and scan in a thread pool. Returns (files_dict, repo_info)."""
    loop = asyncio.get_event_loop()
    temp_dir = tempfile.mkdtemp(prefix="agentware_")
    try:
        root = Path(temp_dir) / "repo"
        await loop.run_in_executor(None, _clone, clone_url, root)
        scan = await loop.run_in_executor(None, _scan, root)
        files_dict = _build_files_dict(scan)
        repo_info = _build_repo_info(owner, repo, scan)
        logger.info(
            f"Clone scan complete: {len(files_dict)} files, "
            f"{scan['total_files_inspected']} inspected, "
            f"{scan['total_files_skipped']} skipped"
        )
        return files_dict, repo_info
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


# ─────────────────────────────────────────────────────────────────────────────
# File Filtering (shared with upload)
# ─────────────────────────────────────────────────────────────────────────────

SKIP_DIRS_UPLOAD = {
    "node_modules", ".git", "dist", "build", "vendor", "__pycache__",
    ".next", ".nuxt", ".cache", "coverage", ".venv", "venv", "env",
}

def _filter_files(files: Dict[str, str], max_kb: int = 150) -> Dict[str, str]:
    result = {}
    max_bytes = max_kb * 1024
    for path, content in files.items():
        parts = path.replace("\\", "/").split("/")
        if any(p.lower() in SKIP_DIRS_UPLOAD for p in parts):
            continue
        fname = parts[-1].lower()
        if fname.endswith((".min.js", ".min.css", ".lock", ".snap", ".pyc")):
            continue
        if fname == "package-lock.json":
            continue
        if len(content.encode("utf-8")) > max_bytes:
            content = content[:max_bytes] + "\n... [truncated]"
        result[path] = content
    return result


def _extract_zip(data: bytes, max_mb: int = 50) -> Dict[str, str]:
    result: Dict[str, str] = {}
    max_bytes = max_mb * 1024 * 1024
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            for info in zf.infolist():
                raw_path = info.filename.replace("\\", "/")
                parts = [p for p in raw_path.split("/") if p and p != ".."]
                if not parts:
                    continue
                safe_path = "/".join(parts)
                if info.is_dir():
                    continue
                ext = "." + safe_path.rsplit(".", 1)[-1].lower() if "." in safe_path else ""
                if ext in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg",
                            ".pdf", ".zip", ".exe", ".dll", ".pyc", ".bin", ".db"}:
                    continue
                if info.file_size > 100 * 1024:
                    continue
                try:
                    result[safe_path] = zf.read(info.filename).decode("utf-8", errors="replace")
                except Exception:
                    continue
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Invalid ZIP file.")
    return result


# ─────────────────────────────────────────────────────────────────────────────
# GitHub Analysis Route
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/github")
async def analyze_github(request: GithubAnalysisRequest):
    """
    Deep-clone a public GitHub repository, scan all source files,
    and generate a comprehensive AI analysis report.
    """
    # Step 1: Validate URL (raises HTTPException on invalid)
    clone_url, owner, repo = _validate_github_url(request.url)

    analysis_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    project_name = f"{owner}/{repo}"

    await save_analysis({
        "id": analysis_id,
        "project_name": project_name,
        "source_type": "github",
        "repo_url": request.url,
        "status": "analyzing",
        "report": None,
        "findings": [],
        "created_at": now,
        "updated_at": now,
    })

    try:
        # Step 2: Clone and scan
        logger.info(f"Starting deep clone analysis for {owner}/{repo}")
        files_dict, repo_info = await _clone_and_scan(clone_url, owner, repo)

        if not files_dict:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"No readable source files found in {owner}/{repo}. "
                    "The repository may be empty or contain only binary files."
                )
            )

        # Step 3: Filter
        files_dict = _filter_files(files_dict)
        logger.info(f"After filter: {len(files_dict)} files for AI analysis")

        # Step 4: AI Analysis via Astra → Gemini → Groq
        report = await analyze_repository(files_dict, repo_info)

        if report.get("project_name"):
            project_name = report["project_name"]

        logger.info(f"Analysis complete: {len(report.get('findings', []))} findings")

        # Step 5: Persist
        await save_analysis({
            "id": analysis_id,
            "project_name": project_name,
            "source_type": "github",
            "repo_url": request.url,
            "status": "complete",
            "report": report,
            "findings": report.get("findings", []),
            "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })

        return {
            "analysis_id": analysis_id,
            "status": "complete",
            "project_name": project_name,
        }

    except HTTPException:
        raise
    except Exception as e:
        err = str(e)
        logger.error(f"Analysis failed for {owner}/{repo}: {err}")
        await save_analysis({
            "id": analysis_id,
            "project_name": project_name,
            "source_type": "github",
            "repo_url": request.url,
            "status": "failed",
            "report": None,
            "findings": [],
            "error": err,
            "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })
        raise HTTPException(status_code=500, detail=f"Analysis failed: {err}")


# ─────────────────────────────────────────────────────────────────────────────
# ZIP Upload Route
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/upload")
async def analyze_upload(file: UploadFile = File(...)):
    """Analyze a ZIP archive upload."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided.")

    ext = file.filename.lower().rsplit(".", 1)[-1] if "." in file.filename else ""
    if ext != "zip":
        raise HTTPException(status_code=400, detail="Only ZIP files are supported.")

    analysis_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    project_name = file.filename.replace(".zip", "")

    await save_analysis({
        "id": analysis_id,
        "project_name": project_name,
        "source_type": "upload",
        "repo_url": None,
        "status": "analyzing",
        "report": None,
        "findings": [],
        "created_at": now,
        "updated_at": now,
    })

    try:
        zip_bytes = await file.read()
        if len(zip_bytes) > 50 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File too large (max 50MB).")

        files_dict = _extract_zip(zip_bytes)
        if not files_dict:
            raise HTTPException(status_code=400, detail="ZIP contains no readable source files.")

        files_dict = _filter_files(files_dict)
        report = await analyze_repository(files_dict)

        if report.get("project_name"):
            project_name = report["project_name"]

        await save_analysis({
            "id": analysis_id,
            "project_name": project_name,
            "source_type": "upload",
            "repo_url": None,
            "status": "complete",
            "report": report,
            "findings": report.get("findings", []),
            "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })

        return {"analysis_id": analysis_id, "status": "complete", "project_name": project_name}

    except HTTPException:
        raise
    except Exception as e:
        await save_analysis({
            "id": analysis_id, "project_name": project_name,
            "source_type": "upload", "repo_url": None,
            "status": "failed", "report": None, "findings": [],
            "error": str(e), "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })
        raise HTTPException(status_code=500, detail=f"Upload analysis failed: {str(e)}")


# ─────────────────────────────────────────────────────────────────────────────
# Code Snippet Route
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/code")
async def analyze_code(request: CodeSnippetRequest):
    """Analyze a code snippet."""
    if not request.code.strip():
        raise HTTPException(status_code=400, detail="No code provided.")

    analysis_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    await save_analysis({
        "id": analysis_id,
        "project_name": request.filename,
        "source_type": "code_paste",
        "repo_url": None,
        "status": "analyzing",
        "report": None,
        "findings": [],
        "created_at": now,
        "updated_at": now,
    })

    try:
        files_dict = {request.filename: request.code}
        repo_info = {
            "full_name": request.filename,
            "description": f"Single {request.language} file analysis",
            "language": request.language,
            "stars": 0,
            "license": "",
            "size_kb": len(request.code) // 1024,
        }

        report = await analyze_repository(files_dict, repo_info)
        project_name = report.get("project_name") or request.filename

        await save_analysis({
            "id": analysis_id,
            "project_name": project_name,
            "source_type": "code_paste",
            "repo_url": None,
            "status": "complete",
            "report": report,
            "findings": report.get("findings", []),
            "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })

        return {"analysis_id": analysis_id, "status": "complete", "project_name": project_name}

    except HTTPException:
        raise
    except Exception as e:
        await save_analysis({
            "id": analysis_id, "project_name": request.filename,
            "source_type": "code_paste", "repo_url": None,
            "status": "failed", "report": None, "findings": [],
            "error": str(e), "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })
        raise HTTPException(status_code=500, detail=f"Code analysis failed: {str(e)}")


# ─────────────────────────────────────────────────────────────────────────────
# Analysis Report Retrieval Routes
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/analyses")
async def list_all_analyses():
    """List all stored analyses."""
    analyses = await list_analyses()
    # Strip full report content from list view for performance
    return [
        {
            "id": a["id"],
            "project_name": a["project_name"],
            "source_type": a["source_type"],
            "repo_url": a.get("repo_url"),
            "status": a["status"],
            "created_at": a["created_at"],
            "updated_at": a["updated_at"],
            "error": a.get("error"),
        }
        for a in analyses
    ]


@router.get("/analyses/{analysis_id}")
async def get_analysis_by_id(analysis_id: str):
    """Get a specific analysis by ID."""
    record = await get_analysis(analysis_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
    return record


@router.delete("/analyses/{analysis_id}")
async def delete_analysis_by_id(analysis_id: str):
    """Delete an analysis."""
    deleted = await delete_analysis(analysis_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
    return {"deleted": True}


@router.post("/analyses/{analysis_id}/pdf")
@router.get("/analyses/{analysis_id}/pdf")
async def get_analysis_pdf(analysis_id: str):
    """Generate and return a downloadable PDF report for a stored analysis."""
    record = await get_analysis(analysis_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")

    if record.get("status") != "complete" or not record.get("report"):
        raise HTTPException(status_code=400, detail="Analysis report is not ready or failed.")

    # Combine analysis top-level metadata with report data
    combined = dict(record.get("report") or {})
    combined.setdefault("project_name", record.get("project_name"))
    combined.setdefault("repo_url", record.get("repo_url"))
    combined.setdefault("repository_url", record.get("repo_url"))
    combined.setdefault("created_at", record.get("created_at"))

    try:
        pdf_bytes = generate_analysis_pdf(combined)
    except Exception as exc:
        logger.exception(f"PDF generation failed for analysis {analysis_id}")
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(exc)}")

    raw_name = record.get("project_name") or "report"
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_name).strip("-") or "report"
    filename = f"zyro-report-{safe_name}.pdf"

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
            "Cache-Control": "no-store",
        },
    )


# ─────────────────────────────────────────────────────────────────────────────
# Chat Route (stub — references existing analysis context)
# ─────────────────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    analysis_id: str
    message: str
    history: List[Dict] = []


@router.post("/chat")
async def chat(request: ChatRequest):
    """Chat about an analyzed repository."""
    from app.services.llm_service import llm_service, AllProvidersFailedError

    record = await get_analysis(request.analysis_id)
    if not record:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    report = record.get("report") or {}
    findings = record.get("findings") or []

    findings_summary = ""
    for f in findings[:8]:
        if isinstance(f, dict):
            loc = f" in `{f['file_path']}`" if f.get("file_path") else ""
            if f.get("line_number"):
                loc += f":{f['line_number']}"
            findings_summary += f"- [{f.get('severity','?')}] **{f.get('title','')}**{loc}: {f.get('description','')[:120]}\n"

    system_prompt = f"""\
You are an expert code review assistant. You have analyzed the repository: {record.get('project_name', 'Unknown')}.

ANALYSIS SUMMARY: {report.get('executive_summary', 'Not available')[:500]}

KEY FINDINGS:
{findings_summary or 'No findings recorded.'}

Answer questions about this codebase specifically and provide actionable guidance.
Reference actual file names and line numbers from the analysis when relevant.
"""

    messages = [{"role": "system", "content": system_prompt}]
    for h in request.history[-10:]:
        if isinstance(h, dict) and h.get("role") in ("user", "assistant"):
            messages.append({"role": h["role"], "content": h.get("content", "")})
    messages.append({"role": "user", "content": request.message})

    try:
        resp = await llm_service.chat_completion(messages=messages, temperature=0.5, max_tokens=2000)
        reply = resp.content
    except AllProvidersFailedError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")

    sources = list(dict.fromkeys(
        m.group(1) for m in re.finditer(r"`([^`]+\.[a-zA-Z0-9]+)`", reply)
        if "/" in m.group(1) or "." in m.group(1)
    ))[:5]

    return {"message": reply, "sources": sources}
