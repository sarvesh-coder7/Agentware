"""DEVFLOW — Reports/Analyses API router"""

from fastapi import APIRouter, HTTPException
from app.core import storage

router = APIRouter()


@router.get("")
@router.get("/")
async def list_analyses():
    """List all analyses (summary view)."""
    analyses = await storage.list_analyses()
    # Return summary without full report content
    result = []
    for a in analyses:
        result.append({
            "id": a["id"],
            "project_name": a.get("project_name", "Unknown"),
            "source_type": a.get("source_type", "unknown"),
            "repo_url": a.get("repo_url"),
            "status": a.get("status"),
            "created_at": a.get("created_at"),
            "updated_at": a.get("updated_at"),
            "has_report": a.get("report") is not None,
        })
    return result


@router.get("/{analysis_id}")
async def get_analysis(analysis_id: str):
    """Get full analysis including report."""
    analysis = await storage.get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


@router.delete("/{analysis_id}")
async def delete_analysis(analysis_id: str):
    """Delete an analysis."""
    analysis = await storage.get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")
    await storage.delete_analysis(analysis_id)
    return {"deleted": True}


@router.post("/{analysis_id}/tests")
async def run_tests(analysis_id: str):
    """
    Run or inspect project tests.
    Strictly follows security requirements: untrusted code is never executed
    directly on the backend without an isolated container sandbox.
    """
    analysis = await storage.get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    report = analysis.get("report") or {}
    test_info = report.get("test_results") or {}
    framework = test_info.get("framework") or "unknown"

    from app.config import settings

    if not settings.ENABLE_CODE_EXECUTION:
        return {
            "status": "not_executed",
            "framework": framework,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "note": "Runtime code execution is disabled for security. Isolated sandbox container is not configured.",
            "execution_allowed": False,
            "recommendation": "To run tests safely, configure an isolated disposable container runner with network disabled.",
        }

    return {
        "status": "not_executed",
        "framework": framework,
        "note": "Container sandbox runner is not available in current host environment. Static analysis only.",
        "execution_allowed": True,
    }
