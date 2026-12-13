import asyncio
import base64
import json
import re
import shutil
import subprocess
import tempfile
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin

import httpx

import speech_recognition as sr

from .config import GEMINI_API_KEY, GEMINI_MODEL, GROQ_API_KEY, OPENAI_API_KEY, RTHK_STREAMS
from .database import (
    add_or_refresh_temp_camera,
    add_radio_log,
    get_setting,
)
from .hk_geocoder import HK_HOTSPOTS, geocode_hk_location, match_hk_hotspot

# Prompt for Gemini to transcribe RTHK traffic bulletins and extract temporary speed cameras
GEMINI_EXTRACTION_PROMPT = """
You are an expert Hong Kong traffic radio monitor listening to RTHK Radio (Cantonese or English).
In Hong Kong, RTHK traffic bulletins announce temporary police mobile speed enforcement camera locations using phrases like:
- Cantonese: 「安全車速位置」、「安全駕駛車速位置」、「警方安全車速位置」、「流動偵速」、「雷達測速」
- English: "Safe driving speed locations", "Safe speed locations", "police speed enforcement", "mobile speed check"

Task:
1. Transcribe the traffic bulletin audio accurately (keep Cantonese in Traditional Chinese, English in English).
2. Extract ONLY the temporary police speed camera / "Safe driving speed" locations mentioned. Ignore regular traffic jams or accidents unless they are speed camera locations.
3. Return STRICT JSON (no markdown fences) with this exact schema:
{
  "transcript": "Full transcript of the audio segment...",
  "locations": [
    {
      "road_en": "English road name, e.g. Tolo Highway",
      "road_zh": "Traditional Chinese road name, e.g. 吐露港公路",
      "direction_en": "e.g. Kowloon bound",
      "direction_zh": "e.g. 往九龍方向",
      "landmark_en": "e.g. near Hong Kong Science Park",
      "landmark_zh": "e.g. 近科學園",
      "quote": "Exact short quote from transcript",
      "confidence": 0.92
    }
  ]
}
If NO speed camera / safe driving speed locations are mentioned in this clip, return "locations": [].
""".strip()


def _get_active_groq_key() -> str:
    return get_setting("groq_api_key", "") or GROQ_API_KEY


def _get_active_gemini_key() -> str:
    return get_setting("gemini_api_key", "") or GEMINI_API_KEY


def _get_active_openai_key() -> str:
    return get_setting("openai_api_key", "") or OPENAI_API_KEY


def extract_adts_aac_from_mpegts(ts_bytes: bytes) -> bytes:
    """
    Pure-Python MPEG-TS demuxer that extracts raw ADTS AAC audio frames from .ts segments.
    Avoids requiring ffmpeg for live RTHK HLS audio capture!
    """
    packet_size = 188
    # Find first sync byte 0x47
    start = ts_bytes.find(b"\x47")
    if start == -1:
        return b""

    pes_stream = bytearray()
    audio_pid: Optional[int] = None

    pos = start
    n = len(ts_bytes)
    while pos + packet_size <= n:
        pkt = ts_bytes[pos : pos + packet_size]
        pos += packet_size
        if pkt[0] != 0x47:
            continue

        pusi = (pkt[1] & 0x40) != 0
        pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
        afc = (pkt[3] & 0x30) >> 4

        # Skip PAT (0x0000), null packets (0x1FFF), and non-payload packets
        if pid in (0x0000, 0x1FFF) or afc in (0, 2):
            continue

        offset = 4
        if afc == 3:
            adapt_len = pkt[4]
            offset = 5 + adapt_len
            if offset >= packet_size:
                continue

        payload = pkt[offset:]
        if pusi:
            # PES packet starts with 0x00 0x00 0x01 <stream_id>
            if len(payload) >= 9 and payload[0:3] == b"\x00\x00\x01":
                stream_id = payload[3]
                # Audio stream IDs are 0xC0..0xDF
                if 0xC0 <= stream_id <= 0xDF:
                    if audio_pid is None:
                        audio_pid = pid
                    if pid == audio_pid:
                        pes_hdr_len = payload[8]
                        data_start = 9 + pes_hdr_len
                        if data_start < len(payload):
                            pes_stream.extend(payload[data_start:])
        elif audio_pid is not None and pid == audio_pid:
            pes_stream.extend(payload)

    # Extract clean ADTS frames (syncword 0xFFF)
    raw = bytes(pes_stream)
    out = bytearray()
    i = 0
    total = len(raw)
    while i + 7 <= total:
        if raw[i] == 0xFF and (raw[i + 1] & 0xF0) == 0xF0:
            frame_len = ((raw[i + 3] & 0x03) << 11) | (raw[i + 4] << 3) | ((raw[i + 5] & 0xE0) >> 5)
            if frame_len >= 7 and i + frame_len <= total:
                out.extend(raw[i : i + frame_len])
                i += frame_len
                continue
        i += 1
    return bytes(out)


