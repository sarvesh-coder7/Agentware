"""
Repository Clone Service — wraps repo_analyzer.py for async use in the backend.

This service:
  1. Validates the GitHub URL.
  2. Clones the repository using git (shallow, depth=1).
  3. Scans all relevant source files recursively.
  4. Redacts potential secrets.
  5. Returns a structured files_dict (path → content) compatible with ai_service.analyze_repository,
     and a rich repo_info dict compatible with the GitHub service output.

It is used as the primary analysis path for GitHub repositories when git is available.
Falls back to the GitHub API path if git is not installed or the clone fails for a non-fatal reason.
"""

import asyncio
import logging
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger("devflow.repo_clone")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

CLONE_TIMEOUT = 120           # seconds
MAX_FILES = 500               # hard cap on inspected files
MAX_FILE_SIZE = 200_000       # bytes per file (200 KB)
MAX_TOTAL_CONTENT = 2_000_000 # bytes of combined content sent to AI

IGNORED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env",
    "dist", "build", ".next", ".nuxt", ".turbo", "coverage",
    ".idea", ".vscode", "vendor", "target", ".cache", "out",
    ".tox", "eggs", ".eggs", ".mypy_cache", ".pytest_cache",
}

IGNORED_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "poetry.lock", "Cargo.lock", "composer.lock", "gemfile.lock",
}

TEXT_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".htm", ".css", ".scss", ".sass", ".less",
    ".json", ".md", ".txt", ".rst", ".yml", ".yaml",
    ".toml", ".xml", ".sql", ".sh", ".bash", ".zsh", ".ps1",
    ".java", ".kt", ".c", ".cpp", ".cc", ".cxx", ".cs",
    ".go", ".rs", ".php", ".rb", ".swift", ".scala",
    ".r", ".m", ".vue", ".svelte", ".graphql", ".tf",
    ".env.example", ".gitignore", ".dockerignore", ".editorconfig",
    ".dockerfile",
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
    "pom.xml", "build.gradle",
}

SECRET_PATTERNS = [
    r"(?i)(api[_-]?key|secret|password|access[_-]?token|auth[_-]?token)"
    r"\s*[:=]\s*['\"]?([A-Za-z0-9_\-./+=]{12,})",
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
    r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"sk-[A-Za-z0-9]{20,}",
]

# ---------------------------------------------------------------------------
# URL Validation
# ---------------------------------------------------------------------------

