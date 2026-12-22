import math
from typing import Any, Dict, List, Optional, Tuple
import httpx

# Curated high-precision Hong Kong police mobile speed enforcement corridors & landmarks
# ("Safe driving speed locations" / 「安全車速位置」 frequently announced on RTHK)
HK_HOTSPOTS: List[Dict[str, Any]] = [
    {
        "keys": ["tolo highway", "吐露港公路", "吐露港", "土露港", "吐露光", "science park", "科學園", "白石角"],
        "road_keys": ["tolo highway", "吐露港公路", "吐露港", "土露港", "吐露光"],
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
        "keys": ["tolo highway", "吐露港公路", "吐露港", "土露港", "tai po", "大埔", "馬料水", "中文大學", "元洲仔"],
        "road_keys": ["tolo highway", "吐露港公路", "吐露港", "土露港", "吐露光"],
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
        "keys": ["island eastern corridor", "東區走廊", "東廊", "東區走朗", "taikoo", "quarry bay", "太古城", "太古", "鯉景灣", "鰂魚涌"],
        "road_keys": ["island eastern corridor", "東區走廊", "東廊", "東區走朗"],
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
        "keys": ["island eastern corridor", "東區走廊", "東廊", "東區走朗", "north point", "victoria park", "北角", "城市花園", "民康街"],
        "road_keys": ["island eastern corridor", "東區走廊", "東廊", "東區走朗"],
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
        "keys": ["island eastern corridor", "東區走廊", "東廊", "東區走朗", "heng fa chuen", "shau kei wan", "杏花邨", "阿公岩", "柴灣工業城", "永泰道"],
        "road_keys": ["island eastern corridor", "東區走廊", "東廊", "東區走朗"],
        "road_en": "Island Eastern Corridor",
        "road_zh": "東區走廊",
        "landmark_en": "near Heng Fa Chuen / A Kung Ngam",
        "landmark_zh": "近杏花邨／阿公岩",
        "direction_en": "Chai Wan bound",
        "direction_zh": "往柴灣方向",
        "lat": 22.2775,
        "lng": 114.2368,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["west kowloon highway", "西九龍公路", "西九龍公露", "西九公路", "olympic", "nam cheong", "奧海城", "奧運", "南昌"],
        "road_keys": ["west kowloon highway", "西九龍公路", "西九龍公露", "西九公路"],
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
        "keys": ["west kowloon corridor", "西九龍走廊", "西九走廊", "mei foo", "美孚", "荔枝角"],
        "road_keys": ["west kowloon corridor", "西九龍走廊", "西九走廊"],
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
        "keys": ["tuen mun road", "屯門公路", "屯公", "屯門公露", "sham tseng", "ting kau", "belvedere", "深井", "汀九", "麗城花園", "麗城"],
        "road_keys": ["tuen mun road", "屯門公路", "屯公", "屯門公露"],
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
        "keys": ["tuen mun road", "屯門公路", "屯公", "屯門公露", "so kwun wat", "siu lam", "tai lam", "interchange", "小欖", "掃管笏", "大欖", "轉車站"],
        "road_keys": ["tuen mun road", "屯門公路", "屯公", "屯門公露"],
        "road_en": "Tuen Mun Road",
        "road_zh": "屯門公路",
        "landmark_en": "near Siu Lam / Bus Interchange",
        "landmark_zh": "近小欖／屯門轉車站",
        "direction_en": "Kowloon bound",
        "direction_zh": "往九龍方向",
        "lat": 22.3679,
        "lng": 114.0145,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["kwun tong bypass", "觀塘繞道", "觀繞", "觀塘繞島", "kowloon bay", "kai tak", "九龍灣", "啟德", "麗晶花園"],
        "road_keys": ["kwun tong bypass", "觀塘繞道", "觀繞", "觀塘繞島"],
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
        "keys": ["princess margaret road", "公主道", "公主島", "公豬道", "ho man tin", "何文田", "愛民邨"],
        "road_keys": ["princess margaret road", "公主道", "公主島", "公豬道"],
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
        "keys": ["lung cheung road", "龍翔道", "龍祥道", "龍翔島", "wong tai sin", "diamond hill", "choi hung", "黃大仙", "鑽石山", "彩虹", "坪石"],
        "road_keys": ["lung cheung road", "龍翔道", "龍祥道", "龍翔島"],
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
        "keys": ["lung cheung road", "龍翔道", "龍祥道", "龍翔島", "beacon hill", "chak on", "tin ma", "畢架山", "澤安邨", "天馬苑", "豐力樓"],
        "road_keys": ["lung cheung road", "龍翔道", "龍祥道", "龍翔島"],
        "road_en": "Lung Cheung Road",
        "road_zh": "龍翔道",
        "landmark_en": "near Beacon Hill / Tin Ma Court",
        "landmark_zh": "近畢架山／天馬苑",
        "direction_en": "Tsuen Wan bound",
        "direction_zh": "往荃灣方向",
        "lat": 22.3428,
        "lng": 114.1658,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["ching cheung road", "呈祥道", "呈祥島", "城祥道", "butterfly valley", "蝴蝶谷", "明愛醫院"],
        "road_keys": ["ching cheung road", "呈祥道", "呈祥島", "城祥道"],
        "road_en": "Ching Cheung Road",
        "road_zh": "呈祥道",
        "landmark_en": "near Butterfly Valley / Caritas",
        "landmark_zh": "近蝴蝶谷／明愛醫院",
        "direction_en": "Tsuen Wan bound",
        "direction_zh": "往荃灣方向",
        "lat": 22.3411,
        "lng": 114.1512,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["tai po road", "大埔公路", "大埔公露", "sha tin", "racecourse", "沙田", "馬場", "禾輋"],
        "road_keys": ["tai po road", "大埔公路", "大埔公露"],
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
        "keys": ["tate's cairn highway", "tates cairn", "大老山公路", "大老山公露", "shek mun", "石門", "碩門邨"],
        "road_keys": ["tate's cairn highway", "tates cairn", "大老山公路", "大老山公露"],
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
        "keys": ["tsing kwai highway", "青葵公路", "青葵公露", "stonecutters", "瑪嘉烈", "葵涌公園"],
        "road_keys": ["tsing kwai highway", "青葵公路", "青葵公露"],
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
        "keys": ["north lantau highway", "北大嶼山公路", "北大嶼山", "北大雨山", "sunny bay", "tung chung", "欣澳", "東涌"],
        "road_keys": ["north lantau highway", "北大嶼山公路", "北大嶼山", "北大雨山"],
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
        "keys": ["san tin highway", "新田公路", "新田公露", "fairview park", "lok ma chau", "錦繡花園", "落馬洲"],
        "road_keys": ["san tin highway", "新田公路", "新田公露"],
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
        "keys": ["fanling highway", "粉嶺公路", "粉嶺公露", "tai hang", "hong lok yuen", "康樂園", "太和"],
        "road_keys": ["fanling highway", "粉嶺公路", "粉嶺公露"],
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
        "keys": ["yuen long highway", "元朗公路", "元朗公露", "lam tei", "hung shui kiu", "藍地", "洪水橋"],
        "road_keys": ["yuen long highway", "元朗公路", "元朗公露"],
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
        "keys": ["pok fu lam road", "薄扶林道", "薄扶林島", "cyberport", "瑪麗醫院", "香港大學", "置富"],
        "road_keys": ["pok fu lam road", "薄扶林道", "薄扶林島"],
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
        "keys": ["wong chuk hang road", "黃竹坑道", "黃竹坑島", "aberdeen tunnel", "香港仔隧道", "海洋公園"],
        "road_keys": ["wong chuk hang road", "黃竹坑道", "黃竹坑島"],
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
        "keys": ["aberdeen praya road", "香港仔海旁道", "香港仔海傍道", "fish market", "香港仔"],
        "road_keys": ["aberdeen praya road", "香港仔海旁道", "香港仔海傍道"],
        "road_en": "Aberdeen Praya Road",
        "road_zh": "香港仔海旁道",
        "landmark_en": "near Aberdeen Promenade",
        "landmark_zh": "近香港仔海濱",
        "direction_en": "Pok Fu Lam bound",
        "direction_zh": "往薄扶林方向",
        "lat": 22.2478,
        "lng": 114.1522,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["clear water bay road", "清水灣道", "清水灣島", "choi hung", "井欄樹", "壁屋"],
        "road_keys": ["clear water bay road", "清水灣道", "清水灣島"],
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
        "keys": ["tsuen wan road", "荃灣路", "荃灣露", "kwai fong", "葵芳", "葵涌"],
        "road_keys": ["tsuen wan road", "荃灣路", "荃灣露"],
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
        "keys": ["wan po road", "tseung kwan o tunnel road", "環保大道", "將軍澳隧道公路", "日出康城", "將軍澳"],
        "road_keys": ["wan po road", "tseung kwan o tunnel road", "環保大道", "將軍澳隧道公路"],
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
        "keys": ["connaught road", "干諾道西", "干諾道中", "干諾道", "西區海底隧道", "中環", "上環"],
        "road_keys": ["connaught road", "干諾道西", "干諾道中", "干諾道"],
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
        "keys": ["gloucester road", "告士打道", "告士打島", "wan chai", "causeway bay", "灣仔", "銅鑼灣"],
        "road_keys": ["gloucester road", "告士打道", "告士打島"],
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
        "keys": ["chai wan road", "柴灣道", "柴灣島", "shau kei wan", "筲箕灣"],
        "road_keys": ["chai wan road", "柴灣道", "柴灣島"],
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
        "keys": ["tsing sha highway", "青沙公路", "青沙公露", "eagle's nest", "尖山隧道", "沙田嶺"],
        "road_keys": ["tsing sha highway", "青沙公路", "青沙公露"],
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
        "keys": ["kong sham western highway", "港深西部公路", "港深西部", "shenzhen bay", "深圳灣", "廈村"],
        "road_keys": ["kong sham western highway", "港深西部公路", "港深西部"],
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
    {
        "keys": ["kai fuk road", "啟福道", "啟德隧道", "kowloon bay", "九龍灣"],
        "road_keys": ["kai fuk road", "啟福道", "啟德隧道"],
        "road_en": "Kai Fuk Road",
        "road_zh": "啟福道",
        "landmark_en": "near Kai Tak Tunnel",
        "landmark_zh": "近啟德隧道出口",
        "direction_en": "Kwun Tong bound",
        "direction_zh": "往觀塘方向",
        "lat": 22.3236,
        "lng": 114.2055,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["kwai chung road", "葵涌道", "葵涌島", "lai king", "美孚", "荔景"],
        "road_keys": ["kwai chung road", "葵涌道", "葵涌島"],
        "road_en": "Kwai Chung Road",
        "road_zh": "葵涌道",
        "landmark_en": "near Lai King / Mei Foo",
        "landmark_zh": "近荔景／美孚",
        "direction_en": "Tsuen Wan bound",
        "direction_zh": "往荃灣方向",
        "lat": 22.3492,
        "lng": 114.1321,
        "speed_limit_kmh": 70,
    },
    {
        "keys": ["cheung tsing highway", "長青公路", "長青隧道", "tsing yi", "青衣"],
        "road_keys": ["cheung tsing highway", "長青公路", "長青隧道"],
        "road_en": "Cheung Tsing Highway",
        "road_zh": "長青公路",
        "landmark_en": "near Cheung Tsing Tunnel",
        "landmark_zh": "近長青隧道",
        "direction_en": "Airport bound",
        "direction_zh": "往機場方向",
        "lat": 22.3468,
        "lng": 114.0932,
        "speed_limit_kmh": 80,
    },
    {
        "keys": ["castle peak road", "青山公路", "青山公露", "ting kau", "sham tseng", "汀九", "深井", "掃管笏"],
        "road_keys": ["castle peak road", "青山公路", "青山公露"],
        "road_en": "Castle Peak Road",
        "road_zh": "青山公路",
        "landmark_en": "near Sham Tseng / Ting Kau",
        "landmark_zh": "近深井／汀九",
        "direction_en": "Tuen Mun bound",
        "direction_zh": "往屯門方向",
        "lat": 22.3665,
        "lng": 114.0605,
        "speed_limit_kmh": 50,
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