async def capture_rthk_audio(station_key: str = "rthk_radio1", duration_sec: int = 20) -> Tuple[bytes, int]:
    """
    Capture live audio segments from RTHK Radio 1 or Radio 3 HLS stream.
    Returns (aac_audio_bytes, actual_seconds_captured).
    """
    stream = RTHK_STREAMS.get(station_key)
    if not stream:
        raise ValueError(f"Unknown station: {station_key}")

    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        master_resp = await client.get(stream["url"])
        master_resp.raise_for_status()
        master_url = str(master_resp.url)

        # Pick first variant playlist (.m3u8)
        variant_rel = None
        for line in master_resp.text.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                variant_rel = line
                break
        if not variant_rel:
            raise RuntimeError("Could not find HLS audio variant playlist")

        variant_url = urljoin(master_url, variant_rel)
        num_segments = max(1, min(6, (duration_sec + 9) // 10))

        seen_segments = set()
        ts_chunks: List[bytes] = []
        captured_sec = 0

        # Fetch the most recent segments already available in the live sliding window
        # so an on-demand scan returns quickly (e.g. last 20-30 seconds immediately!)
        pl_resp = await client.get(variant_url)
        pl_resp.raise_for_status()
        pl_base = str(pl_resp.url)
        seg_urls = [
            urljoin(pl_base, l.strip())
            for l in pl_resp.text.splitlines()
            if l.strip() and not l.strip().startswith("#")
        ]

        # Take the latest N segments from the live playlist
        target_segs = seg_urls[-num_segments:]
        for seg_url in target_segs:
            if seg_url in seen_segments:
                continue
            seen_segments.add(seg_url)
            s_resp = await client.get(seg_url)
            if s_resp.status_code == 200:
                ts_chunks.append(s_resp.content)
                captured_sec += 10

    aac_audio = extract_adts_aac_from_mpegts(b"".join(ts_chunks))
    return aac_audio, captured_sec


def _parse_json_from_llm(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if m:
            return json.loads(m.group(0))
        return {"transcript": text, "locations": []}


async def analyze_audio_with_gemini(aac_bytes: bytes, api_key: str) -> Dict[str, Any]:
    """Send live RTHK AAC audio directly to Gemini Flash for transcription & location extraction."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": GEMINI_EXTRACTION_PROMPT},
                    {
                        "inline_data": {
                            "mime_type": "audio/aac",
                            "data": base64.b64encode(aac_bytes).decode("ascii"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"temperature": 0.1},
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()

    text = (
        data.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [{}])[0]
        .get("text", "")
    )
    return _parse_json_from_llm(text)


async def analyze_text_with_gemini(bulletin_text: str, api_key: str) -> Dict[str, Any]:
    """Use Gemini to extract temporary speed camera locations from a text traffic bulletin."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": f"{GEMINI_EXTRACTION_PROMPT}\n\nTraffic bulletin transcript:\n{bulletin_text}"
                    }
                ]
            }
        ],
        "generationConfig": {"temperature": 0.1},
    }
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()

    text = (
        data.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [{}])[0]
        .get("text", "")
    )
    return _parse_json_from_llm(text)


SPEED_CONTEXT_KEYWORDS = [
    "安全車速",
    "車速位置",
    "安全駕駛",
    "流動偵速",
    "偵速",
    "測速",
    "快相",
    "雷達",
    "雷射槍",
    "safe driving",
    "safe speed",
    "speed location",
    "speed camera",
    "speed check",
    "speed enforcement",
]


def _convert_aac_to_wav(aac_bytes: bytes) -> Optional[bytes]:
    """Convert raw ADTS AAC bytes to 16kHz mono PCM WAV using ffmpeg (Linux/Docker) or afconvert (macOS)."""
    with tempfile.NamedTemporaryFile(suffix=".adts") as f_in, tempfile.NamedTemporaryFile(suffix=".wav") as f_out:
        f_in.write(aac_bytes)
        f_in.flush()
        if shutil.which("ffmpeg"):
            cmd = [
                "ffmpeg", "-y", "-f", "aac", "-i", f_in.name,
                "-ac", "1", "-ar", "16000", "-f", "wav", f_out.name,
            ]
        elif shutil.which("afconvert"):
            cmd = [
                "afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1",
                f_in.name, f_out.name,
            ]
        else:
            return None

        proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if proc.returncode != 0:
            return None
        f_out.seek(0)
        return f_out.read()


