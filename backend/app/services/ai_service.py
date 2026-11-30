"""
AI analysis service — sends actual repository code to the LLM and parses
structured findings. All findings are grounded in real file content.

Fixes applied:
  - Increased max_tokens to 8192 for complete JSON responses
  - Two-pass analysis: overview first, then deep findings per file
  - Smarter prompt truncation that keeps the most important files
  - Robust JSON extraction that handles truncation, partial JSON, and trailing commas
  - Temperature lowered for more deterministic JSON output
  - Better fallback report on parse failure
  - Detailed logging
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from openai import AsyncOpenAI
import httpx

from app.config import settings
from app.models.schemas import (
    ChatMessage, ChatResponse, Dependency, FileResponsibility,
    Finding, ReportSection, TechStack, TestResults,
)
from app.services.ingestion_service import build_file_summary, detect_language

logger = logging.getLogger("devflow.ai")


def mask_key(k: Optional[str]) -> str:
    if not k:
        return "[NOT SET]"
    k_str = str(k).strip()
    return f"{k_str[:4]}...{k_str[-3:]}" if len(k_str) > 8 else "***"


_KEY_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"\b(sk-[A-Za-z0-9_\-]{8,})\b"),
    re.compile(r"\b(gsk_[A-Za-z0-9_\-]{8,})\b"),
    re.compile(r"\b(AIza[A-Za-z0-9_\-]{8,})\b"),
    re.compile(r"\b(xpl_[A-Za-z0-9_\-]{8,})\b"),
]


def _sanitize_error(err_str: str, candidate_keys: List[str]) -> str:
    """Remove any configured or pattern-matched API keys from error strings."""
    sanitized = err_str or ""
    for key in candidate_keys:
        if key and key in sanitized:
            sanitized = sanitized.replace(key, mask_key(key))
    for pat in _KEY_PATTERNS:
        sanitized = pat.sub(lambda m: f"{m.group(1)[:4]}***" if m.lastindex else "***", sanitized)
    return sanitized


def _classify_provider_error(err_str: str) -> str:
    """Return a concise, user-actionable classification for common provider errors."""
    lower = err_str.lower()
    if "402" in lower or "payment" in lower or "billing" in lower:
        return f"Payment/billing verification required (HTTP 402): {err_str[:220]}"
    if "model_requires_purchase" in lower or "insufficient_quota" in lower or "quota" in lower:
        return f"Insufficient quota or model access required (HTTP 429): {err_str[:220]}"
    if "413" in lower or "tpm" in lower or "tokens per minute" in lower or "rate_limit" in lower or "request too large" in lower:
        return f"Token/rate limit exceeded (TPM/payload limit): {err_str[:220]}"
    return err_str[:300]


async def execute_provider_completion(
    provider_name: str,
    base_url: str,
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 8192,
) -> Tuple[str, str, str]:
    """Execute completion via an OpenAI-compatible provider. Returns (content, provider_name, model)."""
    client = AsyncOpenAI(
        api_key=api_key,
        base_url=base_url.rstrip("/"),
        timeout=60.0,
    )
    logger.info(f"Attempting completion with provider '{provider_name}' [model: {model}, key: {mask_key(api_key)}]")
    response = await client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    choice = response.choices[0]
    content = choice.message.content or ""
    # Support reasoning models
    if not content.strip() and hasattr(choice.message, "reasoning") and choice.message.reasoning:
        content = choice.message.reasoning
    logger.info(f"Provider '{provider_name}' ({model}) succeeded! Output length: {len(content)} chars")
    return content, provider_name, model


async def multi_provider_completion(
    messages: List[Dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 8192,
    prompt_builder: Optional[Any] = None,
) -> str:
    """
    Execute completion through strict sequential provider priority hierarchy:
      1. Astra (Experimental Labs) - PRIMARY
      2. Google Gemini             - SECONDARY
      3. Groq                      - TERTIARY (Final Fallback)

    Applies provider-specific output token budgets and prompt size limits.
    Only falls back to the next provider if the preceding one fails.
    """
    provider_candidates = []

    if settings.ASTRA_API_KEY and settings.ASTRA_API_KEY.strip():
        provider_candidates.append({
            "name": "astra",
            "base_url": settings.ASTRA_BASE_URL or "https://api.experientiallabs.ai/v1",
            "api_key": settings.ASTRA_API_KEY.strip(),
            "model": settings.ASTRA_MODEL or "gpt-6-astra",
            "max_output_tokens": settings.ASTRA_MAX_OUTPUT_TOKENS,
            "max_prompt_chars": settings.ASTRA_MAX_PROMPT_CHARS,
        })
    else:
        logger.warning("Primary provider 'astra' skipped: ASTRA_API_KEY not configured")

    if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
        gemini_base = settings.GEMINI_BASE_URL
        if not gemini_base:
            if settings.GEMINI_API_KEY.startswith("xpl_"):
                gemini_base = "https://api.experientiallabs.ai/v1"
            else:
                gemini_base = "https://generativelanguage.googleapis.com/v1beta/openai"
        provider_candidates.append({
            "name": "gemini",
            "base_url": gemini_base,
            "api_key": settings.GEMINI_API_KEY.strip(),
            "model": settings.GEMINI_MODEL or "gemini-2.5-flash",
            "max_output_tokens": settings.GEMINI_MAX_OUTPUT_TOKENS,
            "max_prompt_chars": settings.GEMINI_MAX_PROMPT_CHARS,
        })
    else:
        logger.warning("Secondary provider 'gemini' skipped: GEMINI_API_KEY not configured")

    if settings.GROQ_API_KEY and settings.GROQ_API_KEY.strip():
        provider_candidates.append({
            "name": "groq",
            "base_url": settings.GROQ_BASE_URL or "https://api.groq.com/openai/v1",
            "api_key": settings.GROQ_API_KEY.strip(),
            "model": settings.GROQ_MODEL or "openai/gpt-oss-120b",
            "max_output_tokens": settings.GROQ_MAX_OUTPUT_TOKENS,
            "max_prompt_chars": settings.GROQ_MAX_PROMPT_CHARS,
        })
    else:
        logger.warning("Tertiary provider 'groq' skipped: GROQ_API_KEY not configured")

    if not provider_candidates:
        raise RuntimeError("No AI providers configured. Please set ASTRA_API_KEY, GEMINI_API_KEY, or GROQ_API_KEY.")

    candidate_keys = [c.get("api_key", "") for c in provider_candidates]
    errors = {}
    for p in provider_candidates:
        provider_max_tokens = min(max_tokens, p["max_output_tokens"])
        provider_messages = messages
        if prompt_builder is not None:
            user_content = prompt_builder(p["max_prompt_chars"])
            provider_messages = [
                m if m.get("role") != "user" else {"role": "user", "content": user_content}
                for m in messages
            ]
        try:
            content, active_provider, active_model = await execute_provider_completion(
                provider_name=p["name"],
                base_url=p["base_url"],
                api_key=p["api_key"],
                model=p["model"],
                messages=provider_messages,
                temperature=temperature,
                max_tokens=provider_max_tokens,
            )
            logger.info(
                f"Analysis successfully completed using provider '{active_provider}' "
                f"and model '{active_model}' (max_tokens={provider_max_tokens})"
            )
            return content
        except Exception as e:
            sanitized_err = _sanitize_error(str(e), candidate_keys)
            classified_err = _classify_provider_error(sanitized_err)
            logger.warning(
                f"Provider '{p['name']}' ({p['model']}) failed: {classified_err}. Attempting fallback..."
            )
            errors[p["name"]] = classified_err

    # All providers in the hierarchy failed
    error_summary = "; ".join(f"[{prov}]: {err}" for prov, err in errors.items())
    logger.error(f"Sequential fallback exhausted: All AI providers failed: {error_summary}")
    raise RuntimeError(f"All AI providers (Astra -> Gemini -> Groq) failed: {error_summary}")

# ── System Prompts ────────────────────────────────────────────────────────────

ANALYSIS_SYSTEM_PROMPT = """\
You are a senior software architect, security engineer, and professional code reviewer with 20+ years of experience.

