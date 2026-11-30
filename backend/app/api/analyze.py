import logging
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel

from app.config import settings
from app.core import storage
from app.models.schemas import AnalysisStatus
from app.services import github_service, ingestion_service, ai_service
from app.services.repo_clone_service import (
    clone_and_scan,
    validate_github_url,
)

logger = logging.getLogger("devflow.api")
router = APIRouter()


class GithubAnalysisRequest(BaseModel):
    url: str
    branch: Optional[str] = None


class CodeSnippetRequest(BaseModel):
    code: str
    language: str = "python"
    filename: str = "snippet.py"


# ─────────────────────────────────────────────────────────────────────────────
# GitHub Repository Analysis
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/github")
async def analyze_github(request: GithubAnalysisRequest):
    """
    Analyze a public GitHub repository.

    Strategy (deep-clone first, GitHub API fallback):
    1. Validate the URL is a real GitHub repository path.
    2. Try to clone the repository locally using git for deep inspection.
       - Scan ALL text files recursively.
       - Detect TODOs, potential secrets, language breakdown.
       - Build a rich AI context including folder structure, file content,
         and inspection metadata.
    3. If git is unavailable or clone fails for a network/auth reason,
       fall back to the GitHub REST API path (fetches top-40 files).
    4. Send the structured context to the AI via Astra → Gemini → Groq pipeline.
    5. Persist and return the structured report.
    """
    # ── 1. URL Validation ─────────────────────────────────────────────────────
    clone_url, owner, repo = validate_github_url(request.url)
    if not clone_url:
        raise HTTPException(
            status_code=400,
            detail=(
                "This is not a valid GitHub repository URL. "
                "Please use the format: https://github.com/owner/repo — "
                "profile pages, issue links, file links, and PR links are not supported."
            ),
        )

    analysis_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    project_name = f"{owner}/{repo}"

    # Save initial pending record
    await storage.save_analysis({
        "id": analysis_id,
        "project_name": project_name,
        "source_type": "github",
        "repo_url": request.url,
        "status": AnalysisStatus.analyzing.value,
        "report": None,
        "findings": [],
        "created_at": now,
        "updated_at": now,
    })

    try:
        files_dict: dict
        repo_info: dict

        # ── 2. Deep Clone Path ─────────────────────────────────────────────
        try:
            logger.info(f"Attempting deep clone analysis for {owner}/{repo}")
            files_dict, repo_info, _ = await clone_and_scan(request.url)
            logger.info(
                f"Deep clone succeeded: {len(files_dict)} files ready for AI analysis"
            )

        except (ValueError, RuntimeError) as clone_err:
            err_msg = str(clone_err)
            logger.warning(
                f"Deep clone failed for {owner}/{repo}: {err_msg}. "
                "Falling back to GitHub API path."
            )

            # Surface fatal errors (URL invalid / repo not found) immediately
            if any(kw in err_msg.lower() for kw in [
                "not found", "not publicly", "invalid github", "not a valid"
            ]):
                raise HTTPException(status_code=404, detail=err_msg)

            # ── 3. GitHub API Fallback ─────────────────────────────────────
            logger.info(f"Fetching {owner}/{repo} via GitHub API (fallback)")
            repo_info = await github_service.fetch_repo_info(
                owner, repo, settings.GITHUB_TOKEN
            )

            actual_branch = (
                request.branch
                or repo_info.get("default_branch", "main")
            )

            file_tree = await github_service.fetch_file_tree(
                owner, repo, actual_branch, settings.GITHUB_TOKEN
            )

            if not file_tree:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"No source files found in {owner}/{repo}@{actual_branch}. "
                        "The repository may be empty or contain only binary files."
                    ),
                )

            files_dict = await github_service.fetch_important_files(
                owner, repo, actual_branch,
                token=settings.GITHUB_TOKEN,
                all_files=file_tree,
                max_files=40,
                max_kb_per_file=settings.MAX_FILE_CONTENT_KB,
            )

            if not files_dict:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "No readable source files could be fetched from the repository. "
                        "Check repository permissions and try again."
                    ),
                )

        # ── Filter before AI ──────────────────────────────────────────────
        files_dict = ingestion_service.filter_analysis_files(
            files_dict, settings.MAX_FILE_CONTENT_KB
        )
        logger.info(f"After filter: {len(files_dict)} files for AI analysis")

        if not files_dict:
            raise HTTPException(
                status_code=400,
                detail="No readable source files remained after filtering.",
            )

        # ── 4. AI Analysis ────────────────────────────────────────────────
        logger.info("Running AI analysis (Astra → Gemini → Groq)")
        report = await ai_service.analyze_repository(files_dict, repo_info)
        report_dict = report.model_dump()

        if report.project_name:
            project_name = report.project_name

        logger.info(f"Analysis complete: {len(report.findings)} findings")

        # ── 5. Persist ────────────────────────────────────────────────────
        await storage.save_analysis({
            "id": analysis_id,
            "project_name": project_name,
            "source_type": "github",
            "repo_url": request.url,
            "status": AnalysisStatus.complete.value,
            "report": report_dict,
            "findings": [f.model_dump() for f in report.findings],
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
        err_str = str(e)
        logger.error(f"GitHub analysis failed for {owner}/{repo}: {err_str}")
        await storage.save_analysis({
            "id": analysis_id,
            "project_name": project_name,
            "source_type": "github",
            "repo_url": request.url,
            "status": AnalysisStatus.failed.value,
            "report": None,
            "findings": [],
            "error": err_str,
            "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })
        raise HTTPException(status_code=500, detail=f"Analysis failed: {err_str}")


# ─────────────────────────────────────────────────────────────────────────────
# ZIP Upload Analysis
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/upload")
async def analyze_upload(file: UploadFile = File(...)):
    """Analyze a ZIP archive upload."""
    analysis_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided.")

    ext = file.filename.lower().rsplit(".", 1)[-1] if "." in file.filename else ""
    if ext not in {"zip"}:
        raise HTTPException(status_code=400, detail="Only ZIP files are supported.")

    await storage.save_analysis({
        "id": analysis_id,
        "project_name": file.filename.replace(".zip", ""),
        "source_type": "upload",
        "repo_url": None,
        "status": AnalysisStatus.analyzing.value,
        "report": None,
        "findings": [],
        "created_at": now,
        "updated_at": now,
    })

    try:
        zip_bytes = await file.read()
        max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
        if len(zip_bytes) > max_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"File too large. Maximum size is {settings.MAX_UPLOAD_MB}MB.",
            )

        files_dict = ingestion_service.extract_zip(zip_bytes, settings.MAX_UPLOAD_MB)
        if not files_dict:
            raise HTTPException(status_code=400, detail="ZIP contains no readable source files.")

        files_dict = ingestion_service.filter_analysis_files(files_dict, settings.MAX_FILE_CONTENT_KB)

        project_name = file.filename.replace(".zip", "")

        report = await ai_service.analyze_repository(files_dict)
        report_dict = report.model_dump()
        if report.project_name:
            project_name = report.project_name

        await storage.save_analysis({
            "id": analysis_id,
            "project_name": project_name,
            "source_type": "upload",
            "repo_url": None,
            "status": AnalysisStatus.complete.value,
            "report": report_dict,
            "findings": [f.model_dump() for f in report.findings],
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
        await storage.save_analysis({
            "id": analysis_id,
            "project_name": file.filename.replace(".zip", "") if file.filename else "unknown",
            "source_type": "upload",
            "repo_url": None,
            "status": AnalysisStatus.failed.value,
            "report": None,
            "findings": [],
            "error": str(e),
            "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })
        raise HTTPException(status_code=500, detail=f"Upload analysis failed: {str(e)}")


# ─────────────────────────────────────────────────────────────────────────────
# Code Snippet Analysis
# ─────────────────────────────────────────────────────────────────────────────

@router.post("/code")
async def analyze_code(request: CodeSnippetRequest):
    """Analyze a code snippet."""
    analysis_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    await storage.save_analysis({
        "id": analysis_id,
        "project_name": request.filename,
        "source_type": "code_paste",
        "repo_url": None,
        "status": AnalysisStatus.analyzing.value,
        "report": None,
        "findings": [],
        "created_at": now,
        "updated_at": now,
    })

    try:
        report = await ai_service.analyze_code(request.code, request.language, request.filename)
        report_dict = report.model_dump()
        project_name = report.project_name or request.filename

        await storage.save_analysis({
            "id": analysis_id,
            "project_name": project_name,
            "source_type": "code_paste",
            "repo_url": None,
            "status": AnalysisStatus.complete.value,
            "report": report_dict,
            "findings": [f.model_dump() for f in report.findings],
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
        await storage.save_analysis({
            "id": analysis_id,
            "project_name": request.filename,
            "source_type": "code_paste",
            "repo_url": None,
            "status": AnalysisStatus.failed.value,
            "report": None,
            "findings": [],
            "error": str(e),
            "created_at": now,
            "updated_at": datetime.utcnow().isoformat(),
        })
        raise HTTPException(status_code=500, detail=f"Code analysis failed: {str(e)}")
