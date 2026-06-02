from pydantic import BaseModel, Field


class HeroOut(BaseModel):
    hero_id: str
    name_zh: str
    title: str
    alias: str
    roles: list[str]
    avatar_url: str


class MatchupOut(BaseModel):
    enemy_hero_id: str
    win_rate: float
    sample_size: int


class RecommendationOut(BaseModel):
    hero_id: str
    name_zh: str
    avatar_url: str
    final_score: float
    counter_score: float
    winrate_score: float
    matchups: list[MatchupOut]


class RecommendRequest(BaseModel):
    enemy_heroes: list[str] = Field(default_factory=list, max_length=10)
    role: int | None = Field(default=None, ge=1, le=5)
    tier: int | None = Field(default=None, ge=1, le=4)
    limit: int | None = Field(default=None, ge=1, le=50)
    device_token: str | None = None


class RecommendResponse(BaseModel):
    recommendations: list[RecommendationOut]
    push_sent: bool = False
