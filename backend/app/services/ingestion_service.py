import hashlib
import io
import os
import zipfile
from typing import Dict, Optional, Tuple

from fastapi import HTTPException

# Extensions considered binary / non-text
BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp", ".svg",
    ".mp4", ".mp3", ".wav", ".ogg", ".flac",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".zip", ".tar", ".gz", ".bz2", ".rar", ".7z",
    ".exe", ".dll", ".so", ".dylib", ".wasm",
    ".pyc", ".pyo", ".class", ".jar",
    ".ttf", ".woff", ".woff2", ".eot",
    ".db", ".sqlite", ".sqlite3",
    ".bin", ".dat",
}

SKIP_DIRS = {
    "node_modules", ".git", "dist", "build", "vendor", "__pycache__",
    ".next", ".nuxt", ".cache", "coverage", ".tox", ".venv", "venv",
    "env", "eggs", "target", "out",
}

LANGUAGE_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".jsx": "JavaScript (React)",
    ".tsx": "TypeScript (React)",
    ".java": "Java",
    ".kt": "Kotlin",
    ".go": "Go",
    ".rs": "Rust",
    ".c": "C",
    ".cpp": "C++",
    ".cs": "C#",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".scala": "Scala",
    ".r": "R",
    ".m": "MATLAB/Objective-C",
    ".sh": "Shell",
    ".bash": "Bash",
    ".zsh": "Zsh",
    ".ps1": "PowerShell",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "SASS",
    ".less": "Less",
    ".json": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".xml": "XML",
    ".md": "Markdown",
    ".rst": "reStructuredText",
    ".sql": "SQL",
    ".graphql": "GraphQL",
    ".tf": "Terraform",
    ".vue": "Vue",
    ".svelte": "Svelte",
}


def _is_binary_path(path: str) -> bool:
    ext = os.path.splitext(path.lower())[1]
    return ext in BINARY_EXTENSIONS


def _should_skip_path(path: str) -> bool:
    parts = path.replace("\\", "/").split("/")
    for part in parts:
        if part.lower() in SKIP_DIRS:
            return True
        # Skip hidden dirs (except root .gitignore etc.)
        if part.startswith(".") and len(parts) > 1:
            return True
    return False


def extract_zip(zip_bytes: bytes, max_mb: int = 50) -> Dict[str, str]:
    """
    Extract a ZIP archive and return dict of filepath→content.
    Safe against path traversal attacks.
    """
    max_bytes = max_mb * 1024 * 1024
    if len(zip_bytes) > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"ZIP file too large (max {max_mb}MB)."
        )

    result: Dict[str, str] = {}
    total_extracted = 0

    try:
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            for info in zf.infolist():
                # Path traversal protection
                raw_path = info.filename.replace("\\", "/")
                # Normalize: strip leading slashes and prevent traversal
                parts = [p for p in raw_path.split("/") if p and p != ".."]
                if not parts:
                    continue
                safe_path = "/".join(parts)

                # Skip directories
                if info.is_dir() or safe_path.endswith("/"):
                    continue

                # Skip binary files
                if _is_binary_path(safe_path):
                    continue

                # Skip unwanted dirs
                if _should_skip_path(safe_path):
                    continue

                # Size guard per file
                if info.file_size > 100 * 1024:  # 100KB per file
                    continue

                total_extracted += info.file_size
                if total_extracted > max_bytes:
                    break

                try:
                    raw = zf.read(info.filename)
                    content = raw.decode("utf-8", errors="replace")
                    result[safe_path] = content
                except Exception:
                    continue
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Invalid ZIP file.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to process ZIP: {e}")

    return result


def process_code_paste(code: str, language: str, filename: str) -> Dict[str, str]:
    """Wrap a code paste into a file dict for processing."""
    return {filename: code}


