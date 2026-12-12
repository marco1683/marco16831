import math
from typing import Any, Dict, List, Optional, Tuple
import httpx

# Curated high-precision Hong Kong police mobile speed enforcement corridors & landmarks
# ("Safe driving speed locations" / 「安全車速位置」 frequently announced on RTHK)
HK_HOTSPOTS: List[Dict[str, Any]] = [
    {
        "keys": ["tolo highway", "science park", "吐露港公路", "科學園"],
        "road_en": "Tolo Highway",
        "road_zh": "吐露港公路",
        "landmark_en": "near Hong Kong Science Park",
        "landmark_zh": "近科學園",
        "direction_en": "Kowloon bound",
        "direction_zh": "往九龍方向",
        "lat": 22.4264,
        "lng": 114.2102,
        "speed_limit_kmh": 100,
    },
    {
        "keys": ["tolo highway", "tai po", "吐露港公路", "大埔", "馬料水"],
        "road_en": "Tolo Highway",
        "road_zh": "吐露港公路",
        "landmark_en": "near Ma Liu Shui / Tai Po",
        "landmark_zh": "近馬料水／大埔",
        "direction_en": "Sheung Shui bound",
        "direction_zh": "往上水方向",
        "lat": 22.4168,
        "lng": 114.2131,
        "speed_limit_kmh": 100,
    },
    {
        "keys": ["island eastern corridor", "taikoo", "quarry bay", "東區走廊", "太古城", "鰂魚涌"],
        "road_en": "Island Eastern Corridor",
        "road_zh": "東區走廊",
        "landmark_en": "near Taikoo Shing / Quarry Bay",
        "landmark_zh": "近太古城／鰂魚涌",
        "direction_en": "Chai Wan bound",
        "direction_zh": "往柴灣方向",
        "lat": 22.2886,
        "lng": 114.2156,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["island eastern corridor", "north point", "victoria park", "東區走廊", "北角", "城市花園"],
        "road_en": "Island Eastern Corridor",
        "road_zh": "東區走廊",
        "landmark_en": "near North Point / City Garden",
        "landmark_zh": "近北角／城市花園",
        "direction_en": "Central bound",
        "direction_zh": "往中環方向",
        "lat": 22.2921,
        "lng": 114.1972,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["west kowloon highway", "olympic", "nam cheong", "西九龍公路", "奧海城", "南昌"],
        "road_en": "West Kowloon Highway",
        "road_zh": "西九龍公路",
        "landmark_en": "near Nam Cheong / Olympic",
        "landmark_zh": "近南昌／奧運",
        "direction_en": "Kwai Chung bound",
        "direction_zh": "往葵涌方向",
        "lat": 22.3267,
        "lng": 114.1528,
        "speed_limit_kmh": 100,
    },
    {
        "keys": ["west kowloon corridor", "mei foo", "西九龍走廊", "美孚", "荔枝角"],
        "road_en": "West Kowloon Corridor",
        "road_zh": "西九龍走廊",
        "landmark_en": "near Mei Foo / Lai Chi Kok",
        "landmark_zh": "近美孚／荔枝角",
        "direction_en": "Kowloon bound",
        "direction_zh": "往九龍方向",
        "lat": 22.3372,
        "lng": 114.1425,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["tuen mun road", "sham tseng", "ting kau", "屯門公路", "深井", "汀九"],
        "road_en": "Tuen Mun Road",
        "road_zh": "屯門公路",
        "landmark_en": "near Sham Tseng / Ting Kau",
        "landmark_zh": "近深井／汀九",
        "direction_en": "Tuen Mun bound",
        "direction_zh": "往屯門方向",
        "lat": 22.3688,
        "lng": 114.0617,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["tuen mun road", "so kwun wat", "siu lam", "屯門公路", "小欖", "掃管笏"],
        "road_en": "Tuen Mun Road",
        "road_zh": "屯門公路",
        "landmark_en": "near Siu Lam",
        "landmark_zh": "近小欖",
        "direction_en": "Kowloon bound",
        "direction_zh": "往九龍方向",
        "lat": 22.3679,
        "lng": 114.0145,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["kwun tong bypass", "kowloon bay", "觀塘繞道", "九龍灣", "麗晶花園"],
        "road_en": "Kwun Tong Bypass",
        "road_zh": "觀塘繞道",
        "landmark_en": "near Kowloon Bay / Kai Tak",
        "landmark_zh": "近九龍灣／啟德",
        "direction_en": "Tseung Kwan O bound",
        "direction_zh": "往將軍澳方向",
        "lat": 22.3204,
        "lng": 114.2089,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["princess margaret road", "ho man tin", "公主道", "何文田", "愛民邨"],
        "road_en": "Princess Margaret Road",
        "road_zh": "公主道",
        "landmark_en": "near Oi Man Estate / Ho Man Tin",
        "landmark_zh": "近愛民邨／何文田",
        "direction_en": "Hung Hom bound",
        "direction_zh": "往紅磡方向",
        "lat": 22.3125,
        "lng": 114.1783,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["lung cheung road", "wong tai sin", "diamond hill", "龍翔道", "黃大仙", "鑽石山"],
        "road_en": "Lung Cheung Road",
        "road_zh": "龍翔道",
        "landmark_en": "near Wong Tai Sin / Diamond Hill",
        "landmark_zh": "近黃大仙／鑽石山",
        "direction_en": "Kwun Tong bound",
        "direction_zh": "往觀塘方向",
        "lat": 22.3422,
        "lng": 114.1947,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["lung cheung road", "beacon hill", "chak on", "龍翔道", "畢架山", "澤安邨"],
        "road_en": "Lung Cheung Road",
        "road_zh": "龍翔道",
        "landmark_en": "near Beacon Hill / Chak On",
        "landmark_zh": "近畢架山／澤安邨",
        "direction_en": "Tsuen Wan bound",
        "direction_zh": "往荃灣方向",
        "lat": 22.3428,
        "lng": 114.1658,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["tai po road", "sha tin", "racecourse", "大埔公路", "沙田", "馬場"],
        "road_en": "Tai Po Road (Sha Tin)",
        "road_zh": "大埔公路沙田段",
        "landmark_en": "near Sha Tin Racecourse",
        "landmark_zh": "近沙田馬場",
        "direction_en": "Kowloon bound",
        "direction_zh": "往九龍方向",
        "lat": 22.3982,
        "lng": 114.2028,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["tate's cairn highway", "shek mun", "大老山公路", "石門", "碩門邨"],
        "road_en": "Tate's Cairn Highway",
        "road_zh": "大老山公路",
        "landmark_en": "near Shek Mun",
        "landmark_zh": "近石門",
        "direction_en": "Kowloon bound",
        "direction_zh": "往九龍方向",
        "lat": 22.3879,
        "lng": 114.2098,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["tsing kwai highway", "stonecutters", "青葵公路", "瑪嘉烈", "美孚"],
        "road_en": "Tsing Kwai Highway",
        "road_zh": "青葵公路",
        "landmark_en": "near Kwai Chung Park",
        "landmark_zh": "近葵涌公園",
        "direction_en": "Airport bound",
        "direction_zh": "往機場方向",
        "lat": 22.3455,
        "lng": 114.1246,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["north lantau highway", "sunny bay", "tung chung", "北大嶼山公路", "欣澳", "東涌"],
        "road_en": "North Lantau Highway",
        "road_zh": "北大嶼山公路",
        "landmark_en": "near Sunny Bay",
        "landmark_zh": "近欣澳",
        "direction_en": "Airport bound",
        "direction_zh": "往機場方向",
        "lat": 22.3315,
        "lng": 114.0282,
        "speed_limit_kmh": 110,
    },
    {
        "keys": ["san tin highway", "fairview park", "lok ma chau", "新田公路", "錦繡花園", "落馬洲"],
        "road_en": "San Tin Highway",
        "road_zh": "新田公路",
        "landmark_en": "near Fairview Park",
        "landmark_zh": "近錦繡花園",
        "direction_en": "Yuen Long bound",
        "direction_zh": "往元朗方向",
        "lat": 22.4822,
        "lng": 114.0575,
        "speed_limit_kmh": 100,
    },
    {
        "keys": ["fanling highway", "tai hang", "hong lok yuen", "粉嶺公路", "康樂園", "太和"],
        "road_en": "Fanling Highway",
        "road_zh": "粉嶺公路",
        "landmark_en": "near Hong Lok Yuen",
        "landmark_zh": "近康樂園",
        "direction_en": "Sheung Shui bound",
        "direction_zh": "往上水方向",
        "lat": 22.4673,
        "lng": 114.1566,
        "speed_limit_kmh": 100,
    },
    {
        "keys": ["yuen long highway", "lam tei", "hung shui kiu", "元朗公路", "藍地", "洪水橋"],
        "road_en": "Yuen Long Highway",
        "road_zh": "元朗公路",
        "landmark_en": "near Hung Shui Kiu",
        "landmark_zh": "近洪水橋",
        "direction_en": "Tuen Mun bound",
        "direction_zh": "往屯門方向",
        "lat": 22.4316,
        "lng": 113.9978,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["pok fu lam road", "cyberport", "薄扶林道", "瑪麗醫院", "香港大學"],
        "road_en": "Pok Fu Lam Road",
        "road_zh": "薄扶林道",
        "landmark_en": "near Queen Mary Hospital",
        "landmark_zh": "近瑪麗醫院",
        "direction_en": "Aberdeen bound",
        "direction_zh": "往香港仔方向",
        "lat": 22.2704,
        "lng": 114.1312,
        "speed_limit_kmh": 50,
    },
    {
        "keys": ["wong chuk hang road", "aberdeen tunnel", "黃竹坑道", "香港仔隧道", "海洋公園"],
        "road_en": "Wong Chuk Hang Road",
        "road_zh": "黃竹坑道",
        "landmark_en": "near Aberdeen Tunnel",
        "landmark_zh": "近香港仔隧道",
        "direction_en": "Aberdeen bound",
        "direction_zh": "往香港仔方向",
        "lat": 22.2485,
        "lng": 114.1725,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["clear water bay road", "choi hung", "清水灣道", "彩虹", "井欄樹"],
        "road_en": "Clear Water Bay Road",
        "road_zh": "清水灣道",
        "landmark_en": "near Pik Uk / Tseng Lan Shue",
        "landmark_zh": "近壁屋／井欄樹",
        "direction_en": "Sai Kung bound",
        "direction_zh": "往西貢方向",
        "lat": 22.3338,
        "lng": 114.2442,
        "speed_limit_kmh": 50,
    },
    {
        "keys": ["tsuen wan road", "kwai fong", "荃灣路", "葵芳", "葵涌"],
        "road_en": "Tsuen Wan Road",
        "road_zh": "荃灣路",
        "landmark_en": "near Kwai Fong",
        "landmark_zh": "近葵芳",
        "direction_en": "Tuen Mun bound",
        "direction_zh": "往屯門方向",
        "lat": 22.3578,
        "lng": 114.1225,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["tseung kwan o", "wan po road", "將軍澳", "環保大道", "將軍澳隧道公路"],
        "road_en": "Wan Po Road",
        "road_zh": "環保大道",
        "landmark_en": "near LOHAS Park",
        "landmark_zh": "近日出康城",
        "direction_en": "Tseung Kwan O Industrial Estate bound",
        "direction_zh": "往將軍澳工業邨方向",
        "lat": 22.2974,
        "lng": 114.2704,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["connaught road", "central", "dryden", "干諾道中", "干諾道西", "中環"],
        "road_en": "Connaught Road West",
        "road_zh": "干諾道西",
        "landmark_en": "near Western Harbour Crossing",
        "landmark_zh": "近西區海底隧道",
        "direction_en": "Central bound",
        "direction_zh": "往中環方向",
        "lat": 22.2889,
        "lng": 114.1422,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["gloucester road", "wan chai", "causeway bay", "告士打道", "灣仔", "銅鑼灣"],
        "road_en": "Gloucester Road",
        "road_zh": "告士打道",
        "landmark_en": "near Wan Chai",
        "landmark_zh": "近灣仔",
        "direction_en": "Causeway Bay bound",
        "direction_zh": "往銅鑼灣方向",
        "lat": 22.2797,
        "lng": 114.1753,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["chai wan road", "shau kei wan", "柴灣道", "筲箕灣"],
        "road_en": "Chai Wan Road",
        "road_zh": "柴灣道",
        "landmark_en": "near Chai Wan",
        "landmark_zh": "近柴灣",
        "direction_en": "Chai Wan bound",
        "direction_zh": "往柴灣方向",
        "lat": 22.2673,
        "lng": 114.2348,
        "speed_limit_kmh": 50,
    },
    {
        "keys": ["tsing sha highway", "eagle's nest", "青沙公路", "尖山隧道", "沙田嶺"],
        "road_en": "Tsing Sha Highway",
        "road_zh": "青沙公路",
        "landmark_en": "near Eagle's Nest Tunnel",
        "landmark_zh": "近尖山隧道",
        "direction_en": "Sha Tin bound",
        "direction_zh": "往沙田方向",
        "lat": 22.3571,
        "lng": 114.1604,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["kong sham western highway", "shenzhen bay", "港深西部公路", "深圳灣"],
        "road_en": "Kong Sham Western Highway",
        "road_zh": "港深西部公路",
        "landmark_en": "near Ha Tsuen",
        "landmark_zh": "近廈村",
        "direction_en": "Shenzhen Bay bound",
        "direction_zh": "往深圳灣方向",
        "lat": 22.4562,
        "lng": 113.9875,
        "speed_limit_kmh": 100,
    },
]