def _recognize_wav_sync(wav_bytes: bytes, lang: str) -> str:
    recognizer = sr.Recognizer()
    with tempfile.NamedTemporaryFile(suffix=".wav") as f_wav:
        f_wav.write(wav_bytes)
        f_wav.flush()
        with sr.AudioFile(f_wav.name) as source:
            audio = recognizer.record(source)
        try:
            return recognizer.recognize_google(audio, language=lang)
        except sr.UnknownValueError:
            return ""


async def analyze_audio_free_stt(
    aac_bytes: bytes, station_key: str = "rthk_radio1"
) -> Dict[str, Any]:
    """
    Zero-API-key, 100% free Cantonese (zh-HK) / English (en-HK) transcription of live RTHK audio
    + Hong Kong speed camera corridor extraction. Works anywhere with no accounts or keys!
    """
    wav_bytes = await asyncio.to_thread(_convert_aac_to_wav, aac_bytes)
    if not wav_bytes:
        raise RuntimeError("Audio conversion to WAV failed (ffmpeg/afconvert unavailable)")

    lang = "zh-HK" if station_key == "rthk_radio1" else "en-HK"
    transcript = await asyncio.to_thread(_recognize_wav_sync, wav_bytes, lang)
    if not transcript:
        return {"transcript": "(No speech detected in this clip)", "locations": []}

    return local_extract_locations_from_text(transcript, require_speed_keyword=True)


def local_extract_locations_from_text(
    bulletin_text: str, require_speed_keyword: bool = False
) -> Dict[str, Any]:
    """
    Fast local Cantonese/English extractor for RTHK traffic bulletins.
    Works on both punctuated text AND unpunctuated live speech transcripts!
    """
    text_lower = (bulletin_text or "").lower()
    if require_speed_keyword:
        if not any(kw in text_lower for kw in SPEED_CONTEXT_KEYWORDS):
            return {"transcript": bulletin_text, "locations": []}

    found: List[Dict[str, Any]] = []
    seen_coords = set()

    # Match every known HK corridor whose road name or specific landmark appears in the transcript
    for spot in HK_HOTSPOTS:
        road_en = spot["road_en"].lower()
        road_zh = spot["road_zh"].lower()
        matched_road = (road_en and road_en in text_lower) or (road_zh and road_zh in text_lower)
        if not matched_road:
            continue

        # If multiple hotspots share the same road (e.g. Tolo Hwy Science Park vs Tai Po),
        # prefer the ones whose landmark also matches; if no landmark matches, keep the first one.
        landmark_keys = [k for k in spot["keys"] if k not in (road_en, road_zh)]
        landmark_hit = any(k in text_lower for k in landmark_keys)
        coord_key = (round(spot["lat"], 3), round(spot["lng"], 3))
        if coord_key in seen_coords:
            continue

        found.append(
            {
                "road_en": spot["road_en"],
                "road_zh": spot["road_zh"],
                "direction_en": spot["direction_en"],
                "direction_zh": spot["direction_zh"],
                "landmark_en": spot["landmark_en"],
                "landmark_zh": spot["landmark_zh"],
                "quote": bulletin_text[:180],
                "confidence": 0.92 if landmark_hit else 0.82,
                "_landmark_hit": landmark_hit,
                "_coord_key": coord_key,
            }
        )
        seen_coords.add(coord_key)

    # Deduplicate same road when a specific landmark matched on that road
    roads_with_landmark = {f["road_en"] for f in found if f["_landmark_hit"]}
    cleaned: List[Dict[str, Any]] = []
    seen_roads_generic = set()
    for f in found:
        if f["road_en"] in roads_with_landmark and not f["_landmark_hit"]:
            continue
        if not f["_landmark_hit"]:
            if f["road_en"] in seen_roads_generic:
                continue
            seen_roads_generic.add(f["road_en"])
        f.pop("_landmark_hit", None)
        f.pop("_coord_key", None)
        cleaned.append(f)

    return {"transcript": bulletin_text, "locations": cleaned}


