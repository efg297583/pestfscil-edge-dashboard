"""
PestFSCIL-Edge Cloud Sync API & Real-Time Field Monitoring Web Dashboard.
- 100% Free-Tier Hostable (Render.com, Railway, Hugging Face Spaces, or local Python)
- SQLite persistent storage for Base + Mobile-Enrolled Novel Species prototypes & Field Detection Logs
- Bidirectional Offline-First Sync API for PestFSCIL-Edge Android App
"""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "pestfscil_cloud.db"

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


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS novel_species (
                id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                scale REAL NOT NULL,
                shots_count INTEGER NOT NULL,
                prototype_json TEXT NOT NULL,
                device_id TEXT DEFAULT 'android-field',
                enrolled_at TEXT NOT NULL
            )
        """)
        conn.execute("""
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
        """)
        conn.commit()


init_db()

app = FastAPI(title="PestFSCIL-Edge Cloud Sync & Dashboard", version="2.0.0")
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


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "PestFSCIL-Edge Cloud Sync API", "version": "2.0.0"}


@app.get("/api/species")
def list_species():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM novel_species ORDER BY enrolled_at DESC").fetchall()
    novel = [
        {
            "id": r["id"],
            "displayName": r["display_name"],
            "isNovel": True,
            "scale": r["scale"],
            "shotsCount": r["shots_count"],
            "prototype": json.loads(r["prototype_json"]),
            "deviceId": r["device_id"],
            "enrolledAt": r["enrolled_at"],
        }
        for r in rows
    ]
    return {
        "totalCount": len(BASE_SPECIES) + len(novel),
        "baseCount": len(BASE_SPECIES),
        "novelCount": len(novel),
        "baseSpecies": BASE_SPECIES,
        "novelSpecies": novel,
    }


@app.post("/api/sync/species")
def sync_species(req: SyncSpeciesRequest):
    """Bidirectional sync: upsert mobile-enrolled novel species & return complete merged cloud novel list."""
    now_iso = datetime.now(timezone.utc).isoformat()
    upserted = 0
    with get_db() as conn:
        for sp in req.novelSpecies:
            enrolled_at = sp.enrolledAt or now_iso
            conn.execute(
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
        conn.commit()
        rows = conn.execute("SELECT * FROM novel_species ORDER BY enrolled_at DESC").fetchall()

    merged_novel = [
        {
            "id": r["id"],
            "displayName": r["display_name"],
            "isNovel": True,
            "scale": r["scale"],
            "shotsCount": r["shots_count"],
            "prototype": json.loads(r["prototype_json"]),
            "deviceId": r["device_id"],
            "enrolledAt": r["enrolled_at"],
        }
        for r in rows
    ]
    return {"status": "synced", "upserted": upserted, "novelSpecies": merged_novel}


@app.delete("/api/species/{species_id}")
def delete_novel_species(species_id: str):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM novel_species WHERE id = ?", (species_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Novel species not found")
    return {"status": "deleted", "id": species_id}


@app.post("/api/sync/detections")
def sync_detections(req: SyncDetectionsRequest):
    now_iso = datetime.now(timezone.utc).isoformat()
    inserted = 0
    with get_db() as conn:
        for d in req.detections:
            conn.execute(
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
        conn.commit()
    return {"status": "synced", "inserted": inserted}


@app.get("/api/detections")
def list_detections(limit: int = 50):
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM detections ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        stats = conn.execute("SELECT COUNT(*) as cnt, AVG(latency_ms) as avg_lat FROM detections").fetchone()
    items = [
        {
            "id": r["id"],
            "speciesId": r["species_id"],
            "displayName": r["display_name"],
            "isNovel": bool(r["is_novel"]),
            "confidence": round(r["confidence"], 1),
            "latencyMs": round(r["latency_ms"], 1),
            "viewsUsed": r["views_used"],
            "deviceId": r["device_id"],
            "detectedAt": r["detected_at"],
        }
        for r in rows
    ]
    return {
        "totalDetections": stats["cnt"] or 0,
        "avgLatencyMs": round(stats["avg_lat"] or 0.0, 1),
        "detections": items,
    }


@app.get("/", response_class=HTMLResponse)
def dashboard_home():
    return (APP_DIR / "static" / "index.html").read_text(encoding="utf-8")
