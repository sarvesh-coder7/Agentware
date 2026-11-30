"""DEVFLOW — PDF generation API router"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
import io

from app.core import storage
from app.services import pdf_service

router = APIRouter()


@router.post("/{analysis_id}/pdf")
async def generate_pdf(analysis_id: str):
    """Generate and return a PDF report for an analysis."""
    analysis = await storage.get_analysis(analysis_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    if analysis.get("status") != "complete" or not analysis.get("report"):
        raise HTTPException(status_code=400, detail="Analysis report is not ready yet")

    try:
        pdf_bytes = pdf_service.generate_pdf(analysis)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")

    name = analysis.get("project_name", "report").replace(" ", "-").lower()
    filename = f"devflow-report-{name}.pdf"

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