async def persist_extracted_locations(
    locations: List[Dict[str, Any]], source: str
) -> List[Dict[str, Any]]:
    saved: List[Dict[str, Any]] = []
    for loc in locations:
        road_en = (loc.get("road_en") or "").strip()
        road_zh = (loc.get("road_zh") or "").strip()
        landmark_en = (loc.get("landmark_en") or "").strip()
        landmark_zh = (loc.get("landmark_zh") or "").strip()
        direction_en = (loc.get("direction_en") or "").strip()
        direction_zh = (loc.get("direction_zh") or "").strip()

        query_combined = " ".join(filter(None, [road_en, landmark_en, road_zh, landmark_zh]))
        spot = match_hk_hotspot(query_combined)

        if spot:
            lat, lng = spot["lat"], spot["lng"]
            speed_limit = spot.get("speed_limit_kmh", 80)
            road_en = road_en or spot["road_en"]
            road_zh = road_zh or spot["road_zh"]
            landmark_en = landmark_en or spot["landmark_en"]
            landmark_zh = landmark_zh or spot["landmark_zh"]
            direction_en = direction_en or spot["direction_en"]
            direction_zh = direction_zh or spot["direction_zh"]
        else:
            coords = await geocode_hk_location(query_combined)
            if not coords:
                continue
            lat, lng = coords
            speed_limit = 70

        cam = add_or_refresh_temp_camera(
            road_en=road_en or road_zh or "Hong Kong Road",
            road_zh=road_zh,
            direction_en=direction_en,
            direction_zh=direction_zh,
            landmark_en=landmark_en,
            landmark_zh=landmark_zh,
            lat=lat,
            lng=lng,
            speed_limit_kmh=speed_limit,
            source=source,
            transcript_quote=loc.get("quote", ""),
            confidence=float(loc.get("confidence", 0.9)),
        )
        saved.append(cam)
    return saved


def _wrap_aac_to_m4a(aac_bytes: bytes) -> Tuple[bytes, str, str]:
    """Wrap raw ADTS AAC into an M4A container using ffmpeg if available (for Groq Whisper)."""
    if shutil.which("ffmpeg"):
        with tempfile.NamedTemporaryFile(suffix=".aac") as f_in, tempfile.NamedTemporaryFile(suffix=".m4a") as f_out:
            f_in.write(aac_bytes)
            f_in.flush()
            proc = subprocess.run(
                ["ffmpeg", "-y", "-i", f_in.name, "-c:a", "copy", "-bsf:a", "aac_adtstoasc", f_out.name],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            if proc.returncode == 0:
                f_out.seek(0)
                data = f_out.read()
                if data:
                    return data, "rthk.m4a", "audio/mp4"
    return aac_bytes, "rthk.m4a", "audio/mp4"


async def analyze_audio_with_groq(
    aac_bytes: bytes, api_key: str, station_key: str = "rthk_radio1"
) -> Dict[str, Any]:
    """Transcribe RTHK live audio using Groq Whisper Large v3 Turbo + extract HK speed camera locations."""
    audio_data, filename, mime = _wrap_aac_to_m4a(aac_bytes)
    lang_hint = "zh" if station_key == "rthk_radio1" else "en"
    prompt_hint = (
        "香港電台交通消息，安全車速位置，吐露港公路，東區走廊，龍翔道，屯門公路，西九龍公路，公主道，觀塘繞道"
        if lang_hint == "zh"
        else "RTHK Radio 3 Traffic News, safe driving speed locations, Tolo Highway, Island Eastern Corridor, Lung Cheung Road, Tuen Mun Road"
    )

    async with httpx.AsyncClient(timeout=45.0) as client:
        stt_resp = await client.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {api_key}"},
            data={
                "model": "whisper-large-v3-turbo",
                "language": lang_hint,
                "prompt": prompt_hint,
                "response_format": "json",
            },
            files={"file": (filename, audio_data, mime)},
        )
        stt_resp.raise_for_status()
        transcript = (stt_resp.json().get("text") or "").strip()

        if not transcript:
            return {"transcript": "", "locations": []}

        # Use Groq Llama 3.3 70B to extract only announced temporary speed camera locations
        try:
            llm_resp = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "llama-3.3-70b-versatile",
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": GEMINI_EXTRACTION_PROMPT},
                        {"role": "user", "content": f"Traffic bulletin transcript:\n{transcript}"},
                    ],
                },
            )
            llm_resp.raise_for_status()
            content = llm_resp.json()["choices"][0]["message"]["content"]
            parsed = _parse_json_from_llm(content)
            parsed["transcript"] = transcript
            return parsed
        except Exception:
            fallback = local_extract_locations_from_text(transcript)
            fallback["transcript"] = transcript
            return fallback


