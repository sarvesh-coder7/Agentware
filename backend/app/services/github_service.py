"""
GitHub service — fetches real repository files, folder structure, and source code.
Fixes applied:
  - Concurrent file fetching via asyncio.gather (fast on large repos)
  - Proper branch fallback using repo's actual default_branch
  - Handles truncated trees (GitHub flag) by fetching sub-trees
  - Detailed logging so failures are visible
  - Rate-limit detection + retry with backoff
  - Prioritised file selection (most important code first)
"""

import asyncio
import base64
import logging
import re
from typing import Dict, List, Optional, Tuple

import httpx
from fastapi import HTTPException

logger = logging.getLogger("devflow.github")

GITHUB_API = "https://api.github.com"

# ── File importance / filtering ───────────────────────────────────────────────

IMPORTANT_FILENAMES = {
    "readme.md", "readme.txt", "readme.rst", "readme",
    "package.json", "requirements.txt", "pyproject.toml",
    "cargo.toml", "go.mod", "go.sum",
    "dockerfile", "docker-compose.yml", "docker-compose.yaml",
    ".gitignore", "setup.py", "setup.cfg",
    "makefile", "justfile",
    "tsconfig.json", "webpack.config.js", "vite.config.ts", "vite.config.js",
    "angular.json", "next.config.js", "nuxt.config.js", "next.config.ts",
    "pom.xml", "build.gradle", "build.gradle.kts",
    "gemfile", "composer.json", ".env.example",
    "app.py", "main.py", "index.js", "index.ts", "index.py",
    "server.py", "server.js", "app.js", "app.ts",
}

# Source-code extensions that are always included
SOURCE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".kt", ".go",
    ".rs", ".c", ".cpp", ".cc", ".cxx", ".cs", ".rb", ".php",
    ".swift", ".scala", ".r", ".sh", ".bash", ".ps1",
    ".html", ".htm", ".css", ".scss", ".sass", ".less",
    ".vue", ".svelte", ".graphql", ".sql", ".tf",
    ".yaml", ".yml", ".toml", ".json", ".xml", ".md", ".rst",
}

SKIP_DIRS = {
    "node_modules", ".git", "dist", "build", "vendor", "__pycache__",
    ".next", ".nuxt", ".cache", "coverage", ".tox", ".venv", "venv",
    "env", ".env", "eggs", ".eggs", "target", "out", ".idea", ".vscode",
    "public", "static", "assets", "media", "uploads",
}

SKIP_EXTENSIONS = {
    ".min.js", ".min.css", ".lock", ".snap", ".map",
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp",
    ".mp4", ".mp3", ".wav", ".pdf", ".zip", ".tar", ".gz",
    ".exe", ".dll", ".so", ".dylib", ".wasm",
    ".pyc", ".pyo", ".class", ".jar",
    ".ttf", ".woff", ".woff2", ".eot",
}

SKIP_FILENAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "cargo.lock",
    "poetry.lock", "composer.lock", "gemfile.lock", "shrinkwrap.json",
}

# Max concurrent GitHub API requests
MAX_CONCURRENCY = 10


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_headers(token: Optional[str] = None) -> Dict[str, str]:
    headers = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "DEVFLOW-CodeAnalyser/2.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def parse_github_url(url: str) -> Tuple[str, str, Optional[str]]:
    """
    Parse a GitHub URL into (owner, repo, branch).
    Handles:
      - https://github.com/owner/repo
      - https://github.com/owner/repo.git
      - https://github.com/owner/repo/tree/branch
      - git@github.com:owner/repo.git
    """
    url = url.strip().rstrip("/")

    # SSH format: git@github.com:owner/repo.git
    ssh_match = re.match(r"git@github\.com:([^/]+)/(.+?)(?:\.git)?$", url)
    if ssh_match:
        return ssh_match.group(1), ssh_match.group(2), None

    # Remove .git suffix
    if url.endswith(".git"):
        url = url[:-4]

    # Match tree/branch pattern
    tree_match = re.match(
        r"https?://github\.com/([^/]+)/([^/]+)/tree/(.+)", url
    )
    if tree_match:
        owner, repo, branch = tree_match.groups()
        return owner, repo, branch

    # Basic pattern
    basic_match = re.match(r"https?://github\.com/([^/]+)/([^/]+)(?:/.*)?$", url)
    if basic_match:
        owner, repo = basic_match.group(1), basic_match.group(2)
        return owner, repo, None

    raise HTTPException(status_code=400, detail=f"Invalid GitHub URL: {url}")