def match_hk_hotspot(query_text: str) -> Optional[Dict[str, Any]]:
    """Match a road/landmark string (English or Chinese) to our curated HK speed-camera corridors."""
    text = (query_text or "").lower()
    best_match = None
    best_score = 0

    for spot in HK_HOTSPOTS:
        score = 0
        for key in spot["keys"]:
            if key in text:
                # Longer/more specific matches score higher
                score += len(key)
        if score > best_score:
            best_score = score
            best_match = spot

    return best_match if best_score > 0 else None


async def geocode_hk_location(query: str) -> Optional[Tuple[float, float]]:
    """Geocode a Hong Kong road/landmark via curated hotspots first, then Nominatim (HK bounded)."""
    spot = match_hk_hotspot(query)
    if spot:
        return (spot["lat"], spot["lng"])

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": f"{query}, Hong Kong",
                    "format": "json",
                    "limit": 1,
                    "countrycodes": "hk",
                },
                headers={"User-Agent": "HK-Speed-Sentinel/1.0"},
            )
            if resp.status_code == 200:
                data = resp.json()
                if data:
                    return (float(data[0]["lat"]), float(data[0]["lon"]))
    except Exception:
        pass
    return None


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distance in meters between two WGS84 coordinates."""
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def bearing_degrees(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Initial compass bearing from (lat1, lng1) to (lat2, lng2) in [0, 360)."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dl = math.radians(lng2 - lng1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def is_ahead(user_heading: Optional[float], target_bearing: float, cone_deg: float = 70.0) -> bool:
    """Check whether target_bearing is within +/- cone_deg of user_heading."""
    if user_heading is None:
        return True
    diff = abs((target_bearing - user_heading + 180.0) % 360.0 - 180.0)
    return diff <= cone_deg
