import asyncio
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, Optional

import edge_tts
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import AUTO_SCAN_ENABLED, GEMINI_API_KEY, GROQ_API_KEY, RTHK_STREAMS, SCAN_WINDOW_SECONDS
from .database import (
    add_or_refresh_temp_camera,
    clear_all_temp_cameras,
    dismiss_temp_camera,
    get_setting,
    init_db,
    list_radio_logs,
    list_temp_cameras,
    now_hkt,
    set_setting,
)
from .hk_geocoder import (
    HK_HOTSPOTS,
    bearing_degrees,
    geocode_hk_location,
    haversine_meters,
    is_ahead,
    match_hk_hotspot,
)
from .rthk_listener import (
    SAMPLE_BULLETINS,
    parse_bulletin_text,
    scan_rthk_station,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

_scheduler_task: Optional[asyncio.Task] = None
_last_auto_scan_slot: Optional[str] = None

# In-memory LRU cache for synthesized female neural TTS MP3s (instant playback on repeats)
_tts_cache: "OrderedDict[str, bytes]" = OrderedDict()
_TTS_CACHE_MAX = 64


async def _rthk_half_hour_scheduler() -> None:
    """
    Background loop that monitors the full RTHK traffic bulletin window (:01-:05 and :31-:35 HKT).
    Scans 30-second audio slices each minute in that window so it catches 'Safe driving speed locations'
    even when announced at the end of the news/traffic report.
    """
    global _last_auto_scan_slot
    while True:
        try:
            enabled = get_setting("auto_scan_enabled", "true" if AUTO_SCAN_ENABLED else "false") == "true"
            if enabled:
                now = now_hkt()
                # Scan across the full 5-minute traffic bulletin window after :00 and :30
                if now.minute in (1, 2, 3, 4, 5, 31, 32, 33, 34, 35):
                    slot = now.strftime("%Y-%m-%d %H:%M")
                    if slot != _last_auto_scan_slot:
                        _last_auto_scan_slot = slot
                        station = get_setting("default_station", "rthk_radio1")
                        await scan_rthk_station(station_key=station, duration_sec=30)
        except Exception:
            pass
        await asyncio.sleep(20)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler_task
    init_db()
    _scheduler_task = asyncio.create_task(_rthk_half_hour_scheduler())
    yield
    if _scheduler_task:
        _scheduler_task.cancel()


app = FastAPI(
    title="HK Speed Sentinel API",
    description="Hong Kong Sudden / Temporary Police Speed Camera Tracker with RTHK Radio AI Monitoring",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TempCameraReport(BaseModel):
    road_en: str = Field(..., min_length=1)
    road_zh: str = ""
    direction_en: str = ""
    direction_zh: str = ""
    landmark_en: str = ""
    landmark_zh: str = ""
    lat: Optional[float] = None
    lng: Optional[float] = None
    speed_limit_kmh: int = 80
    notes: str = ""
    ttl_minutes: int = 120


class ScanRequest(BaseModel):
    station: str = "rthk_radio1"
    duration_sec: int = Field(default=20, ge=10, le=60)


class BulletinRequest(BaseModel):
    text: str = Field(..., min_length=3)
    station: str = "rthk_radio1"


class SettingsUpdate(BaseModel):
    groq_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    auto_scan_enabled: Optional[bool] = None
    default_station: Optional[str] = None


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=600)
    lang: str = "en"  # "en" | "zh-HK"
    urgent: bool = False


@app.post("/api/tts")
async def synthesize_tts(req: TTSRequest):
    """Synthesize enthusiastic, lively female neural speech (English or Cantonese)."""
    if req.lang == "zh-HK":
        voice = "zh-HK-HiuGaaiNeural"
        rate = "+12%" if req.urgent else "+6%"
        pitch = "+8Hz" if req.urgent else "+5Hz"
    else:
        voice = "en-US-AvaNeural"
        rate = "+14%" if req.urgent else "+8%"
        pitch = "+9Hz" if req.urgent else "+6Hz"

    cache_key = f"{voice}|{rate}|{pitch}|{req.text}"
    if cache_key in _tts_cache:
        _tts_cache.move_to_end(cache_key)
        return Response(content=_tts_cache[cache_key], media_type="audio/mpeg")

    try:
        comm = edge_tts.Communicate(req.text, voice, rate=rate, pitch=pitch)
        buf = bytearray()
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                buf.extend(chunk["data"])
        audio_bytes = bytes(buf)
        if not audio_bytes:
            raise RuntimeError("Empty TTS audio returned")

        _tts_cache[cache_key] = audio_bytes
        if len(_tts_cache) > _TTS_CACHE_MAX:
            _tts_cache.popitem(last=False)

        return Response(content=audio_bytes, media_type="audio/mpeg")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TTS synthesis failed: {exc}")


@app.get("/api/status")
async def get_status() -> Dict[str, Any]:
    temp_cams = list_temp_cameras()
    logs = list_radio_logs(limit=50)
    groq_configured = bool(get_setting("groq_api_key", "") or GROQ_API_KEY)
    gemini_configured = bool(get_setting("gemini_api_key", "") or GEMINI_API_KEY)
    auto_scan = get_setting("auto_scan_enabled", "true" if AUTO_SCAN_ENABLED else "false") == "true"
    return {
        "status": "online",
        "hkt_time": now_hkt().isoformat(),
        "temp_cameras_active": len(temp_cams),
        "radio_scans_count": len(logs),
        "groq_configured": groq_configured,
        "gemini_configured": gemini_configured,
        "auto_scan_enabled": auto_scan,
        "default_station": get_setting("default_station", "rthk_radio1"),
        "stations": RTHK_STREAMS,
    }


@app.get("/api/cameras")
async def get_cameras(
    lat: Optional[float] = Query(default=None),
    lng: Optional[float] = Query(default=None),
    heading: Optional[float] = Query(default=None),
) -> Dict[str, Any]:
    temp_cams = list_temp_cameras()

    if lat is not None and lng is not None:
        for cam in temp_cams:
            dist = haversine_meters(lat, lng, cam["lat"], cam["lng"])
            brg = bearing_degrees(lat, lng, cam["lat"], cam["lng"])
            cam["distance_m"] = round(dist)
            cam["bearing_deg"] = round(brg, 1)
            cam["is_ahead"] = is_ahead(heading, brg)
        temp_cams.sort(key=lambda c: c["distance_m"])

    return {
        "hkt_time": now_hkt().isoformat(),
        "temp_cameras": temp_cams,
    }


@app.post("/api/cameras/temp")
async def report_temp_camera(payload: TempCameraReport) -> Dict[str, Any]:
    lat = payload.lat
    lng = payload.lng
    road_en = payload.road_en
    road_zh = payload.road_zh
    direction_en = payload.direction_en
    direction_zh = payload.direction_zh
    landmark_en = payload.landmark_en
    landmark_zh = payload.landmark_zh
    speed_limit = payload.speed_limit_kmh

    if lat is None or lng is None:
        query = " ".join(filter(None, [road_en, landmark_en, road_zh, landmark_zh]))
        spot = match_hk_hotspot(query)
        if spot:
            lat, lng = spot["lat"], spot["lng"]
            road_zh = road_zh or spot["road_zh"]
            direction_en = direction_en or spot["direction_en"]
            direction_zh = direction_zh or spot["direction_zh"]
            landmark_en = landmark_en or spot["landmark_en"]
            landmark_zh = landmark_zh or spot["landmark_zh"]
            speed_limit = spot.get("speed_limit_kmh", speed_limit)
        else:
            coords = await geocode_hk_location(query)
            if not coords:
                raise HTTPException(
                    status_code=400,
                    detail="Could not geocode location in Hong Kong. Try a known road name or provide GPS coordinates.",
                )
            lat, lng = coords

    cam = add_or_refresh_temp_camera(
        road_en=road_en,
        road_zh=road_zh,
        direction_en=direction_en,
        direction_zh=direction_zh,
        landmark_en=landmark_en,
        landmark_zh=landmark_zh,
        lat=lat,
        lng=lng,
        speed_limit_kmh=speed_limit,
        source="manual",
        transcript_quote=payload.notes or "Driver reported temporary police speed camera",
        confidence=1.0,
        ttl_minutes=payload.ttl_minutes,
    )
    return {"ok": True, "camera": cam}


@app.delete("/api/cameras/temp")
async def delete_all_temp_cameras() -> Dict[str, Any]:
    cleared = clear_all_temp_cameras()
    return {"ok": True, "cleared": cleared}


@app.delete("/api/cameras/temp/{cam_id}")
async def delete_temp_camera(cam_id: int) -> Dict[str, Any]:
    ok = dismiss_temp_camera(cam_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Camera not found")
    return {"ok": True, "id": cam_id}


@app.post("/api/radio/scan")
async def trigger_radio_scan(req: ScanRequest) -> Dict[str, Any]:
    return await scan_rthk_station(station_key=req.station, duration_sec=req.duration_sec)


@app.post("/api/radio/parse-bulletin")
async def parse_bulletin(req: BulletinRequest) -> Dict[str, Any]:
    return await parse_bulletin_text(req.text, station_key=req.station)


@app.post("/api/radio/simulate")
async def simulate_rthk_bulletin(index: int = Query(default=0, ge=0, le=1)) -> Dict[str, Any]:
    sample = SAMPLE_BULLETINS[index % len(SAMPLE_BULLETINS)]
    return await parse_bulletin_text(sample["text"], station_key=sample["station"])


@app.get("/api/radio/logs")
async def get_radio_logs(limit: int = Query(default=15, ge=1, le=50)) -> Dict[str, Any]:
    return {"logs": list_radio_logs(limit=limit)}


@app.get("/api/hotspots")
async def get_hotspots() -> Dict[str, Any]:
    return {"hotspots": HK_HOTSPOTS}


@app.get("/api/settings")
async def read_settings() -> Dict[str, Any]:
    g_key = get_setting("groq_api_key", "") or GROQ_API_KEY
    g_masked = f"{g_key[:6]}...{g_key[-4:]}" if len(g_key) > 12 else ("configured" if g_key else "")
    key = get_setting("gemini_api_key", "") or GEMINI_API_KEY
    masked = f"{key[:6]}...{key[-4:]}" if len(key) > 12 else ("configured" if key else "")
    return {
        "groq_configured": bool(g_key),
        "groq_key_masked": g_masked,
        "gemini_configured": bool(key),
        "gemini_key_masked": masked,
        "auto_scan_enabled": get_setting("auto_scan_enabled", "true" if AUTO_SCAN_ENABLED else "false") == "true",
        "default_station": get_setting("default_station", "rthk_radio1"),
    }


@app.post("/api/settings")
async def update_settings(payload: SettingsUpdate) -> Dict[str, Any]:
    if payload.groq_api_key is not None:
        set_setting("groq_api_key", payload.groq_api_key.strip())
    if payload.gemini_api_key is not None:
        set_setting("gemini_api_key", payload.gemini_api_key.strip())
    if payload.auto_scan_enabled is not None:
        set_setting("auto_scan_enabled", "true" if payload.auto_scan_enabled else "false")
    if payload.default_station is not None and payload.default_station in RTHK_STREAMS:
        set_setting("default_station", payload.default_station)
    return await read_settings()


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
async def serve_index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.get("/manifest.json")
async def serve_manifest():
    return FileResponse(str(FRONTEND_DIR / "manifest.json"))
