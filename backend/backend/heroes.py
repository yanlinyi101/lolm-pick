from sqlalchemy import select
from sqlalchemy.orm import Session

from scraper.models import Hero


def list_heroes(session: Session) -> list[dict]:
    """Return all heroes as dicts, sorted by hero_id."""
    rows = session.scalars(select(Hero).order_by(Hero.hero_id)).all()
    return [
        {
            "hero_id": h.hero_id,
            "name_zh": h.name_zh,
            "title": h.title,
            "alias": h.alias,
            "roles": h.roles,
            "avatar_url": h.avatar_url,
        }
        for h in rows
    ]