async def scan_rthk_station(station_key: str = "rthk_radio1", duration_sec: int = 20) -> Dict[str, Any]:
    """
    Live end-to-end RTHK scan:
    1. Captures real HLS audio from RTHK Radio 1 or Radio 3.
    2. Transcribes & extracts locations via Groq (free in HK!) or Gemini API.
    3. Geocodes any announced "Safe driving speed locations" and logs result.
    """
    groq_key = _get_active_groq_key()
    gemini_key = _get_active_gemini_key()

    try:
        aac_bytes, actual_sec = await capture_rthk_audio(station_key, duration_sec)
        if not aac_bytes:
            log = add_radio_log(
                station=station_key,
                duration_sec=actual_sec,
                transcript="",
                extracted_count=0,
                status="empty_audio",
                error_message="Connected to RTHK HLS stream but extracted 0 AAC bytes.",
            )
            return {"ok": False, "log": log, "cameras": [], "audio_bytes": 0}

        if groq_key:
            result = await analyze_audio_with_groq(aac_bytes, groq_key, station_key=station_key)
        elif gemini_key:
            result = await analyze_audio_with_gemini(aac_bytes, gemini_key)
        else:
            # Built-in 100% free Cantonese (zh-HK) / English (en-HK) Speech-to-Text — zero API keys needed!
            result = await analyze_audio_free_stt(aac_bytes, station_key=station_key)
        transcript = result.get("transcript", "")
        locations = result.get("locations", [])
        saved = await persist_extracted_locations(locations, source=station_key)

        log = add_radio_log(
            station=station_key,
            duration_sec=actual_sec,
            transcript=transcript,
            extracted_count=len(saved),
            status="success",
        )
        return {
            "ok": True,
            "audio_bytes": len(aac_bytes),
            "duration_sec": actual_sec,
            "log": log,
            "cameras": saved,
        }
    except Exception as exc:
        log = add_radio_log(
            station=station_key,
            duration_sec=0,
            transcript="",
            extracted_count=0,
            status="error",
            error_message=str(exc),
        )
        return {"ok": False, "error": str(exc), "log": log, "cameras": []}


async def parse_bulletin_text(
    bulletin_text: str, station_key: str = "rthk_radio1"
) -> Dict[str, Any]:
    """Parse a Cantonese or English RTHK traffic bulletin text (AI if key present, else local parser)."""
    gemini_key = _get_active_gemini_key()
    if gemini_key:
        try:
            result = await analyze_text_with_gemini(bulletin_text, gemini_key)
        except Exception:
            result = local_extract_locations_from_text(bulletin_text)
    else:
        result = local_extract_locations_from_text(bulletin_text)

    locations = result.get("locations", [])
    saved = await persist_extracted_locations(locations, source=station_key)
    log = add_radio_log(
        station=station_key,
        duration_sec=0,
        transcript=result.get("transcript", bulletin_text),
        extracted_count=len(saved),
        status="parsed_bulletin",
    )
    return {"ok": True, "log": log, "cameras": saved}


# Realistic sample RTHK Cantonese & English bulletins for instant testing / demo
SAMPLE_BULLETINS = [
    {
        "station": "rthk_radio1",
        "text": (
            "香港電台交通消息：現時吐露港公路往九龍方向近科學園一帶車多。"
            "另外提醒各位駕駛人士留意今日安全車速位置："
            "吐露港公路往九龍方向近科學園；"
            "東區走廊往柴灣方向近太古城；"
            "西九龍公路往葵涌方向近南昌；"
            "以及屯門公路往屯門方向近深井。請保持安全車速，小心駕駛。"
        ),
    },
    {
        "station": "rthk_radio3",
        "text": (
            "RTHK Radio 3 Traffic News: Traffic is busy on Princess Margaret Road heading towards Hung Hom. "
            "Drivers please note the safe driving speed locations currently in effect: "
            "Kwun Tong Bypass towards Tseung Kwan O near Kowloon Bay; "
            "Lung Cheung Road towards Kwun Tong near Wong Tai Sin; "
            "and Island Eastern Corridor towards Central near North Point. "
            "Please keep to the speed limit and drive safely."
        ),
    },
]
