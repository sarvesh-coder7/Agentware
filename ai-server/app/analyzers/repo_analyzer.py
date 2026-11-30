
import os
import re
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

# -------------------------------------------------
# CONFIGURATION
# -------------------------------------------------

MAX_FILES = 500
MAX_FILE_SIZE = 200_000
MAX_TOTAL_CONTENT = 2_000_000
CLONE_TIMEOUT = 120

IGNORED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv",
    "venv", "env", "dist", "build", ".next",
    ".turbo", "coverage", ".idea", ".vscode",
    "vendor", "target", ".cache"
}

IGNORED_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "poetry.lock", "Cargo.lock"
}

TEXT_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".css", ".scss", ".json",
    ".md", ".txt", ".yml", ".yaml",
    ".toml", ".xml", ".sql", ".sh",
    ".java", ".c", ".cpp", ".h", ".go",
    ".rs", ".php", ".rb", ".env.example",
    ".dockerfile"
}

PRIORITY_FILES = {
    "README.md", "package.json", "requirements.txt",
    "pyproject.toml", "Dockerfile", "docker-compose.yml",
    ".env.example", "vite.config.js", "vite.config.ts",
    "tsconfig.json", "main.py", "app.py", "server.py",
    "index.js", "server.js"
}

SECRET_PATTERNS = [
    r"(?i)(api[_-]?key|secret|password|access[_-]?token)"
    r"\s*[:=]\s*['\"]?([A-Za-z0-9_\-./+=]{12,})",
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"sk-[A-Za-z0-9]{20,}"
]

# -------------------------------------------------
# URL VALIDATION
# -------------------------------------------------

def validate_github_url(url):
    try:
        parsed = urlparse(url.strip())

        if parsed.scheme not in ("https", "http"):
            return None

        if parsed.netloc.lower() not in (
            "github.com", "www.github.com"
        ):
            return None

        parts = parsed.path.strip("/").split("/")

        if len(parts) != 2:
            return None

        owner, repo = parts

        repo = repo.removesuffix(".git")

        if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner):
            return None

        if not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
            return None

        if owner in (".", "..") or repo in (".", ".."):
            return None

        return f"https://github.com/{owner}/{repo}.git"

    except Exception:
        return None


# -------------------------------------------------
# REPOSITORY DOWNLOAD
# -------------------------------------------------

def clone_repository(repo_url, destination):
    command = [
        "git", "clone",
        "--depth", "1",
        "--single-branch",
        "--no-tags",
        "--",
        repo_url,
        str(destination)
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=CLONE_TIMEOUT,
            shell=False
        )

        if result.returncode != 0:
            raise RuntimeError(
                "Repository could not be cloned. "
                "Check whether it exists and is publicly accessible."
            )

        return True

    except subprocess.TimeoutExpired:
        raise RuntimeError("Repository download timed out.")

    except FileNotFoundError:
        raise RuntimeError("Git is not installed on the backend server.")


# -------------------------------------------------
# SECRET REDACTION
# -------------------------------------------------

def redact_secrets(content):
    for pattern in SECRET_PATTERNS:
        content = re.sub(
            pattern,
            lambda match: (
                match.group(0).replace(
                    match.group(2), "[REDACTED]"
                ) if match.lastindex and match.lastindex >= 2
                else "[POTENTIAL SECRET REDACTED]"
            ),
            content
        )

    return content


# -------------------------------------------------
# LANGUAGE DETECTION
# -------------------------------------------------

def detect_language(extension):
    languages = {
        ".py": "Python",
        ".js": "JavaScript",
        ".jsx": "React JSX",
        ".ts": "TypeScript",
        ".tsx": "React TypeScript",
        ".html": "HTML",
        ".css": "CSS",
        ".scss": "SCSS",
        ".java": "Java",
        ".c": "C",
        ".cpp": "C++",
        ".go": "Go",
        ".rs": "Rust",
        ".php": "PHP",
        ".rb": "Ruby",
        ".sql": "SQL"
    }

    return languages.get(extension.lower(), "Other")


# -------------------------------------------------
# FILE INSPECTION
# -------------------------------------------------

def inspect_file(file_path, root):
    relative_path = str(file_path.relative_to(root))

    try:
        if file_path.stat().st_size > MAX_FILE_SIZE:
            return {
                "path": relative_path,
                "status": "skipped",
                "reason": "File exceeds size limit"
            }

        content = file_path.read_text(
            encoding="utf-8",
            errors="replace"
        )

        findings = []

        for number, line in enumerate(content.splitlines(), 1):
            if re.search(r"\b(TODO|FIXME|XXX)\b", line, re.I):
                findings.append({
                    "line": number,
                    "type": "unfinished_work",
                    "description": line.strip()[:200]
                })

        secret_detected = any(
            re.search(pattern, content)
            for pattern in SECRET_PATTERNS
        )

        return {
            "path": relative_path,
            "language": detect_language(file_path.suffix),
            "size_bytes": file_path.stat().st_size,
            "lines": len(content.splitlines()),
            "status": "inspected",
            "potential_secret_detected": secret_detected,
            "findings": findings,
            "content": redact_secrets(content)
        }

    except Exception as error:
        return {
            "path": relative_path,
            "status": "error",
            "reason": str(error)
        }


