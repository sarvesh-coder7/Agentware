"""Storage module for ai-server — persists analyses to a JSON file."""
import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("agentware.storage")

# Store alongside the ai-server directory
_DATA_DIR = Path(__file__).parent.parent.parent / "data"
_ANALYSES_FILE = _DATA_DIR / "analyses.json"

_lock = asyncio.Lock()


def _ensure_data_dir() -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not _ANALYSES_FILE.exists():
        _ANALYSES_FILE.write_text("[]", encoding="utf-8")


def _read_all() -> List[Dict[str, Any]]:
    _ensure_data_dir()
    try:
        return json.loads(_ANALYSES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _write_all(records: List[Dict[str, Any]]) -> None:
    _ensure_data_dir()
    _ANALYSES_FILE.write_text(
        json.dumps(records, indent=2, default=str),
        encoding="utf-8"
    )


async def save_analysis(record: Dict[str, Any]) -> None:
    async with _lock:
        records = _read_all()
        existing_ids = {r["id"]: i for i, r in enumerate(records)}
        if record["id"] in existing_ids:
            records[existing_ids[record["id"]]] = record
        else:
            records.append(record)
        _write_all(records)


async def get_analysis(analysis_id: str) -> Optional[Dict[str, Any]]:
    async with _lock:
        records = _read_all()
        for r in records:
            if r["id"] == analysis_id:
                return r
        return None


async def list_analyses() -> List[Dict[str, Any]]:
    async with _lock:
        records = _read_all()
        return sorted(records, key=lambda r: r.get("created_at", ""), reverse=True)


async def delete_analysis(analysis_id: str) -> bool:
    async with _lock:
        records = _read_all()
        new = [r for r in records if r["id"] != analysis_id]
        if len(new) == len(records):
            return False
        _write_all(new)
        return True
