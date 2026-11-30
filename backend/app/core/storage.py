import asyncio
import json
import uuid
import os
from datetime import datetime
from typing import Dict, List, Optional, Any

# Storage configuration
IS_VERCEL = os.getenv("VERCEL") == "1"

LOCAL_DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "data"
)

DEFAULT_DATA_DIR = (
    "/tmp/agentware-data"
    if IS_VERCEL
    else LOCAL_DATA_DIR
)

DATA_DIR = os.getenv("DATA_DIR", DEFAULT_DATA_DIR)

ANALYSES_FILE = os.path.join(DATA_DIR, "analyses.json")
MESSAGES_FILE = os.path.join(DATA_DIR, "messages.json")

_lock = asyncio.Lock()

# In-memory stores
_analyses: Dict[str, Dict] = {}
_messages: Dict[str, List[Dict]] = {}


def _ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def _load_from_disk():
    """Load persisted data from disk on startup."""
    global _analyses, _messages
    _ensure_data_dir()
    try:
        if os.path.exists(ANALYSES_FILE):
            with open(ANALYSES_FILE, "r", encoding="utf-8") as f:
                _analyses = json.load(f)
    except Exception:
        _analyses = {}

    try:
        if os.path.exists(MESSAGES_FILE):
            with open(MESSAGES_FILE, "r", encoding="utf-8") as f:
                _messages = json.load(f)
    except Exception:
        _messages = {}


def _save_analyses_sync():
    _ensure_data_dir()
    try:
        with open(ANALYSES_FILE, "w", encoding="utf-8") as f:
            json.dump(_analyses, f, indent=2, default=str)
    except Exception as e:
        print(f"[storage] Warning: could not persist analyses: {e}")


def _save_messages_sync():
    _ensure_data_dir()
    try:
        with open(MESSAGES_FILE, "w", encoding="utf-8") as f:
            json.dump(_messages, f, indent=2, default=str)
    except Exception as e:
        print(f"[storage] Warning: could not persist messages: {e}")


# Load on import
_load_from_disk()


async def save_analysis(analysis_data: Dict) -> str:
    """Save or update an analysis record. Returns the analysis id."""
    async with _lock:
        analysis_id = analysis_data.get("id") or str(uuid.uuid4())
        analysis_data["id"] = analysis_id
        analysis_data["updated_at"] = datetime.utcnow().isoformat()
        if "created_at" not in analysis_data:
            analysis_data["created_at"] = datetime.utcnow().isoformat()
        _analyses[analysis_id] = analysis_data
        _save_analyses_sync()
        return analysis_id


async def get_analysis(analysis_id: str) -> Optional[Dict]:
    """Retrieve a single analysis by ID."""
    async with _lock:
        return _analyses.get(analysis_id)


async def list_analyses() -> List[Dict]:
    """Return all analyses (summary fields only)."""
    async with _lock:
        result = []
        for a in _analyses.values():
            result.append({
                "id": a.get("id"),
                "project_name": a.get("project_name", ""),
                "source_type": a.get("source_type", ""),
                "repo_url": a.get("repo_url"),
                "status": a.get("status", "unknown"),
                "created_at": a.get("created_at"),
                "updated_at": a.get("updated_at"),
                "code_quality_score": (
                    a.get("report", {}).get("code_quality_score", 0)
                    if a.get("report") else 0
                ),
                "findings_count": len(a.get("findings", [])),
            })
        # Sort newest first
        result.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return result


async def delete_analysis(analysis_id: str) -> bool:
    """Delete an analysis record. Returns True if deleted."""
    async with _lock:
        if analysis_id not in _analyses:
            return False
        del _analyses[analysis_id]
        if analysis_id in _messages:
            del _messages[analysis_id]
        _save_analyses_sync()
        _save_messages_sync()
        return True


async def append_message(analysis_id: str, role: str, content: str):
    """Append a chat message for an analysis session."""
    async with _lock:
        if analysis_id not in _messages:
            _messages[analysis_id] = []
        _messages[analysis_id].append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
        })
        _save_messages_sync()


async def get_messages(analysis_id: str, limit: int = 20) -> List[Dict]:
    """Get the most recent chat messages for an analysis."""
    async with _lock:
        msgs = _messages.get(analysis_id, [])
        return msgs[-limit:] if len(msgs) > limit else msgs
