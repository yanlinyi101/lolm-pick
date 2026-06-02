import json
from pathlib import Path

_PATH = Path(__file__).parent / "slug_map.json"


def load_slug_map() -> dict[str, str]:
    """hero_id -> wildriftcounter slug."""
    return json.loads(_PATH.read_text(encoding="utf-8"))


def slug_to_hero_id() -> dict[str, str]:
    """Inverse: wildriftcounter slug -> hero_id."""
    return {slug: hero_id for hero_id, slug in load_slug_map().items()}