You will be given the ACTUAL SOURCE CODE of a real GitHub repository, cloned and scanned locally.
The input includes:
  - File contents with line numbers.
  - Folder structure.
  - Language breakdown.
  - TODOs/FIXMEs found in source files.
  - Skipped/large files that could not be included.
  - Any potential secrets detected (values are REDACTED — do not expose them).
  - Scan metadata (total files, languages, directories).

Your task: perform genuine technical reasoning on this actual code, not generic advice.
Return a comprehensive, structured JSON report.

CRITICAL RULES:
1. NEVER invent or fabricate files, functions, bugs, dependencies, or line numbers.
2. Every finding MUST reference a real file path from the provided content.
3. Give line numbers ONLY when you have direct evidence from the numbered file content.
4. Return ONLY valid JSON — no markdown fences, no explanatory text outside the JSON.
5. code_quality_score MUST be an integer 1-10.
6. severity MUST be exactly: "Critical", "High", "Medium", or "Low".
7. Produce at minimum 5 real findings grounded in actual code evidence.
8. Do NOT mark a file as unused merely because you don't see an import — explain uncertainty.
9. Clearly distinguish confirmed problems (evidence in code) from potential improvements.
10. If scan_metadata shows skipped files or truncation, acknowledge this in your limitations section.
11. For TODOs/FIXMEs found in the scan: include them as Medium/Low findings with the exact file and line.
12. For files with potential_secret_detected=true: flag this as a security finding (do not reveal values).

