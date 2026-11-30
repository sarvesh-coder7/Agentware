"""
AI Analysis Service for the Agentware AI Server.

Accepts a files_dict (path → content) and optional repo_info,
builds a structured prompt, calls the existing llm_service with
Astra → Gemini → Groq fallback, and returns a parsed ReportSection.
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional

from app.services.llm_service import llm_service, AllProvidersFailedError

logger = logging.getLogger("agentware.ai_analysis")


# ─────────────────────────────────────────────────────────────────────────────
# System Prompt
# ─────────────────────────────────────────────────────────────────────────────

ANALYSIS_SYSTEM_PROMPT = """\
You are a senior software architect, security engineer, and professional code reviewer with 20+ years of experience.

You will be given the ACTUAL SOURCE CODE of a real GitHub repository, cloned and scanned locally.
The input includes file contents with line numbers, folder structure, language breakdown, TODOs/FIXMEs, \
skipped/large files, potential secrets detected (values REDACTED), and scan metadata.

Your task: perform genuine technical reasoning on this actual code — not generic advice.

CRITICAL RULES:
1. NEVER invent files, functions, bugs, dependencies, or line numbers that do not exist in the provided data.
2. Every finding MUST reference a real file path from the provided content.
3. Give line numbers ONLY when you have direct evidence from the numbered file content.
4. Return ONLY valid JSON — no markdown fences, no explanatory text outside the JSON.
5. code_quality_score MUST be an integer 1-10.
6. severity MUST be exactly: "Critical", "High", "Medium", or "Low".
7. Produce at minimum 5 real findings grounded in actual code evidence.
8. Do NOT mark a file as unused merely because you don't see an import — explain uncertainty.
9. Clearly distinguish confirmed problems (evidence in code) from potential improvements.
10. If scan_metadata shows skipped files or truncation, acknowledge this in limitations.
11. For TODOs/FIXMEs found in the scan: include them as Medium/Low findings with exact file and line.
12. For files with potential_secret_detected=true: flag this as a Critical/High security finding \
(do NOT reveal redacted values).