def filter_analysis_files(files_dict: Dict[str, str], max_kb: int = 100) -> Dict[str, str]:
    """
    Filter out binary/unneeded files, generated/lockfiles, duplicates, and cap per-file size.
    """
    result: Dict[str, str] = {}
    seen_hashes = set()
    max_bytes = max_kb * 1024
    skip_exact = {
        "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
        "poetry.lock", "cargo.lock", "composer.lock", "gemfile.lock",
    }
    skip_suffixes = (
        ".min.js", ".min.css", ".lock", ".snap", ".map",
        ".generated.ts", ".generated.js", ".pb.go", "_pb2.py",
    )
    for path, content in files_dict.items():
        if _is_binary_path(path):
            continue
        if _should_skip_path(path):
            continue
        filename = path.split("/")[-1].lower()
        if filename in skip_exact or filename.endswith(skip_suffixes):
            continue
        # Deduplicate identical non-empty file contents
        stripped = content.strip()
        if stripped:
            content_hash = hashlib.sha256(stripped.encode("utf-8", errors="ignore")).hexdigest()
            if content_hash in seen_hashes:
                continue
            seen_hashes.add(content_hash)
        # Cap content length
        if len(content.encode("utf-8")) > max_bytes:
            content = content[: max_bytes] + "\n... [truncated]"
        result[path] = content
    return result


def detect_language(filename: str, content: str = "") -> str:
    """Detect programming language from filename extension."""
    ext = os.path.splitext(filename.lower())[1]
    lang = LANGUAGE_MAP.get(ext, "")
    if lang:
        return lang

    # Shebang detection for extensionless files
    if content:
        first_line = content.split("\n")[0].strip()
        if "python" in first_line:
            return "Python"
        if "node" in first_line or "javascript" in first_line:
            return "JavaScript"
        if "bash" in first_line or "sh" in first_line:
            return "Shell"
        if "ruby" in first_line:
            return "Ruby"

    return "Unknown"


_CODE_EXTS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt",
    ".rb", ".php", ".cs", ".cpp", ".c", ".swift", ".vue", ".svelte", ".sql",
}
_DOC_EXTS = {".md", ".rst", ".txt"}


def _file_priority_key(path: str) -> Tuple[int, str]:
    """Prioritize core application logic over config, tests, and docs."""
    lower = path.lower()
    ext = os.path.splitext(lower)[1]
    parts = lower.replace("\\", "/").split("/")
    is_test = any(p in ("test", "tests", "__tests__", "spec", "specs") for p in parts) or ".test." in lower or ".spec." in lower
    is_doc = ext in _DOC_EXTS or any(p in ("docs", "doc") for p in parts)
    if ext in _CODE_EXTS and not is_test and not is_doc:
        return (0, lower)
    if not is_test and not is_doc:
        return (1, lower)
    if is_test:
        return (2, lower)
    return (3, lower)


def build_file_summary(files_dict: Dict[str, str]) -> str:
    """
    Build a structured summary of the codebase for the AI prompt.
    Includes line numbers so the AI can reference them in findings.
    Orders file contents by priority (application logic first).
    """
    lines = ["=== CODEBASE FILE TREE ==="]
    total_chars = 0
    for path in sorted(files_dict.keys()):
        lang = detect_language(path, files_dict[path])
        size = len(files_dict[path])
        total_chars += size
        file_lines = files_dict[path].count("\n") + 1
        lines.append(f"  {path}  [{lang}, {file_lines} lines, {size} chars]")

    lines.append(f"\nTotal: {len(files_dict)} files, {total_chars} chars")
    lines.append("\n=== FILE CONTENTS ===")

    for path in sorted(files_dict.keys(), key=_file_priority_key):
        content = files_dict[path]
        lang = detect_language(path, content)
        lines.append(f"\n--- {path} ({lang}) ---")
        # Add line numbers to every line so AI can cite them exactly
        for i, line in enumerate(content.splitlines(), start=1):
            lines.append(f"{i:4d} | {line}")
        lines.append(f"--- end {path} ---")

    return "\n".join(lines)