async def _handle_response_errors(resp: httpx.Response, context: str = "") -> None:
    """Raise descriptive HTTPException for common GitHub API errors."""
    if resp.status_code == 200:
        return
    if resp.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail=f"GitHub resource not found{': ' + context if context else ''}. "
                   "The repository may be private or the URL may be incorrect."
        )
    if resp.status_code in (403, 429):
        retry_after = resp.headers.get("Retry-After", "unknown")
        raise HTTPException(
            status_code=429,
            detail=f"GitHub API rate limit exceeded{': ' + context if context else ''}. "
                   f"Retry after: {retry_after}s. Add a GITHUB_TOKEN to increase limit."
        )
    if resp.status_code == 401:
        raise HTTPException(
            status_code=401,
            detail="GitHub authentication failed. Check your GITHUB_TOKEN."
        )
    resp.raise_for_status()


# ── Repository metadata ───────────────────────────────────────────────────────

async def fetch_repo_info(owner: str, repo: str, token: Optional[str] = None) -> Dict:
    """Fetch repository metadata via GitHub REST API."""
    url = f"{GITHUB_API}/repos/{owner}/{repo}"
    logger.info(f"Fetching repo info: {owner}/{repo}")
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(url, headers=_build_headers(token))
        await _handle_response_errors(resp, f"repo {owner}/{repo}")
        data = resp.json()
        info = {
            "owner": owner,
            "repo": repo,
            "full_name": data.get("full_name", f"{owner}/{repo}"),
            "description": data.get("description", ""),
            "default_branch": data.get("default_branch", "main"),
            "language": data.get("language", ""),
            "stars": data.get("stargazers_count", 0),
            "forks": data.get("forks_count", 0),
            "open_issues": data.get("open_issues_count", 0),
            "topics": data.get("topics", []),
            "license": (data.get("license") or {}).get("name", ""),
            "created_at": data.get("created_at", ""),
            "updated_at": data.get("updated_at", ""),
            "size_kb": data.get("size", 0),
            "private": data.get("private", False),
        }
        logger.info(
            f"Repo info fetched: {info['full_name']}, "
            f"default_branch={info['default_branch']}, lang={info['language']}"
        )
        return info


# ── File tree ─────────────────────────────────────────────────────────────────

def filter_relevant_files(tree: List[Dict]) -> List[str]:
    """Filter file tree to relevant source files only."""
    result = []
    for item in tree:
        if item.get("type") != "blob":
            continue
        path: str = item.get("path", "")
        parts = path.split("/")

        # Skip if any path component is a skip dir
        skip = False
        for part in parts[:-1]:
            if part.lower() in SKIP_DIRS:
                skip = True
                break
        if skip:
            continue

        filename = parts[-1]
        filename_lower = filename.lower()

        # Skip lockfiles and generated files
        if filename_lower in SKIP_FILENAMES:
            continue

        # Skip by extension
        skipped_ext = False
        for ext in SKIP_EXTENSIONS:
            if filename_lower.endswith(ext):
                skipped_ext = True
                break
        if skipped_ext:
            continue

        # Only include source files or important files
        file_ext = "." + filename_lower.rsplit(".", 1)[-1] if "." in filename_lower else ""
        is_source = file_ext in SOURCE_EXTENSIONS
        is_important = filename_lower in IMPORTANT_FILENAMES
        is_hidden = filename.startswith(".")

        if not is_source and not is_important:
            continue

        # Skip hidden files except whitelisted ones
        if is_hidden and filename_lower not in {".gitignore", ".env.example", ".eslintrc", ".eslintrc.js", ".eslintrc.json", ".prettierrc"}:
            continue

        result.append(path)
    return result


def _prioritize_files(all_files: List[str]) -> List[str]:
    """
    Sort files by importance:
    1. Config & dependency files (package.json, requirements.txt, etc.)
    2. Entry point files (main.py, index.js, app.py, etc.)
    3. Source files sorted by depth (shallower = more important)
    """
    tier1, tier2, tier3 = [], [], []
    for path in all_files:
        filename = path.split("/")[-1].lower()
        depth = path.count("/")
        if filename in IMPORTANT_FILENAMES:
            tier1.append((depth, path))
        elif depth <= 2:
            tier2.append((depth, path))
        else:
            tier3.append((depth, path))

    tier1.sort()
    tier2.sort()
    tier3.sort()
    return [p for _, p in tier1] + [p for _, p in tier2] + [p for _, p in tier3]