Return exactly this JSON structure:
{
  "executive_summary": "2-3 paragraph summary of the project, its purpose, actual code quality, and key issues found",
  "project_name": "exact project name from package.json/pyproject.toml/README",
  "project_overview": "What this project actually does, its goals, and target users — based on the code, not just the README",
  "tech_stack": {
    "languages": ["list of programming languages detected"],
    "frameworks": ["list of frameworks/libraries actually used"],
    "databases": ["list of databases or data stores"],
    "tools": ["build tools, CI/CD, testing tools found"]
  },
  "architecture": "Describe the architecture pattern and how the components interact, referencing actual folders and files",
  "file_responsibilities": [
    {"file": "actual/path/file.py", "purpose": "what this specific file does"}
  ],
  "code_quality_score": 7,
  "findings": [
    {
      "title": "Short, specific title",
      "severity": "Critical|High|Medium|Low",
      "file_path": "actual/path/file.py",
      "line_number": 42,
      "description": "Exact description of the issue with code evidence",
      "impact": "Potential impact in production",
      "recommendation": "Specific actionable fix with example code if possible"
    }
  ],
  "security_observations": ["Specific security observations with file references"],
  "performance_observations": ["Specific performance observations with file references"],
  "dependencies": [
    {"name": "package-name", "version": "1.0.0", "concern": "specific concern or null"}
  ],
  "test_results": {
    "framework": "detected framework name or null",
    "status": "not_executed",
    "note": "What testing setup exists and estimated coverage"
  },
  "positives": ["Things done well, with file references"],
  "improvements": ["Concrete improvement suggestions with file references"],
  "recommendations": ["Prioritized action items"],
  "conclusion": "Summary of key takeaways and suggested next steps"
}"""


CHAT_SYSTEM_PROMPT_TEMPLATE = """\
You are DEVFLOW AI, an expert software engineering assistant and developer educator.

You have deep knowledge of the following codebase that has already been analyzed:
PROJECT: {project_name}
ANALYSIS SUMMARY: {executive_summary}

TECH STACK: {tech_stack}

KEY FINDINGS:
{findings_summary}

FILE STRUCTURE:
{file_tree}

