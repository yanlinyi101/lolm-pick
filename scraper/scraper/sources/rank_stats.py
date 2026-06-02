from datetime import date, datetime

import httpx

RANK_LIST_URL = (
    "https://mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2"
)


def _parse_stat_date(raw_date: str) -> date:
    return datetime.strptime(raw_date, "%Y%m%d").date()


def parse_rank_list(raw: dict) -> list[dict]:
    """Flatten the nested tier -> position -> [rows] payload.

    Tier is taken from the outer dict key, position from the inner key
    (the row's own "position" field is redundant but matches the key).
    """
    out = []
    for tier_key, positions in raw.get("data", {}).items():
        if not isinstance(positions, dict):
            continue
        tier = int(tier_key)
        for pos_key, rows in positions.items():
            position = int(pos_key)
            for row in rows or []:
                out.append({
                    "hero_id": row["hero_id"],
                    "position": position,
                    "tier": tier,
                    "win_rate": float(row["win_rate"]),
                    "pick_rate": float(row["appear_rate"]),
                    "ban_rate": float(row["forbid_rate"]),
                    "stat_date": _parse_stat_date(row["dtstatdate"]),
                })
    return out


def fetch_rank_list() -> dict:
    """Fetch the all-hero rank payload (all tiers and positions)."""
    resp = httpx.get(
        RANK_LIST_URL,
        headers={"Referer": "https://lolm.qq.com/act/a20220818raider/index.html"},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()
