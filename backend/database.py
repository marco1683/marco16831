import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .config import DB_PATH, DEFAULT_TEMP_CAMERA_TTL_MINUTES

HKT = timezone(timedelta(hours=8))


def now_hkt() -> datetime:
    return datetime.now(HKT)


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS fixed_cameras (
            id TEXT PRIMARY KEY,
            sec_id TEXT,
            desc_en TEXT NOT NULL,
            desc_zh TEXT,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            last_updated TEXT,
            synced_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS temp_cameras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            road_en TEXT NOT NULL,
            road_zh TEXT,
            direction_en TEXT,
            direction_zh TEXT,
            landmark_en TEXT,
            landmark_zh TEXT,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            speed_limit_kmh INTEGER DEFAULT 80,
            source TEXT NOT NULL,
            transcript_quote TEXT,
            confidence REAL DEFAULT 0.9,
            reported_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            status TEXT DEFAULT 'active'
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS radio_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            station TEXT NOT NULL,
            captured_at TEXT NOT NULL,
            duration_sec INTEGER DEFAULT 0,
            transcript TEXT,
            extracted_count INTEGER DEFAULT 0,
            status TEXT NOT NULL,
            error_message TEXT
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """
    )

    conn.commit()
    conn.close()


def get_setting(key: str, default: str = "") -> str:
    conn = get_conn()
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO app_settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    conn.commit()
    conn.close()


def upsert_fixed_cameras(cameras: List[Dict[str, Any]]) -> int:
    conn = get_conn()
    ts = now_hkt().isoformat()
    for cam in cameras:
        conn.execute(
            """
            INSERT INTO fixed_cameras (id, sec_id, desc_en, desc_zh, lat, lng, last_updated, synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                sec_id = excluded.sec_id,
                desc_en = excluded.desc_en,
                desc_zh = excluded.desc_zh,
                lat = excluded.lat,
                lng = excluded.lng,
                last_updated = excluded.last_updated,
                synced_at = excluded.synced_at
            """,
            (
                cam["id"],
                cam.get("sec_id", ""),
                cam["desc_en"],
                cam.get("desc_zh", ""),
                cam["lat"],
                cam["lng"],
                cam.get("last_updated", ""),
                ts,
            ),
        )
    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM fixed_cameras").fetchone()[0]
    conn.close()
    return count


def list_fixed_cameras() -> List[Dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM fixed_cameras ORDER BY CAST(sec_id AS INTEGER), id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_or_refresh_temp_camera(
    road_en: str,
    lat: float,
    lng: float,
    source: str,
    road_zh: str = "",
    direction_en: str = "",
    direction_zh: str = "",
    landmark_en: str = "",
    landmark_zh: str = "",
    speed_limit_kmh: int = 80,
    transcript_quote: str = "",
    confidence: float = 0.9,
    ttl_minutes: int = DEFAULT_TEMP_CAMERA_TTL_MINUTES,
) -> Dict[str, Any]:
    conn = get_conn()
    now = now_hkt()
    expires = now + timedelta(minutes=ttl_minutes)

    # Deduplicate if an active camera already exists within ~250m on the same road
    existing = conn.execute(
        """
        SELECT * FROM temp_cameras
        WHERE status = 'active'
          AND ABS(lat - ?) < 0.0025
          AND ABS(lng - ?) < 0.0025
        ORDER BY reported_at DESC LIMIT 1
        """,
        (lat, lng),
    ).fetchone()

    if existing:
        conn.execute(
            """
            UPDATE temp_cameras
            SET reported_at = ?, expires_at = ?, source = ?, transcript_quote = ?,
                confidence = MAX(confidence, ?)
            WHERE id = ?
            """,
            (
                now.isoformat(),
                expires.isoformat(),
                source,
                transcript_quote or existing["transcript_quote"],
                confidence,
                existing["id"],
            ),
        )
        cam_id = existing["id"]
    else:
        cur = conn.execute(
            """
            INSERT INTO temp_cameras (
                road_en, road_zh, direction_en, direction_zh, landmark_en, landmark_zh,
                lat, lng, speed_limit_kmh, source, transcript_quote, confidence,
                reported_at, expires_at, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """,
            (
                road_en,
                road_zh,
                direction_en,
                direction_zh,
                landmark_en,
                landmark_zh,
                lat,
                lng,
                speed_limit_kmh,
                source,
                transcript_quote,
                confidence,
                now.isoformat(),
                expires.isoformat(),
            ),
        )
        cam_id = cur.lastrowid

    conn.commit()
    row = conn.execute("SELECT * FROM temp_cameras WHERE id = ?", (cam_id,)).fetchone()
    conn.close()
    return dict(row)


def expire_old_temp_cameras() -> int:
    conn = get_conn()
    now_iso = now_hkt().isoformat()
    cur = conn.execute(
        "UPDATE temp_cameras SET status = 'expired' WHERE status = 'active' AND expires_at < ?",
        (now_iso,),
    )
    conn.commit()
    changed = cur.rowcount
    conn.close()
    return changed


def list_temp_cameras(include_expired: bool = False) -> List[Dict[str, Any]]:
    expire_old_temp_cameras()
    conn = get_conn()
    if include_expired:
        rows = conn.execute(
            "SELECT * FROM temp_cameras ORDER BY reported_at DESC LIMIT 100"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM temp_cameras WHERE status = 'active' ORDER BY reported_at DESC"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def dismiss_temp_camera(cam_id: int) -> bool:
    conn = get_conn()
    cur = conn.execute(
        "UPDATE temp_cameras SET status = 'expired' WHERE id = ?", (cam_id,)
    )
    conn.commit()
    ok = cur.rowcount > 0
    conn.close()
    return ok


def clear_all_temp_cameras() -> int:
    conn = get_conn()
    cur = conn.execute("UPDATE temp_cameras SET status = 'expired' WHERE status = 'active'")
    conn.commit()
    changed = cur.rowcount
    conn.close()
    return changed


def add_radio_log(
    station: str,
    duration_sec: int,
    transcript: str,
    extracted_count: int,
    status: str,
    error_message: str = "",
) -> Dict[str, Any]:
    conn = get_conn()
    ts = now_hkt().isoformat()
    cur = conn.execute(
        """
        INSERT INTO radio_logs (station, captured_at, duration_sec, transcript, extracted_count, status, error_message)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (station, ts, duration_sec, transcript, extracted_count, status, error_message),
    )
    log_id = cur.lastrowid
    conn.commit()
    row = conn.execute("SELECT * FROM radio_logs WHERE id = ?", (log_id,)).fetchone()
    conn.close()
    return dict(row)


def list_radio_logs(limit: int = 20) -> List[Dict[str, Any]]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM radio_logs ORDER BY captured_at DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
