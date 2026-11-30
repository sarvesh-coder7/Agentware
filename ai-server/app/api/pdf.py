from __future__ import annotations

from io import BytesIO
import re

from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import StreamingResponse

from app.services.pdf_service import generate_analysis_pdf

router = APIRouter(tags=["PDF"])


@router.post("/generate")
async def generate_pdf(report: dict = Body(...)):
    """
    POST a structured analysis report as JSON.
    Returns an application/pdf response suitable for browser download.
    """
    try:
        pdf_bytes = generate_analysis_pdf(report)
        filename_source = (
            report.get("project_name")
            or report.get("repo_name")
            or report.get("name")
            or "zyro-analysis-report"
        )
        filename = re.sub(r"[^A-Za-z0-9._-]+", "-", str(filename_source)).strip("-")
        filename = (filename or "zyro-analysis-report")[:80] + ".pdf"

        return StreamingResponse(
            BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Content-Length": str(len(pdf_bytes)),
                "Cache-Control": "no-store",
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Keep details in server logs; don't expose internal paths/secrets to clients.
        import logging
        logging.exception("PDF generation failed")
        raise HTTPException(status_code=500, detail="PDF generation failed. Check server logs.") from exc
