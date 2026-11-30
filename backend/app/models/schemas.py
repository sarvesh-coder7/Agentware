from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum
from datetime import datetime
import uuid


class AnalysisStatus(str, Enum):
    pending = "pending"
    analyzing = "analyzing"
    complete = "complete"
    failed = "failed"


class SourceType(str, Enum):
    github = "github"
    upload = "upload"
    code_paste = "code_paste"


class AnalysisRequest(BaseModel):
    github_url: str
    branch: Optional[str] = "main"
    source_type: SourceType = SourceType.github


class CodeAnalysisRequest(BaseModel):
    code: str
    language: str = "python"
    filename: str = "snippet.py"


class Finding(BaseModel):
    title: str
    severity: str  # Critical, High, Medium, Low
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    description: str
    impact: str
    recommendation: str


class TechStack(BaseModel):
    languages: List[str] = []
    frameworks: List[str] = []
    databases: List[str] = []
    tools: List[str] = []


class FileResponsibility(BaseModel):
    file: str
    purpose: str


class Dependency(BaseModel):
    name: str
    version: Optional[str] = None
    concern: Optional[str] = None


class TestResults(BaseModel):
    framework: Optional[str] = None
    status: str = "not_executed"
    note: Optional[str] = None


class ReportSection(BaseModel):
    executive_summary: str = ""
    project_name: str = ""
    project_overview: str = ""
    tech_stack: TechStack = Field(default_factory=TechStack)
    architecture: str = ""
    file_responsibilities: List[FileResponsibility] = []
    code_quality_score: int = 5
    findings: List[Finding] = []
    security_observations: List[str] = []
    performance_observations: List[str] = []
    dependencies: List[Dependency] = []
    test_results: TestResults = Field(default_factory=TestResults)
    positives: List[str] = []
    improvements: List[str] = []
    recommendations: List[str] = []
    conclusion: str = ""


class AnalysisResponse(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_name: str = ""
    source_type: str = "github"
    repo_url: Optional[str] = None
    status: AnalysisStatus = AnalysisStatus.pending
    report: Optional[ReportSection] = None
    findings: List[Finding] = []
    error: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant" | "system"
    content: str


class ChatRequest(BaseModel):
    analysis_id: str
    message: str
    history: List[ChatMessage] = []


class ChatResponse(BaseModel):
    message: str
    sources: List[str] = []


# Alias for consistency
AnalysisReport = ReportSection