Return exactly this JSON structure (no extra keys, no markdown):
{
  "executive_summary": "2-3 paragraph summary of project purpose, actual code quality, and key issues found",
  "project_name": "exact project name from package.json/pyproject.toml/README or owner/repo",
  "project_overview": "What this project does, its goals, and target users — based on actual code",
  "tech_stack": {
    "languages": ["list of programming languages detected"],
    "frameworks": ["list of frameworks/libraries actually used"],
    "databases": ["list of databases or data stores"],
    "tools": ["build tools, CI/CD, testing tools found"]
  },
  "architecture": "Describe the architecture pattern and how components interact, referencing actual folders/files",
  "file_responsibilities": [
    {"file": "actual/path/file.py", "purpose": "what this specific file does"}
  ],
  "code_quality_score": 7,
  "findings": [
    {
      "title": "Short specific title",
      "severity": "Critical|High|Medium|Low",
      "file_path": "actual/path/file.py",
      "line_number": 42,
      "description": "Exact description with code evidence",
      "impact": "Potential impact in production",
      "recommendation": "Specific actionable fix"
    }
  ],
  "security_observations": ["Specific security observations with file references"],
  "performance_observations": ["Specific performance observations with file references"],
  "dependencies": [
    {"name": "package-name", "version": "1.0.0", "concern": "specific concern or null"}
  ],
  "test_results": {
    "framework": "detected framework or null",
    "status": "not_executed",
    "note": "What testing setup exists and estimated coverage"
  },
  "positives": ["Things done well, with file references"],
  "improvements": ["Concrete improvement suggestions with file references"],
  "recommendations": ["Prioritized action items"],
  "conclusion": "Summary of key takeaways and suggested next steps"
}"""


# ─────────────────────────────────────────────────────────────────────────────
# File Summary Builder
# ─────────────────────────────────────────────────────────────────────────────

def _build_file_summary(files_dict: Dict[str, str]) -> str:
    """Build a structured prompt section with file tree and numbered file contents."""
    lines = ["=== CODEBASE FILE TREE ==="]
    total_chars = 0
    for path in sorted(files_dict.keys()):
        size = len(files_dict[path])
        total_chars += size
        file_lines = files_dict[path].count("\n") + 1
        lines.append(f"  {path}  [{file_lines} lines, {size} chars]")

    lines.append(f"\nTotal: {len(files_dict)} files, {total_chars:,} chars")
    lines.append("\n=== FILE CONTENTS ===")

    for path, content in sorted(files_dict.items()):
        lines.append(f"\n--- {path} ---")
        for i, line in enumerate(content.splitlines(), 1):
            lines.append(f"{i:4d} | {line}")
        lines.append(f"--- end {path} ---")

    return "\n".join(lines)


def _smart_truncate(file_summary: str, repo_context: str, max_chars: int = 18_000) -> str:
    header = f"{repo_context}\nAnalyze the following codebase and return the JSON report:\n\n"
    footer = "\n\nReturn ONLY valid JSON matching the exact structure specified. No markdown, no extra text."
    available = max_chars - len(header) - len(footer)

    if len(file_summary) <= available:
        return header + file_summary + footer

    tree_end = file_summary.find("=== FILE CONTENTS ===")
    if tree_end == -1:
        return header + file_summary[:available] + "\n# [truncated]\n" + footer

    tree_section = file_summary[:tree_end]
    content_section = file_summary[tree_end:]

    if len(tree_section) >= available:
        return header + tree_section[:available] + footer

    remaining = available - len(tree_section)
    file_blocks = re.split(r"\n(?=--- )", content_section)
    kept, used = [], 0
    for block in file_blocks:
        if used + len(block) > remaining - 200:
            kept.append(f"\n# [{len(file_blocks) - len(kept)} more files truncated due to context limit]\n")
            break
        kept.append(block)
        used += len(block)

    return header + tree_section + "".join(kept) + footer


# ─────────────────────────────────────────────────────────────────────────────
# JSON Extraction
# ─────────────────────────────────────────────────────────────────────────────

def _fix_trailing_commas(text: str) -> str:
    return re.sub(r",\s*([}\]])", r"\1", text)


def _extract_json(text: str) -> Dict:
    text = text.strip()
    # Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Markdown fence
    m = re.search(r"```(?:json)?\s*\n?([\s\S]*?)\n?```", text, re.I)
    if m:
        for candidate in [m.group(1).strip(), _fix_trailing_commas(m.group(1).strip())]:
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass
    # Outermost braces
    m2 = re.search(r"(\{[\s\S]*\})", text)
    if m2:
        for candidate in [m2.group(1), _fix_trailing_commas(m2.group(1))]:
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                pass
    # Repair truncated JSON
    if "{" in text:
        candidate = text[text.index("{"):]
        for end_char in ["}", "null", '""', '"']:
            last = candidate.rfind(end_char)
            if last > 0:
                truncated = candidate[: last + len(end_char)]
                open_b = truncated.count("{") - truncated.count("}")
                open_br = truncated.count("[") - truncated.count("]")
                truncated += "]" * max(0, open_br) + "}" * max(0, open_b)
                try:
                    return json.loads(_fix_trailing_commas(truncated))
                except json.JSONDecodeError:
                    pass
    raise ValueError(f"Could not parse JSON from AI response (length {len(text)}). Preview: {text[:300]}")


# ─────────────────────────────────────────────────────────────────────────────
# Report Models (plain dicts — avoids pydantic dependency in ai-server)
# ─────────────────────────────────────────────────────────────────────────────

def _safe_int(val: Any, default: int = 5, lo: int = 1, hi: int = 10) -> int:
    try:
        return max(lo, min(hi, int(val)))
    except (TypeError, ValueError):
        return default


def _build_report(data: Dict) -> Dict:
    """Normalize and validate AI output into a clean report dict."""
    ts = data.get("tech_stack", {})
    if not isinstance(ts, dict):
        ts = {}

    findings = []
    for f in data.get("findings", []):
        if not isinstance(f, dict):
            continue
        sev = f.get("severity", "Medium")
        if sev not in {"Critical", "High", "Medium", "Low"}:
            sev = "Medium"
        ln = f.get("line_number")
        try:
            ln = int(ln) if ln is not None else None
        except (TypeError, ValueError):
            ln = None
        findings.append({
            "title": str(f.get("title", "")),
            "severity": sev,
            "file_path": f.get("file_path") or None,
            "line_number": ln,
            "description": str(f.get("description", "")),
            "impact": str(f.get("impact", "")),
            "recommendation": str(f.get("recommendation", "")),
        })

    deps = []
    for d in data.get("dependencies", []):
        if isinstance(d, dict):
            deps.append({
                "name": str(d.get("name", "")),
                "version": d.get("version"),
                "concern": d.get("concern"),
            })

    tr = data.get("test_results", {})
    if not isinstance(tr, dict):
        tr = {}

    fr = []
    for f in data.get("file_responsibilities", []):
        if isinstance(f, dict):
            fr.append({"file": str(f.get("file", "")), "purpose": str(f.get("purpose", ""))})

    return {
        "executive_summary": str(data.get("executive_summary", "")),
        "project_name": str(data.get("project_name", "")),
        "project_overview": str(data.get("project_overview", "")),
        "tech_stack": {
            "languages": ts.get("languages", []),
            "frameworks": ts.get("frameworks", []),
            "databases": ts.get("databases", []),
            "tools": ts.get("tools", []),
        },
        "architecture": str(data.get("architecture", "")),
        "file_responsibilities": fr,
        "code_quality_score": _safe_int(data.get("code_quality_score", 5)),
        "findings": findings,
        "security_observations": data.get("security_observations", []),
        "performance_observations": data.get("performance_observations", []),
        "dependencies": deps,
        "test_results": {
            "framework": tr.get("framework"),
            "status": tr.get("status", "not_executed"),
            "note": tr.get("note"),
        },
        "positives": data.get("positives", []),
        "improvements": data.get("improvements", []),
        "recommendations": data.get("recommendations", []),
        "conclusion": str(data.get("conclusion", "")),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Main Analysis Function
# ─────────────────────────────────────────────────────────────────────────────

async def analyze_repository(
    files_dict: Dict[str, str],
    repo_info: Optional[Dict] = None,
) -> Dict:
    """
    Analyze a repository's files using the centralized LLM service.
    Returns a report dict. Never raises — returns a minimal report on failure.
    """
    if not files_dict:
        return _build_report({
            "executive_summary": "No source files were provided for analysis.",
            "project_name": (repo_info or {}).get("full_name", "Unknown"),
            "project_overview": "Unable to analyze — no readable source files found.",
            "conclusion": "Ensure the repository has accessible source files and try again.",
        })

    logger.info(f"Building file summary for {len(files_dict)} files")
    file_summary = _build_file_summary(files_dict)

    # Build repo context — include deep scan metadata when available
    repo_context = ""
    if repo_info:
        meta = repo_info.get("scan_metadata", {})
        repo_context = (
            "REPOSITORY INFORMATION:\n"
            f"- Full name: {repo_info.get('full_name', 'Unknown')}\n"
            f"- Description: {repo_info.get('description', 'N/A')}\n"
            f"- Primary language: {repo_info.get('language', 'Unknown')}\n"
            f"- Stars: {repo_info.get('stars', 0)}\n"
            f"- License: {repo_info.get('license', 'None')}\n"
            f"- Size: {repo_info.get('size_kb', 0)}KB\n"
        )
        if meta:
            lang_str = ", ".join(
                f"{k}: {v}" for k, v in
                sorted(meta.get("language_breakdown", {}).items(), key=lambda x: -x[1])[:8]
            )
            secret_files = meta.get("files_with_potential_secrets", [])
            skipped = [s["path"] for s in meta.get("skipped_files", [])[:20]]
            repo_context += (
                "\nDEEP CLONE SCAN METADATA:\n"
                f"- Files inspected: {meta.get('total_files_inspected', 'N/A')}\n"
                f"- Files skipped: {meta.get('total_files_skipped', 'N/A')}\n"
                f"- Scan truncated: {meta.get('scan_truncated', False)}\n"
                f"- Language breakdown: {lang_str or 'N/A'}\n"
                f"- Directories: {', '.join(meta.get('directory_structure', [])[:30])}\n"
                f"- TODOs/FIXMEs found: {meta.get('total_todos_found', 0)}\n"
                f"- Files with potential secrets (REDACTED): {secret_files or 'None'}\n"
                f"- Skipped files (not in AI context): {skipped or 'None'}\n"
            )

    user_prompt = _smart_truncate(file_summary, repo_context)
    logger.info(f"Prompt length: {len(user_prompt):,} chars")

    try:
        response = await llm_service.generate_text(
            prompt=user_prompt,
            system_prompt=ANALYSIS_SYSTEM_PROMPT,
            temperature=0.15,
            max_tokens=8192,
        )
        raw_text = response.content
        logger.info(f"AI response: {len(raw_text):,} chars from provider '{response.provider}'")
    except AllProvidersFailedError as e:
        logger.error(f"All AI providers failed: {e}")
        raise
    except Exception as e:
        logger.error(f"AI call failed: {e}")
        raise

    if not raw_text.strip():
        return _build_report({
            "executive_summary": "AI returned an empty response.",
            "project_name": (repo_info or {}).get("full_name", "Unknown"),
            "conclusion": "Check AI model configuration and API key.",
        })

    try:
        data = _extract_json(raw_text)
        logger.info(
            f"JSON parsed: {len(data.get('findings', []))} findings, "
            f"score={data.get('code_quality_score', '?')}"
        )
        return _build_report(data)
    except ValueError as e:
        logger.error(f"JSON parse failed: {e}")
        return _build_report({
            "executive_summary": (
                f"Analysis completed but structured report could not be parsed. "
                f"Raw AI output (first 500 chars): {raw_text[:500]}"
            ),
            "project_name": (repo_info or {}).get("full_name", "Unknown"),
            "conclusion": str(e),
        })