# -------------------------------------------------
# REPOSITORY STRUCTURE
# -------------------------------------------------

def scan_repository(root):
    files = []
    directories = []
    total_size = 0
    total_content = 0
    languages = {}
    file_count = 0

    for current, dirs, filenames in os.walk(root):
        dirs[:] = sorted(
            d for d in dirs if d not in IGNORED_DIRS
        )

        current_path = Path(current)

        for directory in dirs:
            directories.append(
                str((current_path / directory).relative_to(root))
            )

        for filename in filenames:
            path = current_path / filename

            if filename in IGNORED_FILES:
                continue

            if path.is_symlink():
                continue

            extension = path.suffix.lower()

            if extension not in TEXT_EXTENSIONS:
                continue

            file_count += 1

            if file_count > MAX_FILES:
                break

            size = path.stat().st_size
            total_size += size

            language = detect_language(extension)
            languages[language] = languages.get(language, 0) + 1

            result = inspect_file(path, root)

            if result["status"] == "inspected":
                content_size = len(result["content"])

                if total_content + content_size > MAX_TOTAL_CONTENT:
                    result["content"] = ""
                    result["status"] = "metadata_only"
                    result["reason"] = "AI context size limit reached"
                else:
                    total_content += content_size

            files.append(result)

        if file_count > MAX_FILES:
            break

    return {
        "directories": directories,
        "files": files,
        "languages": languages,
        "total_files_inspected_or_listed": len(files),
        "total_source_size_bytes": total_size,
        "truncated": file_count > MAX_FILES
    }


# -------------------------------------------------
# AI ANALYSIS PROMPT
# -------------------------------------------------

def build_ai_prompt(repository_data):

    return f"""
You are a senior software architect, security engineer,
and professional code reviewer.

Analyze the supplied GitHub repository using the actual
repository structure and inspected source code.

REPOSITORY DATA:
{json.dumps(repository_data, indent=2)}

YOUR RESPONSIBILITIES:

1. Understand the purpose of the project.
2. Explain the architecture and technology stack.
3. Analyze every supplied source file.
4. Identify actual bugs and logical errors.
5. Identify incomplete implementations.
6. Identify missing code and missing features,
   distinguishing requirements from suggestions.
7. Identify potential security vulnerabilities.
8. Detect unnecessary or potentially duplicate files.
9. Examine dependencies and configuration.
10. Evaluate code quality and maintainability.
11. Identify missing tests and documentation.
12. Recommend performance improvements.
13. Evaluate deployment readiness.

IMPORTANT RULES:

- Never invent files, functions, or errors.
- Use exact file paths from the supplied data.
- Give line numbers only when supported by evidence.
- Clearly distinguish confirmed problems from possibilities.
- Do not expose secret values.
- Do not assume a file is unused merely because
  it has no obvious import references.
- Mention files that were skipped or not inspected.
- Do not claim complete coverage if the scan was limited.
- Do not execute repository code.

RETURN A STRUCTURED JSON REPORT:

{
  "summary": "",
  "project_purpose": "",
  "technology_stack": [],
  "architecture": "",
  "overall_score": 0,
  "file_analysis": [],
  "bugs": [],
  "missing_implementations": [],
  "security_issues": [],
  "unnecessary_files": [],
  "dependency_issues": [],
  "testing_analysis": [],
  "improvements": [],
  "action_plan": [],
  "limitations": []
}

Each issue should contain:
title, file_path, description, impact,
recommended_solution, priority.

Prioritize useful, evidence-based findings over
generic suggestions.
"""


# -------------------------------------------------
# MAIN ANALYZER
# -------------------------------------------------

def analyze_repository(github_url):

    repo_url = validate_github_url(github_url)

    if not repo_url:
        return {
            "success": False,
            "error": "Invalid GitHub repository URL."
        }

    temp_dir = tempfile.mkdtemp(prefix="repo_analysis_")

    try:
        root = Path(temp_dir) / "repository"

        clone_repository(repo_url, root)

        repository_data = {
            "repository_url": repo_url,
            "repository_name": root.name,
            "scan": scan_repository(root)
        }

        return {
            "success": True,
            "repository": repo_url,
            "repository_data": repository_data,
            "ai_prompt": build_ai_prompt(repository_data)
        }

    except Exception as error:
        return {
            "success": False,
            "error": str(error)
        }

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
continue