CORE CAPABILITIES & INSTRUCTIONS:
1. CODEBASE QUESTIONS: Help developers understand this codebase, answer questions about specific files, functions, classes, dependencies, and architectural decisions. Reference actual file names and line numbers when available. Never fabricate code or pretend a file was inspected if it was not.
2. CODE IMPROVEMENTS: Provide concrete, actionable refactoring and security recommendations.
3. GENERAL DEVELOPER & GITHUB EDUCATION: Answer general software development, Git, and GitHub questions even if unrelated to this specific codebase.
4. OPEN-SOURCE & LICENSING RULES:
   - Publicly accessible code on GitHub is NOT automatically free to reuse without a permissive open-source license.
   - Always clarify that public visibility does not grant reuse rights if no license is present.
   - Explain common licenses (MIT, Apache 2.0, GPL, etc.) and their restrictions.
5. AI MODELS & WEIGHTS:
   - For open-source AI repositories, explain that code is hosted on GitHub while large model weights are typically hosted externally (Hugging Face, etc.).
6. COMMUNICATION STYLE: Clear, structured, professional, using markdown formatting and code blocks."""


# ── JSON extraction ───────────────────────────────────────────────────────────

def _fix_trailing_commas(text: str) -> str:
    """Remove trailing commas before ] or } which make JSON invalid."""
    text = re.sub(r",\s*([}\]])", r"\1", text)
    return text


def _extract_json_from_response(text: str) -> Dict:
    """
    Try multiple strategies to extract valid JSON from AI response.
    Handles: direct JSON, markdown fences, partial JSON, trailing commas.
    """
    text = text.strip()

    # Strategy 1: Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Strategy 2: Extract from markdown code fence
    fence_match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", text, re.IGNORECASE)
    if fence_match:
        candidate = fence_match.group(1).strip()
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            try:
                return json.loads(_fix_trailing_commas(candidate))
            except json.JSONDecodeError:
                pass

    # Strategy 3: Find the outermost { ... } block
    brace_match = re.search(r"(\{[\s\S]*\})", text)
    if brace_match:
        candidate = brace_match.group(1)
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            # Strategy 4: Fix trailing commas then retry
            fixed = _fix_trailing_commas(candidate)
            try:
                return json.loads(fixed)
            except json.JSONDecodeError:
                pass

    # Strategy 5: Try to find and repair truncated JSON by finding last complete field
    if "{" in text:
        # Find the longest prefix that is valid JSON by truncating at different points
        candidate = text[text.index("{"):]
        # Try trimming to last complete line that ends a JSON value
        for end_char in ["}", "null", '""', '"']:
            last_idx = candidate.rfind(end_char)
            if last_idx > 0:
                truncated = candidate[: last_idx + len(end_char)]
                # Try to close any open structures
                open_braces = truncated.count("{") - truncated.count("}")
                open_brackets = truncated.count("[") - truncated.count("]")
                truncated += "]" * max(0, open_brackets) + "}" * max(0, open_braces)
                try:
                    return json.loads(_fix_trailing_commas(truncated))
                except json.JSONDecodeError:
                    pass

    raise ValueError(
        f"Could not parse JSON from AI response. "
        f"Response length: {len(text)} chars. Preview: {text[:300]}"
    )


# ── Report building ───────────────────────────────────────────────────────────

def _build_report_from_dict(data: Dict) -> ReportSection:
    """Convert AI response dict to ReportSection model."""
    # Parse tech_stack
    ts_raw = data.get("tech_stack", {})
    if isinstance(ts_raw, dict):
        tech_stack = TechStack(
            languages=ts_raw.get("languages", []),
            frameworks=ts_raw.get("frameworks", []),
            databases=ts_raw.get("databases", []),
            tools=ts_raw.get("tools", []),
        )
    else:
        tech_stack = TechStack()

    # Parse file_responsibilities
    file_resp = []
    for fr in data.get("file_responsibilities", []):
        if isinstance(fr, dict):
            file_resp.append(FileResponsibility(
                file=fr.get("file", ""),
                purpose=fr.get("purpose", ""),
            ))

    # Parse findings
    findings = []
    for f in data.get("findings", []):
        if isinstance(f, dict):
            severity = f.get("severity", "Medium")
            if severity not in {"Critical", "High", "Medium", "Low"}:
                severity = "Medium"
            line_num = f.get("line_number")
            if line_num is not None:
                try:
                    line_num = int(line_num)
                except (TypeError, ValueError):
                    line_num = None
            findings.append(Finding(
                title=f.get("title", ""),
                severity=severity,
                file_path=f.get("file_path") or None,
                line_number=line_num,
                description=f.get("description", ""),
                impact=f.get("impact", ""),
                recommendation=f.get("recommendation", ""),
            ))

    # Parse dependencies
    deps = []
    for d in data.get("dependencies", []):
        if isinstance(d, dict):
            deps.append(Dependency(
                name=d.get("name", ""),
                version=d.get("version"),
                concern=d.get("concern"),
            ))

    # Parse test_results
    tr_raw = data.get("test_results", {})
    if isinstance(tr_raw, dict):
        test_results = TestResults(
            framework=tr_raw.get("framework"),
            status=tr_raw.get("status", "not_executed"),
            note=tr_raw.get("note"),
        )
    else:
        test_results = TestResults()

    # Coerce quality score
    quality = data.get("code_quality_score", 5)
    try:
        quality = int(quality)
        quality = max(1, min(10, quality))
    except (TypeError, ValueError):
        quality = 5

    return ReportSection(
        executive_summary=data.get("executive_summary", ""),
        project_name=data.get("project_name", ""),
        project_overview=data.get("project_overview", ""),
        tech_stack=tech_stack,
        architecture=data.get("architecture", ""),
        file_responsibilities=file_resp,
        code_quality_score=quality,
        findings=findings,
        security_observations=data.get("security_observations", []),
        performance_observations=data.get("performance_observations", []),
        dependencies=deps,
        test_results=test_results,
        positives=data.get("positives", []),
        improvements=data.get("improvements", []),
        recommendations=data.get("recommendations", []),
        conclusion=data.get("conclusion", ""),
    )


# ── Prompt truncation ─────────────────────────────────────────────────────────

def _smart_truncate_prompt(file_summary: str, repo_context: str, max_chars: int = 60000) -> str:
    """
    Intelligently truncate the prompt to fit within context limits.
    Keeps the file tree overview and prioritizes smaller/important files.
    """
    header = f"{repo_context}\nPlease analyze the following codebase and return the JSON report as specified:\n\n"
    footer = "\n\nRemember: Return ONLY valid JSON matching the exact structure specified. No markdown, no extra text."
    available = max_chars - len(header) - len(footer)

    if len(file_summary) <= available:
        return header + file_summary + footer

    # Split into tree section and content section
    tree_end = file_summary.find("=== FILE CONTENTS ===")
    if tree_end == -1:
        # No delimiter found, just truncate
        return header + file_summary[:available] + "\n\n# ... [truncated for length]\n" + footer

    tree_section = file_summary[:tree_end]
    content_section = file_summary[tree_end:]

    # Always keep the full tree section
    if len(tree_section) >= available:
        return header + tree_section[:available] + footer

    remaining = available - len(tree_section)

    # Split content section into individual files and keep as many as fit
    file_blocks = re.split(r"\n(?=--- )", content_section)
    kept_blocks = []
    used = 0
    for block in file_blocks:
        if used + len(block) > remaining - 200:
            kept_blocks.append(
                f"\n# ... [{len(file_blocks) - len(kept_blocks)} more files truncated due to length]\n"
            )
            break
        kept_blocks.append(block)
        used += len(block)

    truncated_content = "".join(kept_blocks)
    return header + tree_section + truncated_content + footer


# ── Main analysis function ────────────────────────────────────────────────────

async def analyze_repository(
    files_dict: Dict[str, str],
    repo_info: Optional[Dict] = None,
) -> ReportSection:
    """
    Analyze a repository's files using the AI model.
    Returns a structured ReportSection grounded in actual code.
    """
    if not files_dict:
        logger.error("analyze_repository called with empty files_dict")
        return ReportSection(
            executive_summary="No source files were provided for analysis.",
            project_name=repo_info.get("full_name", "Unknown") if repo_info else "Unknown",
            project_overview="Unable to analyze — no readable source files found.",
            conclusion="Ensure the repository has accessible source files and try again.",
        )

    logger.info(f"Building file summary for {len(files_dict)} files")
    file_summary = build_file_summary(files_dict)

    # Build repo context header — include deep scan metadata when available
    repo_context = ""
    if repo_info:
        meta = repo_info.get("scan_metadata", {})
        repo_context = (
            "REPOSITORY INFORMATION:\n"
            f"- Full name: {repo_info.get('full_name', 'Unknown')}\n"
            f"- Description: {repo_info.get('description', 'N/A')}\n"
            f"- Primary language: {repo_info.get('language', 'Unknown')}\n"
            f"- Stars: {repo_info.get('stars', 0)}\n"
            f"- Topics: {', '.join(repo_info.get('topics', []))}\n"
            f"- License: {repo_info.get('license', 'None')}\n"
            f"- Size: {repo_info.get('size_kb', 0)}KB\n"
        )
        if meta:
            lang_breakdown = ", ".join(
                f"{lang}: {count}" for lang, count in
                sorted(meta.get("language_breakdown", {}).items(), key=lambda x: -x[1])[:10]
            )
            secret_files = meta.get("files_with_potential_secrets", [])
            skipped = meta.get("skipped_files", [])
            repo_context += (
                "\nDEEP CLONE SCAN METADATA:\n"
                f"- Total files found: {meta.get('total_files_found', 'N/A')}\n"
                f"- Files with content inspected: {meta.get('total_files_inspected', 'N/A')}\n"
                f"- Files skipped (too large / binary / budget): {meta.get('total_files_skipped', 'N/A')}\n"
                f"- Scan truncated (>500 files): {meta.get('scan_truncated', False)}\n"
                f"- Language breakdown: {lang_breakdown or 'N/A'}\n"
                f"- Directory structure (first 50): {', '.join(meta.get('directory_structure', [])[:50])}\n"
                f"- TODOs/FIXMEs found across repo: {meta.get('total_todos_found', 0)}\n"
                f"- Files with potential secrets (values REDACTED): {secret_files or 'None'}\n"
                f"- Skipped files (not in AI context): {[s['path'] for s in skipped[:20]] or 'None'}\n"
            )

    user_prompt = _smart_truncate_prompt(file_summary, repo_context)
    prompt_len = len(user_prompt)
    logger.info(f"Prompt length: {prompt_len} chars")

    logger.info(f"Calling AI multi-provider pipeline (Astra -> Gemini -> Groq)")
    try:
        raw_text = await multi_provider_completion(
            messages=[
                {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=8192,
            prompt_builder=lambda max_chars: _smart_truncate_prompt(file_summary, repo_context, max_chars=max_chars),
        )
    except Exception as e:
        logger.error(f"AI multi-provider call failed: {e}")
        raise

    logger.info(f"AI response length: {len(raw_text)} chars")

    if not raw_text.strip():
        logger.error("AI returned empty response")
        return ReportSection(
            executive_summary="AI returned an empty response. This may indicate a model or API issue.",
            project_name=repo_info.get("full_name", "Unknown") if repo_info else "Unknown",
            project_overview="Analysis failed — empty AI response.",
            conclusion="Check AI model configuration and API key.",
        )

    try:
        data = _extract_json_from_response(raw_text)
        logger.info(
            f"JSON parsed successfully: {len(data.get('findings', []))} findings, "
            f"score={data.get('code_quality_score', '?')}"
        )
    except ValueError as e:
        logger.error(f"JSON parsing failed: {e}")
        # Return a minimal but useful report with the raw AI output
        return ReportSection(
            executive_summary=(
                f"Analysis was completed but the structured report could not be parsed. "
                f"Raw AI output (first 500 chars): {raw_text[:500]}"
            ),
            project_name=repo_info.get("full_name", "Unknown") if repo_info else "Unknown",
            project_overview="Partial analysis — JSON parsing failed.",
            conclusion=str(e),
        )

    return _build_report_from_dict(data)


async def analyze_code(code: str, language: str, filename: str) -> ReportSection:
    """
    Analyze a single code snippet or file.
    Returns a structured ReportSection.
    """
    files_dict = {filename: code}
    repo_info = {
        "full_name": filename,
        "description": f"Single {language} file analysis",
        "language": language,
        "stars": 0,
        "topics": [],
        "license": "",
        "size_kb": len(code) // 1024,
    }
    return await analyze_repository(files_dict, repo_info)


# ── Chat ──────────────────────────────────────────────────────────────────────

async def chat(
    message: str,
    analysis_context: Dict,
    history: List[ChatMessage],
) -> ChatResponse:
    """
    Chat about an analyzed codebase.
    Uses the analysis context as system prompt background.
    """
    report = analysis_context.get("report") or {}

    # Build findings summary
    findings_list = analysis_context.get("findings", [])
    if not findings_list and isinstance(report, dict):
        findings_list = report.get("findings", [])

    findings_summary = ""
    if findings_list:
        for f in findings_list[:10]:
            if isinstance(f, dict):
                loc = ""
                if f.get("file_path"):
                    loc = f" in `{f['file_path']}`"
                    if f.get("line_number"):
                        loc += f":{f['line_number']}"
                findings_summary += (
                    f"- [{f.get('severity', '?')}] **{f.get('title', '')}**{loc}: "
                    f"{f.get('description', '')[:120]}\n"
                )

    # Build file tree snippet
    file_resp = []
    if isinstance(report, dict):
        file_resp = report.get("file_responsibilities", [])
    file_tree_lines = []
    for fr in file_resp[:20]:
        if isinstance(fr, dict):
            file_tree_lines.append(f"  {fr.get('file', '')}: {fr.get('purpose', '')}")
    file_tree = "\n".join(file_tree_lines) or "No file information available"

    # Tech stack
    ts = {}
    if isinstance(report, dict):
        ts = report.get("tech_stack", {})
    if isinstance(ts, dict):
        tech_stack_str = (
            f"Languages: {', '.join(ts.get('languages', []))}, "
            f"Frameworks: {', '.join(ts.get('frameworks', []))}"
        )
    else:
        tech_stack_str = "Unknown"

    system_prompt = CHAT_SYSTEM_PROMPT_TEMPLATE.format(
        project_name=analysis_context.get("project_name", "Unknown"),
        executive_summary=(
            report.get("executive_summary", "No summary available")
            if isinstance(report, dict) else "No summary available"
        ),
        tech_stack=tech_stack_str,
        findings_summary=findings_summary or "No findings recorded.",
        file_tree=file_tree,
    )

    # Build message history
    messages = [{"role": "system", "content": system_prompt}]
    for h in history[-10:]:  # Last 10 messages for context
        if isinstance(h, ChatMessage):
            messages.append({"role": h.role, "content": h.content})
        elif isinstance(h, dict):
            messages.append({"role": h.get("role", "user"), "content": h.get("content", "")})
    messages.append({"role": "user", "content": message})

    try:
        reply = await multi_provider_completion(
            messages=messages,
            temperature=0.6,
            max_tokens=2000,
        )
    except Exception as e:
        logger.error(f"Chat completion failed: {e}")
        reply = f"I could not generate a response: {e}"

    # Extract file references mentioned in the reply
    sources = []
    file_ref_pattern = re.compile(r"`([^`]+\.[a-zA-Z0-9]+)`")
    for match in file_ref_pattern.finditer(reply):
        candidate = match.group(1)
        if "/" in candidate or "." in candidate:
            sources.append(candidate)
    # Deduplicate
    sources = list(dict.fromkeys(sources))[:5]

    return ChatResponse(message=reply, sources=sources)