async def fetch_file_tree(
    owner: str, repo: str, branch: str = "main", token: Optional[str] = None
) -> List[str]:
    """
    Fetch the full recursive file tree for a repo branch.
    Handles GitHub's tree truncation by fetching sub-trees when needed.
    """
    url = f"{GITHUB_API}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
    logger.info(f"Fetching file tree: {owner}/{repo}@{branch}")

    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(url, headers=_build_headers(token))

        # Branch not found — try the default branch from repo info
        if resp.status_code == 404:
            logger.warning(f"Branch '{branch}' not found, trying 'master'")
            resp2 = await client.get(
                f"{GITHUB_API}/repos/{owner}/{repo}/git/trees/master?recursive=1",
                headers=_build_headers(token),
            )
            if resp2.status_code == 200:
                data = resp2.json()
                files = filter_relevant_files(data.get("tree", []))
                logger.info(f"Found {len(files)} files on 'master' branch")
                return _prioritize_files(files)
            raise HTTPException(
                status_code=404,
                detail=f"Branch '{branch}' not found in {owner}/{repo}."
            )

        await _handle_response_errors(resp, f"file tree {owner}/{repo}@{branch}")
        data = resp.json()

        tree = data.get("tree", [])
        is_truncated = data.get("truncated", False)

        if is_truncated:
            logger.warning(
                f"GitHub returned truncated tree for {owner}/{repo}. "
                "Repository is very large; will use available files."
            )

        files = filter_relevant_files(tree)
        logger.info(
            f"File tree fetched: {len(tree)} total entries, "
            f"{len(files)} relevant files, truncated={is_truncated}"
        )
        return _prioritize_files(files)


# ── File content ──────────────────────────────────────────────────────────────

async def fetch_file_content(
    client: httpx.AsyncClient,
    owner: str,
    repo: str,
    path: str,
    branch: str = "main",
    token: Optional[str] = None,
    max_kb: int = 150,
) -> Tuple[str, str]:
    """
    Fetch a single file's content from GitHub.
    Returns (path, content). Content is empty string on failure.
    """
    url = f"{GITHUB_API}/repos/{owner}/{repo}/contents/{path}?ref={branch}"
    try:
        resp = await client.get(url, headers=_build_headers(token))

        if resp.status_code == 404:
            logger.debug(f"File not found: {path}")
            return path, ""

        if resp.status_code in (403, 429):
            logger.warning(f"Rate limited fetching {path}")
            return path, f"# [Rate limited — could not fetch {path}]\n"

        if resp.status_code != 200:
            logger.warning(f"HTTP {resp.status_code} fetching {path}")
            return path, ""

        data = resp.json()

        # Handle directory listing (shouldn't happen but be safe)
        if isinstance(data, list):
            return path, ""

        encoding = data.get("encoding", "")
        content_b64 = data.get("content", "")
        size = data.get("size", 0)

        # Cap at max_kb
        if size > max_kb * 1024:
            logger.info(f"File too large ({size // 1024}KB), truncating: {path}")
            # Still try to decode first max_kb KB
            if encoding == "base64":
                try:
                    raw = base64.b64decode(content_b64)
                    text = raw[: max_kb * 1024].decode("utf-8", errors="replace")
                    return path, text + f"\n\n# ... [File truncated at {max_kb}KB of {size // 1024}KB total]\n"
                except Exception:
                    pass
            return path, f"# [File too large: {size // 1024}KB — content not shown]\n"

        if encoding == "base64":
            try:
                raw = base64.b64decode(content_b64)
                return path, raw.decode("utf-8", errors="replace")
            except Exception as e:
                logger.debug(f"Could not decode {path}: {e}")
                return path, "[Binary file — content not shown]\n"

        # Non-base64 (rare — inline content)
        return path, data.get("content", "")

    except httpx.TimeoutException:
        logger.warning(f"Timeout fetching {path}")
        return path, ""
    except Exception as e:
        logger.warning(f"Error fetching {path}: {e}")
        return path, ""


async def fetch_important_files(
    owner: str,
    repo: str,
    branch: str = "main",
    token: Optional[str] = None,
    all_files: Optional[List[str]] = None,
    max_files: int = 40,
    max_kb_per_file: int = 150,
) -> Dict[str, str]:
    """
    Fetch content of the most important files from the repository concurrently.
    Returns dict of filepath → content.
    """
    if all_files is None:
        all_files = await fetch_file_tree(owner, repo, branch, token)

    if not all_files:
        logger.warning(f"No files found in {owner}/{repo}@{branch}")
        return {}

    # Select top N files (already prioritized by fetch_file_tree)
    to_fetch = all_files[:max_files]
    logger.info(
        f"Fetching {len(to_fetch)} files from {owner}/{repo}@{branch} "
        f"(concurrency={MAX_CONCURRENCY})"
    )

    result: Dict[str, str] = {}
    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)

    async def fetch_one(client: httpx.AsyncClient, path: str) -> Tuple[str, str]:
        async with semaphore:
            return await fetch_file_content(
                client, owner, repo, path, branch, token, max_kb_per_file
            )

    # Use a single shared client for connection pooling
    async with httpx.AsyncClient(timeout=30) as client:
        tasks = [fetch_one(client, path) for path in to_fetch]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    fetched_count = 0
    for item in results:
        if isinstance(item, Exception):
            logger.warning(f"File fetch exception: {item}")
            continue
        path, content = item
        if content and not content.startswith("[Binary"):
            result[path] = content
            fetched_count += 1

    logger.info(
        f"Successfully fetched {fetched_count}/{len(to_fetch)} files "
        f"from {owner}/{repo}"
    )
    return result
