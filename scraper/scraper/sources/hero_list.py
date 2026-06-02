import httpx

HERO_LIST_URL = (
    "https://game.gtimg.cn/images/lgamem/act/lrlib/js/heroList/hero_list.js"
)


def parse_hero_list(raw: dict) -> list[dict]:
    """Map the raw heroList payload into normalized hero dicts."""
    heroes = []
    for hero_id, h in raw.get("heroList", {}).items():
        lane = h.get("lane", "") or ""
        lanes = [part for part in lane.split(";") if part]
        heroes.append({
            "hero_id": hero_id,
            "name_zh": h.get("name", ""),
            "title": h.get("title", ""),
            "alias": h.get("alias", ""),
            "roles": list(h.get("roles", [])),
            "lanes": lanes,
            "avatar_url": h.get("avatar", ""),
        })
    return heroes


def fetch_hero_list() -> dict:
    """Fetch the raw hero list JSON from the public CDN."""
    resp = httpx.get(HERO_LIST_URL, headers={"Referer": "https://lolm.qq.com/"}, timeout=15)
    resp.raise_for_status()
    return resp.json()