def validate_github_url(url: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Validate a GitHub repository URL.
    Returns (clone_url, owner, repo) on success, or (None, None, None) on failure.

    Accepts:
      - https://github.com/owner/repo
      - https://github.com/owner/repo.git
      - https://github.com/owner/repo/tree/branch  (branch is stripped)
    Rejects:
      - Profile pages (only 1 path segment)
      - Issue/PR/file URLs (>2 path segments after stripping tree)
      - Non-GitHub URLs
      - Invalid characters in owner/repo
    """
    try:
        raw = url.strip().rstrip("/")

        # SSH format not supported for public repos via web UI
        parsed = urlparse(raw)

        if parsed.scheme not in ("https", "http"):
            return None, None, None

        host = parsed.netloc.lower()
        if host not in ("github.com", "www.github.com"):
            return None, None, None

        path = parsed.path.strip("/")

        # Remove .git suffix
        if path.endswith(".git"):
            path = path[:-4]

        parts = path.split("/")

        # Must have at least owner + repo
        if len(parts) < 2:
            return None, None, None

        owner, repo = parts[0], parts[1]

        # Reject known non-repo sub-paths
        if len(parts) > 2:
            # Allow /tree/branch — just strip it; reject issues, pull, blob, etc.
            sub = parts[2].lower()
            if sub not in ("tree",):
                return None, None, None

        # Validate characters
        if not re.fullmatch(r"[A-Za-z0-9_.\-]+", owner):
            return None, None, None
        if not re.fullmatch(r"[A-Za-z0-9_.\-]+", repo):
            return None, None, None
        if owner in (".", "..") or repo in (".", ".."):
            return None, None, None

        clone_url = f"https://github.com/{owner}/{repo}.git"
        return clone_url, owner, repo

    except Exception:
        return None, None, None


# ---------------------------------------------------------------------------
# Repository Clone
# ---------------------------------------------------------------------------

def _clone_repository(clone_url: str, destination: Path) -> None:
    """Shallow-clone a public repository. Raises RuntimeError on failure."""
    cmd = [
        "git", "clone",
        "--depth", "1",
        "--single-branch",
        "--no-tags",
        "--",
        clone_url,
        str(destination),
    ]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=CLONE_TIMEOUT,
            shell=False,
        )
        if result.returncode != 0:
            stderr = result.stderr.strip()
            if "not found" in stderr.lower() or "repository" in stderr.lower():
                raise RuntimeError(
                    "Repository not found or is not publicly accessible. "
                    "Ensure the URL is correct and the repository is public."
                )
            raise RuntimeError(
                f"Git clone failed (exit {result.returncode}). "
                "Check the URL and try again."
            )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Repository download timed out (>120s). The repository may be too large.")
    except FileNotFoundError:
        raise RuntimeError("git is not installed on the backend server.")


# ---------------------------------------------------------------------------
# Secret Redaction
# ---------------------------------------------------------------------------

def _redact_secrets(content: str) -> str:
    """Replace secret values with [REDACTED] without exposing actual values."""
    for pattern in SECRET_PATTERNS:
        def replacer(m: re.Match) -> str:
            if m.lastindex and m.lastindex >= 2:
                return m.group(0).replace(m.group(2), "[REDACTED]")
            return "[POTENTIAL SECRET REDACTED]"
        content = re.sub(pattern, replacer, content)
    return content


# ---------------------------------------------------------------------------
# File Inspection
# ---------------------------------------------------------------------------

def _has_secret(content: str) -> bool:
    return any(re.search(p, content) for p in SECRET_PATTERNS)


def _detect_todos(content: str) -> List[Dict]:
    findings = []
    for i, line in enumerate(content.splitlines(), 1):
        if re.search(r"\b(TODO|FIXME|XXX|HACK|BUG|NOQA)\b", line, re.I):
            findings.append({
                "line": i,
                "type": "unfinished_work",
                "text": line.strip()[:200],
            })
    return findings


def _inspect_file(file_path: Path, root: Path) -> Optional[Dict]:
    """
    Inspect a single file. Returns a dict with path, content, findings, etc.
    Returns None if the file should be excluded.
    """
    relative = str(file_path.relative_to(root)).replace("\\", "/")

    try:
        size = file_path.stat().st_size
        if size > MAX_FILE_SIZE:
            return {
                "path": relative,
                "status": "skipped",
                "reason": f"File exceeds size limit ({size // 1024}KB > {MAX_FILE_SIZE // 1024}KB)",
                "size_bytes": size,
            }

        content = file_path.read_text(encoding="utf-8", errors="replace")
        secret_found = _has_secret(content)
        todos = _detect_todos(content)
        clean_content = _redact_secrets(content)

        return {
            "path": relative,
            "status": "inspected",
            "size_bytes": size,
            "lines": len(content.splitlines()),
            "potential_secret_detected": secret_found,
            "todos": todos,
            "content": clean_content,
        }

    except Exception as e:
        return {
            "path": relative,
            "status": "error",
            "reason": str(e),
        }


# ---------------------------------------------------------------------------
# Repository Scanner
# ---------------------------------------------------------------------------

def _is_text_file(path: Path) -> bool:
    """Check if a file has a known text extension."""
    name = path.name.lower()
    # Handle compound extensions like .env.example
    if name in {".env.example", ".env.sample", ".gitignore", ".dockerignore", ".editorconfig"}:
        return True
    return path.suffix.lower() in TEXT_EXTENSIONS


def _prioritize_file_list(files: List[Path], root: Path) -> List[Path]:
    """Sort files so priority/entry-point files come first."""
    tier1, tier2, tier3 = [], [], []
    for f in files:
        name = f.name.lower()
        depth = len(f.relative_to(root).parts)
        if name in PRIORITY_FILES:
            tier1.append((depth, f))
        elif depth <= 2:
            tier2.append((depth, f))
        else:
            tier3.append((depth, f))
    tier1.sort(key=lambda x: x[0])
    tier2.sort(key=lambda x: x[0])
    tier3.sort(key=lambda x: x[0])
    return [f for _, f in tier1] + [f for _, f in tier2] + [f for _, f in tier3]


def scan_repository(root: Path) -> Dict:
    """
    Walk the repository and inspect all relevant text files.
    Returns a scan result dict containing files, languages, stats.
    """
    all_files: List[Path] = []
    directories: List[str] = []
    total_size = 0
    language_counts: Dict[str, int] = {}

    for current_dir, subdirs, filenames in os.walk(root):
        # Prune ignored directories in-place
        subdirs[:] = sorted(d for d in subdirs if d not in IGNORED_DIRS)

        cur = Path(current_dir)
        for d in subdirs:
            directories.append(str((cur / d).relative_to(root)).replace("\\", "/"))

        for fname in filenames:
            fpath = cur / fname
            if fname in IGNORED_FILES:
                continue
            if fpath.is_symlink():
                continue
            if not _is_text_file(fpath):
                continue

            all_files.append(fpath)
            total_size += fpath.stat().st_size

            # Language tracking
            lang = fpath.suffix.lower() or fname.lower()
            language_counts[lang] = language_counts.get(lang, 0) + 1

    # Sort by priority and cap at MAX_FILES
    prioritized = _prioritize_file_list(all_files, root)
    truncated = len(prioritized) > MAX_FILES
    prioritized = prioritized[:MAX_FILES]

    # Inspect files, respecting total content budget
    inspected = []
    total_content = 0

    for fpath in prioritized:
        result = _inspect_file(fpath, root)
        if result is None:
            continue

        if result["status"] == "inspected":
            content_size = len(result["content"].encode("utf-8"))
            if total_content + content_size > MAX_TOTAL_CONTENT:
                result["content"] = ""
                result["status"] = "metadata_only"
                result["reason"] = "AI context size limit reached — content excluded"
            else:
                total_content += content_size

        inspected.append(result)

    # Map friendly language names
    friendly_langs: Dict[str, int] = {}
    lang_map = {
        ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
        ".jsx": "React JSX", ".tsx": "React TSX", ".java": "Java",
        ".kt": "Kotlin", ".go": "Go", ".rs": "Rust", ".c": "C",
        ".cpp": "C++", ".cs": "C#", ".rb": "Ruby", ".php": "PHP",
        ".swift": "Swift", ".html": "HTML", ".css": "CSS",
        ".scss": "SCSS", ".sql": "SQL", ".sh": "Shell",
        ".yml": "YAML", ".yaml": "YAML", ".json": "JSON",
        ".md": "Markdown", ".toml": "TOML",
    }
    for ext, count in language_counts.items():
        name = lang_map.get(ext, ext)
        friendly_langs[name] = friendly_langs.get(name, 0) + count

    return {
        "directories": sorted(directories),
        "files": inspected,
        "languages": friendly_langs,
        "total_files_found": len(all_files),
        "total_files_inspected": len([f for f in inspected if f["status"] == "inspected"]),
        "total_files_skipped": len([f for f in inspected if f["status"] != "inspected"]),
        "total_source_size_bytes": total_size,
        "truncated": truncated,
    }


# ---------------------------------------------------------------------------
# Files Dict Builder (compatible with ai_service.analyze_repository)
# ---------------------------------------------------------------------------

def build_files_dict(scan: Dict) -> Dict[str, str]:
    """
    Convert scan results into a files_dict: {path: content} 
    compatible with ai_service.analyze_repository and ingestion_service.build_file_summary.
    
    Only includes files with actual content. Skipped/error/metadata-only files
    are excluded from content but referenced in the repo_info.
    """
    files_dict: Dict[str, str] = {}
    for f in scan["files"]:
        if f["status"] == "inspected" and f.get("content"):
            files_dict[f["path"]] = f["content"]
    return files_dict


def build_repo_info_from_scan(owner: str, repo: str, scan: Dict) -> Dict:
    """
    Build a repo_info dict (compatible with ai_service.analyze_repository)
    from local scan results.
    """
    # Gather TODOs/secrets summary for the info block
    total_todos = sum(len(f.get("todos", [])) for f in scan["files"])
    secret_files = [f["path"] for f in scan["files"] if f.get("potential_secret_detected")]
    skipped = [
        {"path": f["path"], "reason": f.get("reason", "")}
        for f in scan["files"]
        if f["status"] in ("skipped", "metadata_only", "error")
    ]

    return {
        "full_name": f"{owner}/{repo}",
        "owner": owner,
        "repo": repo,
        "description": f"Repository cloned and scanned locally: {owner}/{repo}",
        "language": max(scan["languages"], key=scan["languages"].get) if scan["languages"] else "Unknown",
        "stars": 0,
        "forks": 0,
        "open_issues": 0,
        "topics": [],
        "license": "",
        "size_kb": scan["total_source_size_bytes"] // 1024,
        # Extended clone-based metadata for richer AI context
        "scan_metadata": {
            "total_files_found": scan["total_files_found"],
            "total_files_inspected": scan["total_files_inspected"],
            "total_files_skipped": scan["total_files_skipped"],
            "language_breakdown": scan["languages"],
            "directory_structure": scan["directories"][:100],  # cap for context
            "total_todos_found": total_todos,
            "files_with_potential_secrets": secret_files,
            "skipped_files": skipped[:30],  # cap for readability
            "scan_truncated": scan["truncated"],
        },
    }


# ---------------------------------------------------------------------------
# Main Entry Point (async wrapper)
# ---------------------------------------------------------------------------

async def clone_and_scan(github_url: str) -> Tuple[Dict[str, str], Dict, str]:
    """
    Validate, clone, and scan a GitHub repository.

    Returns:
        (files_dict, repo_info, clone_url)
        files_dict — {path: content} for ai_service.analyze_repository
        repo_info  — metadata dict for ai_service.analyze_repository
        clone_url  — the normalised clone URL

    Raises:
        ValueError  — invalid or unsupported GitHub URL
        RuntimeError — git not installed, repo not found, timeout, etc.
    """
    clone_url, owner, repo = validate_github_url(github_url)
    if not clone_url:
        raise ValueError(
            "Invalid GitHub repository URL. "
            "Please provide a URL in the format: https://github.com/owner/repo"
        )

    logger.info(f"Starting deep clone analysis for {owner}/{repo}")

    # Run blocking IO in thread pool to avoid blocking the event loop
    loop = asyncio.get_event_loop()
    temp_dir = tempfile.mkdtemp(prefix="agentware_repo_")

    try:
        root = Path(temp_dir) / "repo"

        # Clone (blocking subprocess — run in executor)
        logger.info(f"Cloning {clone_url} -> {root}")
        await loop.run_in_executor(None, _clone_repository, clone_url, root)
        logger.info(f"Clone completed: {root}")

        # Scan (blocking file IO — run in executor)
        logger.info("Scanning repository file structure...")
        scan = await loop.run_in_executor(None, scan_repository, root)
        logger.info(
            f"Scan complete: {scan['total_files_inspected']} files inspected, "
            f"{scan['total_files_skipped']} skipped"
        )

        files_dict = build_files_dict(scan)
        repo_info = build_repo_info_from_scan(owner, repo, scan)

        logger.info(
            f"Built files_dict with {len(files_dict)} files "
            f"({sum(len(c) for c in files_dict.values())} chars)"
        )

        return files_dict, repo_info, clone_url

    finally:
        # Always clean up the temp directory
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
            logger.info(f"Cleaned up temp dir: {temp_dir}")
        except Exception:
            pass
