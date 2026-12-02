"""
PestFSCIL-Edge Cloud Sync API & Real-Time Field Monitoring Web Dashboard (v2.1).
- Supports PERMANENT Free Cloud PostgreSQL (Neon.tech / Supabase) via DATABASE_URL env var!
- Automatically falls back to local SQLite if DATABASE_URL is not set.
- Bidirectional Offline-First Sync API for PestFSCIL-Edge Android App.
"""
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "pestfscil_cloud.db"
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
USE_POSTGRES = DATABASE_URL.startswith("postgres://") or DATABASE_URL.startswith("postgresql://")

if USE_POSTGRES:
    import psycopg
    from psycopg.rows import dict_row

BASE_SPECIES = [
    {"id": "hfly_episyr", "displayName": "Marmalade Hoverfly (Episyrphus)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "hfly_eristal", "displayName": "Drone Hoverfly (Eristalis)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "fly", "displayName": "Common Fly (Diptera)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "fly_small", "displayName": "Small Fly", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "hfly_eupeo", "displayName": "Migrant Hoverfly (Eupeodes)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "bee_bombus", "displayName": "Bumblebee (Bombus)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "ant", "displayName": "Ant (Formicidae)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "bee", "displayName": "Wild Bee (Apoidea)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "beetle_cocci", "displayName": "Ladybird Beetle (Coccinellidae)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
    {"id": "hfly_myathr", "displayName": "Batman Hoverfly (Myathropa)", "isNovel": False, "scale": 1.0, "shotsCount": 0},
]


def _pg_url() -> str:
    return DATABASE_URL.replace("postgres://", "postgresql://", 1) if DATABASE_URL.startswith("postgres://") else DATABASE_URL


def db_exec(sql_pg: str, sql_sq: str, params: tuple = (), fetch: str = "none") -> Any:
    """Unified database helper supporting both PostgreSQL (permanent) and SQLite (fallback)."""
    if USE_POSTGRES:
        with psycopg.connect(_pg_url(), row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute(sql_pg, params)
                res = None
                if fetch == "all":
                    res = cur.fetchall()
                elif fetch == "one":
                    res = cur.fetchone()
                elif fetch == "rowcount":
                    res = cur.rowcount
            conn.commit()
            return res
    else:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.execute(sql_sq, params)
            res = None
            if fetch == "all":
                res = [dict(r) for r in cur.fetchall()]
            elif fetch == "one":
                row = cur.fetchone()
                res = dict(row) if row else None
            elif fetch == "rowcount":
                res = cur.rowcount
            conn.commit()
            return res


def init_db():
    db_exec(
        """
        CREATE TABLE IF NOT EXISTS novel_species (
            id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            scale DOUBLE PRECISION NOT NULL,
            shots_count INTEGER NOT NULL,
            prototype_json TEXT NOT NULL,
            device_id TEXT DEFAULT 'android-field',
            enrolled_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS novel_species (
            id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            scale REAL NOT NULL,
            shots_count INTEGER NOT NULL,
            prototype_json TEXT NOT NULL,
            device_id TEXT DEFAULT 'android-field',
            enrolled_at TEXT NOT NULL
        )
        """,
    )
    db_exec(
        """
        CREATE TABLE IF NOT EXISTS detections (
            id SERIAL PRIMARY KEY,
            species_id TEXT NOT NULL,
            display_name TEXT NOT NULL,
            is_novel INTEGER NOT NULL,
            confidence DOUBLE PRECISION NOT NULL,
            latency_ms DOUBLE PRECISION NOT NULL,
            views_used INTEGER NOT NULL,
            device_id TEXT DEFAULT 'android-field',
            detected_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            species_id TEXT NOT NULL,
            display_name TEXT NOT NULL,
            is_novel INTEGER NOT NULL,
            confidence REAL NOT NULL,
            latency_ms REAL NOT NULL,
            views_used INTEGER NOT NULL,
            device_id TEXT DEFAULT 'android-field',
            detected_at TEXT NOT NULL
        )
        """,
    )


init_db()

app = FastAPI(title="PestFSCIL-Edge Cloud Sync & Dashboard", version="2.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NovelSpeciesPayload(BaseModel):
    id: str
    displayName: str
    scale: float
    shotsCount: int = 5
    prototype: List[float] = Field(..., min_length=1)
    deviceId: Optional[str] = "android-field"
    enrolledAt: Optional[str] = None


class SyncSpeciesRequest(BaseModel):
    deviceId: str = "android-field"
    novelSpecies: List[NovelSpeciesPayload] = []


class DetectionPayload(BaseModel):
    speciesId: str
    displayName: str
    isNovel: bool = False
    confidence: float
    latencyMs: float
    viewsUsed: int = 1
    deviceId: Optional[str] = "android-field"
    detectedAt: Optional[str] = None


class SyncDetectionsRequest(BaseModel):
    deviceId: str = "android-field"
    detections: List[DetectionPayload] = []


def _format_novel_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {
            "id": r["id"],
            "displayName": r["display_name"],
            "isNovel": True,
            "scale": float(r["scale"]),
            "shotsCount": int(r["shots_count"]),
            "prototype": json.loads(r["prototype_json"]),
            "deviceId": r["device_id"],
            "enrolledAt": r["enrolled_at"],
        }
        for r in rows
    ]


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "PestFSCIL-Edge Cloud Sync API",
        "version": "2.2.0",
        "calibration": "Pade-Wiener (2 / (1 + gamma_K))",
        "storage": "PostgreSQL (Permanent)" if USE_POSTGRES else "SQLite (Local)",
    }


@app.get("/api/species")
def list_species():
    rows = db_exec(
        "SELECT * FROM novel_species ORDER BY enrolled_at DESC",
        "SELECT * FROM novel_species ORDER BY enrolled_at DESC",
        fetch="all",
    )
    novel = _format_novel_rows(rows)
    return {
        "totalCount": len(BASE_SPECIES) + len(novel),
        "baseCount": len(BASE_SPECIES),
        "novelCount": len(novel),
        "storage": "PostgreSQL (Permanent)" if USE_POSTGRES else "SQLite (Local)",
        "baseSpecies": BASE_SPECIES,
        "novelSpecies": novel,
    }


@app.post("/api/sync/species")
def sync_species(req: SyncSpeciesRequest):
    """Bidirectional sync: upsert mobile-enrolled novel species & return complete merged cloud novel list."""
    now_iso = datetime.now(timezone.utc).isoformat()
    upserted = 0
    for sp in req.novelSpecies:
        enrolled_at = sp.enrolledAt or now_iso
        db_exec(
            """
            INSERT INTO novel_species (id, display_name, scale, shots_count, prototype_json, device_id, enrolled_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT(id) DO UPDATE SET
                display_name=EXCLUDED.display_name,
                scale=EXCLUDED.scale,
                shots_count=EXCLUDED.shots_count,
                prototype_json=EXCLUDED.prototype_json,
                device_id=EXCLUDED.device_id,
                enrolled_at=EXCLUDED.enrolled_at
            """,
            """
            INSERT INTO novel_species (id, display_name, scale, shots_count, prototype_json, device_id, enrolled_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                display_name=excluded.display_name,
                scale=excluded.scale,
                shots_count=excluded.shots_count,
                prototype_json=excluded.prototype_json,
                device_id=excluded.device_id,
                enrolled_at=excluded.enrolled_at
            """,
            (sp.id, sp.displayName, sp.scale, sp.shotsCount, json.dumps(sp.prototype), sp.deviceId or req.deviceId, enrolled_at),
        )
        upserted += 1

    rows = db_exec(
        "SELECT * FROM novel_species ORDER BY enrolled_at DESC",
        "SELECT * FROM novel_species ORDER BY enrolled_at DESC",
        fetch="all",
    )
    return {"status": "synced", "upserted": upserted, "novelSpecies": _format_novel_rows(rows)}


@app.delete("/api/species/{species_id}")
def delete_novel_species(species_id: str):
    rc = db_exec(
        "DELETE FROM novel_species WHERE id = %s",
        "DELETE FROM novel_species WHERE id = ?",
        (species_id,),
        fetch="rowcount",
    )
    if rc == 0:
        raise HTTPException(status_code=404, detail="Novel species not found")
    return {"status": "deleted", "id": species_id}


@app.post("/api/sync/detections")
def sync_detections(req: SyncDetectionsRequest):
    now_iso = datetime.now(timezone.utc).isoformat()
    inserted = 0
    for d in req.detections:
        db_exec(
            """
            INSERT INTO detections (species_id, display_name, is_novel, confidence, latency_ms, views_used, device_id, detected_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            """
            INSERT INTO detections (species_id, display_name, is_novel, confidence, latency_ms, views_used, device_id, detected_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                d.speciesId,
                d.displayName,
                1 if d.isNovel else 0,
                d.confidence,
                d.latencyMs,
                d.viewsUsed,
                d.deviceId or req.deviceId,
                d.detectedAt or now_iso,
            ),
        )
        inserted += 1
    return {"status": "synced", "inserted": inserted}


@app.get("/api/detections")
def list_detections(limit: int = 50):
    rows = db_exec(
        "SELECT * FROM detections ORDER BY id DESC LIMIT %s",
        "SELECT * FROM detections ORDER BY id DESC LIMIT ?",
        (limit,),
        fetch="all",
    )
    stats = db_exec(
        "SELECT COUNT(*) AS cnt, AVG(latency_ms) AS avg_lat FROM detections",
        "SELECT COUNT(*) AS cnt, AVG(latency_ms) AS avg_lat FROM detections",
        fetch="one",
    ) or {"cnt": 0, "avg_lat": 0.0}
    items = [
        {
            "id": r["id"],
            "speciesId": r["species_id"],
            "displayName": r["display_name"],
            "isNovel": bool(r["is_novel"]),
            "confidence": round(float(r["confidence"]), 1),
            "latencyMs": round(float(r["latency_ms"]), 1),
            "viewsUsed": int(r["views_used"]),
            "deviceId": r["device_id"],
            "detectedAt": r["detected_at"],
        }
        for r in rows
    ]
    return {
        "totalDetections": int(stats["cnt"] or 0),
        "avgLatencyMs": round(float(stats["avg_lat"] or 0.0), 1),
        "detections": items,
    }


@app.get("/", response_class=HTMLResponse)
def dashboard_home():
    return (APP_DIR / "static" / "index.html").read_text(encoding="utf-8")
